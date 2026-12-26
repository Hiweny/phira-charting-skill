// rpen-bridge — 把 Re:PhiEdit Next 的编辑能力暴露成本地命令层。
//
// 设计要点：
// 1) 不联网、不接模型。所有能力都在页面里，外部 agent 通过 CDP 的 Runtime.evaluate
//    调用 window.rpenBridge.call(op, args)（或直接调方法）。
// 2) 任何写操作都先在一份克隆上完成，通过结构自检后再走 editor.commit()，
//    所以一次调用 = 一步原生撤销，和手工编辑等价。
// 3) 脚本 op 用 blob 模块动态 import 执行（CSP 里 script-src 允许 blob:，
//    但禁止 eval/new Function）。这不是沙箱：代码拥有整页权限，只用于可信的本地 agent。
// 4) 用户随时在编辑器里点、拖、按 Ctrl+Z，或被角标暂停，都可以立刻打断。

const EVENT_TYPES = ['moveXEvents', 'moveYEvents', 'rotateEvents', 'alphaEvents', 'speedEvents'];
const EXTENDED_TYPES = ['scaleXEvents', 'scaleYEvents', 'colorEvents', 'paintEvents', 'textEvents', 'inclineEvents', 'gifEvents'];
const NOTE_TYPES = { 1: 'Tap', 2: 'Hold', 3: 'Flick', 4: 'Drag' };
const NUMERIC_COLLECTIONS = new Set([...EVENT_TYPES, ...EXTENDED_TYPES]);

/* ---------------------------------------------------------------- JSON Pointer */

function pointerParts(pointer) {
  if (pointer == null || pointer === '' || pointer === '/') return [];
  return String(pointer).replace(/^\//, '').split('/')
    .map(part => part.replace(/~1/g, '/').replace(/~0/g, '~'));
}

function pointerGet(root, pointer) {
  let node = root;
  for (const part of pointerParts(pointer)) {
    if (node == null) return undefined;
    node = node[part];
  }
  return node;
}

function pointerSet(root, pointer, value) {
  const parts = pointerParts(pointer);
  if (!parts.length) throw new Error('patch 不允许覆盖根对象，请指明具体路径');
  let node = root;
  for (let i = 0; i < parts.length - 1; i++) {
    const key = parts[i];
    if (node[key] == null) node[key] = /^\d+$/.test(parts[i + 1]) ? [] : {};
    node = node[key];
  }
  node[parts.at(-1)] = value;
}

function pointerRemove(root, pointer) {
  const parts = pointerParts(pointer);
  if (!parts.length) throw new Error('不能删除根对象');
  const parent = pointerGet(root, '/' + parts.slice(0, -1).join('/').replace(/^\//, ''));
  if (!parent) throw new Error(`路径不存在: ${pointer}`);
  const key = parts.at(-1);
  if (Array.isArray(parent)) {
    const index = Number(key);
    if (!Number.isInteger(index) || index < 0 || index >= parent.length) throw new Error(`数组下标越界: ${pointer}`);
    parent.splice(index, 1);
  } else delete parent[key];
}

function pointerInsert(root, pointer, value) {
  const parts = pointerParts(pointer);
  const parent = parts.length === 1 ? root : pointerGet(root, '/' + parts.slice(0, -1).join('/'));
  if (!parent) throw new Error(`路径不存在: ${pointer}`);
  const key = parts.at(-1);
  if (Array.isArray(parent)) {
    const index = key === '-' ? parent.length : Number(key);
    if (!Number.isInteger(index) || index < 0 || index > parent.length) throw new Error(`数组下标越界: ${pointer}`);
    parent.splice(index, 0, value);
  } else parent[key] = value;
}

function pointerAppend(root, pointer, values) {
  const target = pointerGet(root, pointer);
  if (!Array.isArray(target)) throw new Error(`append 目标不是数组: ${pointer}`);
  target.push(...(Array.isArray(values) ? values : [values]));
}

/* ---------------------------------------------------------------- 结构自检 */

const isBeat = value => Array.isArray(value) && value.length === 3 && value.every(Number.isInteger);

function checkChart(chart) {
  const errors = [];
  const warnings = [];
  const fail = message => errors.push(message);

  if (!chart || typeof chart !== 'object' || Array.isArray(chart)) { fail('谱面不是对象'); return { errors, warnings }; }
  if (!chart.META || typeof chart.META !== 'object' || Array.isArray(chart.META)) fail('缺少 META');
  if (!Array.isArray(chart.BPMList) || !chart.BPMList.length) fail('BPMList 缺失或为空');
  else chart.BPMList.forEach((bpm, index) => {
    if (!Number.isFinite(bpm?.bpm) || bpm.bpm <= 0) fail(`BPMList[${index}].bpm 非法`);
    if (!isBeat(bpm?.startTime)) fail(`BPMList[${index}].startTime 必须是 [整拍,分子,分母] 整数三元组`);
  });
  if (chart.judgeLineList != null && !Array.isArray(chart.judgeLineList)) fail('judgeLineList 不是数组');

  (chart.judgeLineList ?? []).forEach((line, lineIndex) => {
    const where = `judgeLineList[${lineIndex}]`;
    if (!line || typeof line !== 'object') { fail(`${where} 不是对象`); return; }
    if (line.bpmfactor !== undefined && (!Number.isFinite(line.bpmfactor) || line.bpmfactor <= 0)) fail(`${where}.bpmfactor 必须为正数`);
    if (line.anchor !== undefined && (!Array.isArray(line.anchor) || line.anchor.length !== 2 || !line.anchor.every(Number.isFinite))) fail(`${where}.anchor 必须是两个数字`);
    if (line.notes != null && !Array.isArray(line.notes)) fail(`${where}.notes 不是数组`);

    (line.notes ?? []).forEach((note, noteIndex) => {
      const at = `${where}.notes[${noteIndex}]`;
      if (!note || typeof note !== 'object') { fail(`${at} 不是对象`); return; }
      if (!isBeat(note.startTime)) fail(`${at}.startTime 必须是整数三元组`);
      if (!isBeat(note.endTime)) fail(`${at}.endTime 必须是整数三元组`);
      if (!NOTE_TYPES[note.type]) fail(`${at}.type 必须是 1/2/3/4`);
      if (!Number.isFinite(note.positionX)) fail(`${at}.positionX 必须是数字`);
      for (const key of ['speed', 'size', 'alpha', 'yOffset', 'visibleTime']) {
        if (note[key] !== undefined && !Number.isFinite(note[key])) fail(`${at}.${key} 必须是数字`);
      }
      if (note.alpha !== undefined && (note.alpha < 0 || note.alpha > 255)) warnings.push(`${at}.alpha 超出 0–255`);
    });

    const layers = [...(line.eventLayers ?? []), line.extended].filter(Boolean);
    layers.forEach(layer => {
      for (const type of [...EVENT_TYPES, ...EXTENDED_TYPES]) {
        const events = layer[type];
        if (events == null) continue;
        if (!Array.isArray(events)) { fail(`${where}.${type} 不是数组`); continue; }
        events.forEach((event, eventIndex) => {
          const at = `${where}.${type}[${eventIndex}]`;
          if (!event || typeof event !== 'object') { fail(`${at} 不是对象`); return; }
          if (!isBeat(event.startTime)) fail(`${at}.startTime 必须是整数三元组`);
          if (!isBeat(event.endTime)) fail(`${at}.endTime 必须是整数三元组`);
          const check = value => type === 'textEvents' ? typeof value === 'string'
            : type === 'colorEvents' ? Array.isArray(value) && value.length === 3 && value.every(Number.isFinite)
            : type === 'paintEvents' ? true : Number.isFinite(value);
          if (!check(event.start) || !check(event.end)) fail(`${at} 的 start/end 类型不对（${type}）`);
          if (event.easingLeft !== undefined && !Number.isFinite(event.easingLeft)) fail(`${at}.easingLeft 必须是数字`);
          if (event.easingRight !== undefined && !Number.isFinite(event.easingRight)) fail(`${at}.easingRight 必须是数字`);
        });
      }
    });

    if ((line.notes ?? []).length && !layers.length) warnings.push(`${where} 有音符但没有任何事件层（Phira 里会渲染不出来）`);
  });
  return { errors, warnings };
}

function chartStats(chart) {
  const lines = chart.judgeLineList ?? [];
  const noteCounts = lines.map(line => (line.notes ?? []).length);
  const events = {};
  for (const type of [...EVENT_TYPES, ...EXTENDED_TYPES]) {
    events[type] = lines.reduce((sum, line) => sum + [...(line.eventLayers ?? []), line.extended].filter(Boolean)
      .reduce((inner, layer) => inner + (layer[type] ?? []).length, 0), 0);
  }
  return {
    lines: lines.length,
    notes: noteCounts.reduce((a, b) => a + b, 0),
    notesPerLine: noteCounts,
    events,
    bpm: chart.BPMList?.length ?? 0,
    groups: chart.judgeLineGroup?.length ?? 0,
    noiseAreas: chart.blockAreaList?.length ?? 0,
    rpeVersion: chart.META?.RPEVersion ?? 0,
  };
}

/* ---------------------------------------------------------------- 桥梁本体 */

export function createBridge(api) {
  const editor = api.editor;
  const revisions = new WeakMap();
  let revisionSeed = 0;
  let lastOp = null;
  let paused = false;
  let chip = null;

  const chartOrThrow = () => {
    if (!editor.hasDocument || !editor.chart) throw new Error('当前没有打开的谱面');
    return editor.chart;
  };
  const revisionOf = chart => {
    if (!chart) return null;
    if (!revisions.has(chart)) revisions.set(chart, ++revisionSeed);
    return revisions.get(chart);
  };
  // 窗口被遮挡/最小化时 requestAnimationFrame 会被浏览器节流到 0，所以每帧都要有上限，
  // 否则一次提交会把整个命令挂死。
  const nextFrame = () => new Promise(resolve => {
    let done = false;
    const finish = () => { if (!done) { done = true; resolve(); } };
    requestAnimationFrame(finish);
    setTimeout(finish, 60);
  });
  const settle = async (frames = Number(api.settings.get('settle-frames')) || 0) => {
    for (let i = 0; i < frames; i++) await nextFrame();
    editor.invalidate(); editor.render();
    await nextFrame();
  };

  const updateChip = text => {
    if (chip && chip.isConnected) chip.querySelector('[data-bridge-label]').textContent = text;
  };

  const ops = {
    /* ---- 只读 ---- */
    ping: () => ({ pong: true, protocol: 'rpen-bridge/1', modVersion: api.manifest.version }),

    status() {
      const chart = editor.hasDocument ? editor.chart : null;
      return {
        hasDocument: editor.hasDocument,
        chartName: editor.chartName,
        dirty: editor.dirty,
        home: editor.home,
        pane: editor.activePane,
        revision: revisionOf(chart),
        lines: chart?.judgeLineList?.length ?? 0,
        notes: chart ? chartStats(chart).notes : 0,
        seconds: editor.chartSeconds(),
        beat: editor.currentBeat(),
        playing: Boolean(editor.playback?.playing ?? editor.playback?.isPlaying),
        paused,
        offset: editor.chart?.META?.offset ?? 0,
      };
    },

    context() {
      const chart = chartOrThrow();
      return {
        revision: revisionOf(chart),
        meta: chart.META,
        bpmList: chart.BPMList,
        groups: chart.judgeLineGroup ?? [],
        offset: chart.META?.offset ?? 0,
        seconds: editor.chartSeconds(),
        beat: editor.currentBeat(),
        song: chart.META?.song ?? '',
        stats: chartStats(chart),
        lines: (chart.judgeLineList ?? []).map((line, index) => ({
          index,
          name: line.Name,
          father: line.father ?? -1,
          layers: (line.eventLayers ?? []).length,
          notes: (line.notes ?? []).length,
          events: Object.fromEntries([...EVENT_TYPES, ...EXTENDED_TYPES]
            .map(type => [type, [...(line.eventLayers ?? []), line.extended].filter(Boolean)
              .reduce((sum, layer) => sum + (layer[type] ?? []).length, 0)]).filter(([, count]) => count)),
        })),
        selection: {
          line: editor.session?.lineIndex ?? 0,
          notes: editor.session?.selection ? [...editor.session.selection] : [],
        },
      };
    },

    get({ path, fields } = {}) {
      const value = pointerGet(chartOrThrow(), path ?? '');
      if (!fields?.length || value == null || typeof value !== 'object') return value;
      const pick = item => Object.fromEntries(fields.map(field => [field, pointerGet(item, '/' + field)]));
      return Array.isArray(value) ? value.map(pick) : pick(value);
    },

    /**
     * 结构化查询。path 指向数组（默认 /judgeLineList）；
     * where: [{field, op, value}]，op ∈ eq neq gt gte lt lte in contains exists；
     * sort: {field, desc}；fields 投影；offset/limit 分页。
     */
    query({ path = '/judgeLineList', where = [], sort, fields, offset = 0, limit = 100 } = {}) {
      const root = chartOrThrow();
      const list = pointerGet(root, path);
      if (!Array.isArray(list)) throw new Error(`路径不是数组: ${path}`);
      const test = (item, rule) => {
        const value = rule.field.split('.').reduce((node, key) => node?.[key], item);
        switch (rule.op ?? 'eq') {
          case 'eq': return value === rule.value;
          case 'neq': return value !== rule.value;
          case 'gt': return value > rule.value;
          case 'gte': return value >= rule.value;
          case 'lt': return value < rule.value;
          case 'lte': return value <= rule.value;
          case 'in': return (rule.value ?? []).includes(value);
          case 'contains': return typeof value === 'string' ? value.includes(rule.value) : Array.isArray(value) && value.includes(rule.value);
          case 'exists': return rule.value === false ? value === undefined : value !== undefined;
          default: throw new Error(`未知比较: ${rule.op}`);
        }
      };
      let rows = list.map((item, index) => ({ index, item }));
      if (where.length) rows = rows.filter(row => where.every(rule => test(row.item, rule)));
      if (sort?.field) {
        const direction = sort.desc ? -1 : 1;
        rows = [...rows].sort((a, b) => {
          const av = sort.field.split('.').reduce((node, key) => node?.[key], a.item);
          const bv = sort.field.split('.').reduce((node, key) => node?.[key], b.item);
          return av === bv ? 0 : (av > bv ? 1 : -1) * direction;
        });
      }
      const total = rows.length;
      rows = rows.slice(Math.max(0, offset), Math.max(0, offset) + Math.max(0, limit));
      const project = item => fields?.length
        ? Object.fromEntries(fields.map(field => [field, field.split('.').reduce((node, key) => node?.[key], item)]))
        : item;
      return { path, total, offset, returned: rows.length, rows: rows.map(row => ({ index: row.index, ...project(row.item) })) };
    },

    stats() {
      return { revision: revisionOf(chartOrThrow()), ...chartStats(chartOrThrow()) };
    },

    validate() {
      const chart = chartOrThrow();
      return { revision: revisionOf(chart), ...checkChart(chart) };
    },

    /* ---- 写入（全部走 commit，可一步撤销） ---- */
    /**
     * ops: [{op:'set'|'remove'|'insert'|'append', path, value}]
     * 先克隆 → 逐条应用 → 结构自检 → commit。dryRun 只回报计划，不动谱面。
     */
    patch({ ops: list = [], label = 'bridge: patch', dryRun = false } = {}) {
      if (!Array.isArray(list) || !list.length) throw new Error('patch 需要非空的 ops 数组');
      if (paused) throw new Error('桥接已被暂停（在角标或界面恢复后再调用）');
      const before = chartOrThrow();
      const next = structuredClone(before);
      for (const item of list) {
        const { op, path, value } = item ?? {};
        if (!path) throw new Error(`patch 缺少 path: ${JSON.stringify(item)}`);
        if (op === 'set') pointerSet(next, path, value);
        else if (op === 'remove') pointerRemove(next, path);
        else if (op === 'insert') pointerInsert(next, path, value);
        else if (op === 'append') pointerAppend(next, path, value);
        else if (op === 'replace') pointerSet(next, path, value);
        else throw new Error(`未知 patch op: ${op}`);
      }
      const report = checkChart(next);
      const plan = { label, count: list.length, ops: list.map(item => ({ op: item.op, path: item.path })), ...report };
      if (dryRun) return { dryRun: true, ...plan, stats: chartStats(next) };
      if (report.errors.length) throw new Error('结构自检未通过：' + report.errors.slice(0, 5).join('；'));
      editor.commit(label, next);
      return { ok: true, ...plan, revision: revisionOf(editor.chart), stats: chartStats(editor.chart) };
    },

    /**
     * 在谱面副本上跑一段 JS（ES module），默认导出 async 函数接收 (chart, helpers)。
     * 返回 {chart} 或 {chart, result}；chart 省略则视为原地修改。
     */
    async script({ source, label = 'bridge: script', dryRun = false, timeoutMs = 15000 } = {}) {
      if (!source || typeof source !== 'string') throw new Error('script 需要 source');
      if (paused) throw new Error('桥接已被暂停（在角标或界面恢复后再调用）');
      const before = chartOrThrow();
      const draft = structuredClone(before);
      const helpers = {
        bt: (bar, num = 0, den = 1) => [bar, num, den],
        fromNumber: value => [Math.trunc(value), 0, 1],
        note: (type, beat, positionX, endBeat) => ({
          type,
          startTime: Array.isArray(beat) ? beat : [Number(beat), 0, 1],
          endTime: Array.isArray(endBeat ?? beat) ? (endBeat ?? beat) : [Number(endBeat ?? beat), 0, 1],
          positionX, above: 1, isFake: 0, speed: 1, size: 1, yOffset: 0, visibleTime: 999999, alpha: 255,
        }),
        event: (start, end, startBeat, endBeat, easingType = 1) => ({
          startTime: Array.isArray(startBeat) ? startBeat : [Number(startBeat), 0, 1],
          endTime: Array.isArray(endBeat) ? endBeat : [Number(endBeat), 0, 1],
          start, end, easingType, easingLeft: 0, easingRight: 1, bezier: 0, bezierPoints: [0, 1, 0, 1], linkgroup: 0,
        }),
        clone: value => structuredClone(value),
        stats: () => chartStats(draft),
        log: (...args) => api.log('[bridge]', ...args),
      };
      const moduleSource = `export default async function bridgeScript(chart, api){\n${source}\n}`;
      const url = URL.createObjectURL(new Blob([moduleSource], { type: 'text/javascript' }));
      let outcome;
      try {
        const module = await import(url);
        const runner = module.default;
        outcome = await Promise.race([
          Promise.resolve(runner(draft, helpers)),
          new Promise((_, reject) => setTimeout(() => reject(new Error(`脚本超时（${timeoutMs}ms）`)), timeoutMs)),
        ]);
      } finally { URL.revokeObjectURL(url); }
      const next = outcome && typeof outcome === 'object' && outcome.chart ? outcome.chart : draft;
      const result = outcome && typeof outcome === 'object' && 'chart' in outcome ? outcome.result : undefined;
      const report = checkChart(next);
      if (dryRun) return { dryRun: true, ...report, result, stats: chartStats(next) };
      if (report.errors.length) throw new Error('结构自检未通过：' + report.errors.slice(0, 5).join('；'));
      editor.commit(label, next);
      return { ok: true, label, ...report, result, revision: revisionOf(editor.chart), stats: chartStats(editor.chart) };
    },

    /**
     * 转发到编辑器**内置命令注册表**——也就是原项目 AI 面板用的那一整套
     * （text_fit / noise_fit / curve_notes / trajectory_* / line_manage …）。
     * 不带 name 时列出全部命令。
     *
     * 这是"不重写也全覆盖"的正路：原生生成器几百行算法，自己抄一遍只会抄歪。
     * 代价是放开了原生的审批环节（permission:'full'），所以：
     * **归属仍是本桥接的一次 commit，撤销一次就回退**，但危险操作要自己掂量。
     */
    async cmd({ name, args = {}, permission = 'full', list = false } = {}) {
      const registry = editor.agent?.commands;
      if (!registry) throw new Error('当前构建没有暴露 editor.agent.commands');
      if (list || !name) {
        const tools = registry.tools();
        return {
          count: tools.length,
          tools: tools.map(item => ({ name: item.function.name, description: item.function.description })),
        };
      }
      const tool = registry.tools().find(item => item.function.name === name);
      if (!tool) throw new Error(`内置命令里没有 ${name}`);
      if (paused) throw new Error('桥接已被暂停（在角标或界面恢复后再调用）');
      const payload = { ...args };
      // 原生写命令要求带 revision（形如 chart_12）。编辑器没有暴露 getter，
      // 就用它自己的只读命令现取一次，永远和它一致。
      if ((tool.function.parameters?.required ?? []).includes('revision') && payload.revision == null) {
        const probe = await registry.execute('editor_context', {}, { permission: 'full' });
        payload.revision = probe?.result?.revision;
      }
      const before = revisionOf(editor.chart);
      const outcome = await registry.execute(name, payload, { permission });
      return {
        command: name,
        ...outcome,
        nativeRevision: payload.revision ?? null,
        revisionBefore: before,
        revision: revisionOf(editor.chart),
        stats: editor.hasDocument ? chartStats(editor.chart) : null,
      };
    },

    travel({ direction = 'undo' } = {}) {
      if (direction !== 'undo' && direction !== 'redo') throw new Error('direction 只能是 undo / redo');
      const before = revisionOf(editor.chart);
      editor.session.travel(direction);
      editor.invalidate(); editor.render();
      return { ok: true, direction, revision: revisionOf(editor.chart), changed: before !== revisionOf(editor.chart) };
    },

    seek({ seconds, beat, pause = true } = {}) {
      if (Number.isFinite(beat)) editor.seekBeat(beat, pause);
      else if (Number.isFinite(seconds)) editor.seek(seconds, { pause });
      else throw new Error('seek 需要 seconds 或 beat');
      return { seconds: editor.chartSeconds(), beat: editor.currentBeat() };
    },

    async play() { await editor.play(); return { playing: true, seconds: editor.chartSeconds() }; },
    pause() { editor.pause(); return { playing: false, seconds: editor.chartSeconds() }; },
    preview({ visible = true } = {}) { editor.setPreview(Boolean(visible), { stay: true }); return { visible: Boolean(visible) }; },
    line({ index = 0 } = {}) { editor.selectLine(index); return { line: index }; },
    notify({ text = '', level = 'success' } = {}) { editor.notify(String(text), level); return { ok: true }; },
    async save() { await editor.save(); return { ok: true, dirty: editor.dirty }; },
    pauseBridge({ value = true } = {}) {
      paused = Boolean(value);
      updateChip(paused ? '已暂停' : lastOp ?? '就绪');
      return { paused };
    },
  };

  /* ---- 操作看板：让主人一眼看到 agent 正在干什么 ---- */
  let hud = null;
  let hudTimer = null;
  const hudLog = [];

  const hudEnsure = () => {
    if (!api.settings.get('show-hud')) return null;
    if (hud) return hud;
    hud = document.createElement('div');
    hud.dataset.modInteractive = 'true';
    hud.style.cssText = 'position:fixed;right:12px;top:56px;z-index:61;width:236px;' +
      'padding:8px 10px;border-radius:9px;background:rgba(16,17,22,.86);color:#e6e6ee;' +
      'font:11px/1.55 ui-monospace,SFMono-Regular,Consolas,monospace;' +
      'border:1px solid rgba(120,255,200,.18);box-shadow:0 6px 22px rgba(0,0,0,.35);' +
      'backdrop-filter:blur(8px);user-select:none;transition:opacity .18s';
    hud.innerHTML = '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px">' +
      '<span style="color:#7bffc8;letter-spacing:.08em">AGENT</span>' +
      '<span data-hud-time style="color:#8b8b99"></span></div>' +
      '<div data-hud-op style="color:#fff;font-weight:600;margin-bottom:2px">待命</div>' +
      '<div data-hud-detail style="color:#a9a9b8;word-break:break-all;min-height:14px"></div>' +
      '<div data-hud-bar style="height:2px;margin:6px 0 5px;background:rgba(255,255,255,.08);border-radius:2px;overflow:hidden">' +
      '<i style="display:block;height:100%;width:0;background:#7bffc8;transition:width .2s"></i></div>' +
      '<div data-hud-log style="color:#8f8f9e;font-size:10px;max-height:66px;overflow:hidden"></div>';
    api.mount(hud);
    api.dispose(() => hud?.remove());
    return hud;
  };

  const hudPaint = (op, detail, tone = '#7bffc8') => {
    const node = hudEnsure();
    if (!node) return;
    const bar = node.querySelector('[data-hud-bar] i');
    node.querySelector('[data-hud-time]').textContent = new Date().toLocaleTimeString('zh-CN', { hour12: false });
    node.querySelector('[data-hud-op]').textContent = op;
    node.querySelector('[data-hud-op]').style.color = tone;
    node.querySelector('[data-hud-detail]').textContent = detail || '';
    if (bar) bar.style.width = '38%';
    node.querySelector('[data-hud-log]').innerHTML = hudLog.slice(-5).map(line => '· ' + line).join('<br>');
    node.style.opacity = '1';
  };

  const hudIdle = () => {
    const bar = hud?.querySelector('[data-hud-bar] i');
    if (bar) bar.style.width = '100%';
    if (hudTimer) clearTimeout(hudTimer);
    hudTimer = setTimeout(() => { if (hud) hud.style.opacity = '0.55'; }, 2200);
  };

  const hudFlash = ok => {
    const frame = document.createElement('div');
    frame.style.cssText = 'position:fixed;inset:0;z-index:59;pointer-events:none;' +
      `box-shadow:inset 0 0 0 2px ${ok ? 'rgba(123,255,200,.55)' : 'rgba(255,110,110,.6)'};` +
      'opacity:1;transition:opacity .5s';
    api.mount(frame);
    requestAnimationFrame(() => { frame.style.opacity = '0'; });
    setTimeout(() => frame.remove(), 620);
  };

  const hudSummary = value => {
    if (!value || typeof value !== 'object') return String(value ?? '').slice(0, 48);
    if (typeof value.notes === 'number') return `notes ${value.notes}`;
    if (value.ok && value.revision !== undefined) return `ok · rev ${value.revision}`;
    if (value.ok) return 'ok';
    return JSON.stringify(value).slice(0, 48);
  };

  const call = async (op, args = {}) => {
    const handler = ops[op];
    if (!handler) throw new Error(`未知操作: ${op}（可用：${Object.keys(ops).join(', ')}）`);
    if (paused && op !== 'ping' && op !== 'status' && op !== 'pauseBridge') throw new Error('桥接已被暂停');
    const quiet = op === 'status' || op === 'ping';
    if (!quiet) hudPaint(op, JSON.stringify(args ?? {}).slice(0, 56));
    const started = performance.now();
    try {
      const value = await handler(args ?? {});
      lastOp = op;
      updateChip(`${op} ✓`);
      if (!quiet) {
        hudLog.push(`${op} ✓ ${hudSummary(value)}`);
        hudPaint(`${op} ✓`, hudSummary(value));
        hudIdle();
        hudFlash(true);
      }
      if (op !== 'status' && op !== 'ping' && op !== 'get' && op !== 'query') await settle();
      return value;
    } catch (error) {
      updateChip(`${op} ✗`);
      hudLog.push(`${op} ✗ ${String(error.message || error).slice(0, 40)}`);
      hudPaint(`${op} ✗`, String(error.message || error).slice(0, 60), '#ff6e6e');
      hudIdle();
      hudFlash(false);
      throw error;
    }
  };

  const bridge = {
    protocol: 'rpen-bridge/1',
    get version() { return api.manifest.version; },
    get paused() { return paused; },
    get ready() { return true; },
    ops: Object.keys(ops),
    call,
    ...Object.fromEntries(Object.entries(ops).map(([name, fn]) => [name, args => call(name, args)])),
  };

  /* ---- 角标：看得见、点得停 ---- */
  if (api.settings.get('show-chip')) {
    chip = document.createElement('div');
    chip.dataset.modInteractive = 'true';
    chip.style.cssText = 'position:fixed;left:10px;bottom:38px;z-index:60;display:flex;gap:6px;align-items:center;' +
      'padding:4px 8px;border-radius:7px;background:rgba(20,20,26,.82);color:#d8d8e0;font:11px/1.4 system-ui;' +
      'border:1px solid rgba(255,255,255,.12);backdrop-filter:blur(6px);user-select:none';
    const label = document.createElement('span');
    label.dataset.bridgeLabel = '';
    label.textContent = '桥接就绪';
    const toggle = document.createElement('button');
    toggle.textContent = '暂停';
    toggle.style.cssText = 'all:unset;cursor:pointer;padding:1px 6px;border-radius:4px;background:rgba(255,255,255,.12);color:inherit';
    toggle.onclick = () => {
      paused = !paused;
      toggle.textContent = paused ? '恢复' : '暂停';
      label.textContent = paused ? '已暂停' : lastOp ?? '就绪';
      api.notify(paused ? '本地桥接已暂停' : '本地桥接已恢复', 'warning');
    };
    chip.append(label, toggle);
    api.mount(chip);
    api.dispose(() => chip?.remove());
  }

  window.rpenBridge = bridge;

  api.commands.register({
    id: 'bridge-status',
    title: '本地桥接：查看状态',
    run: () => {
      const status = ops.status();
      editor.notify(`桥接 ${status.paused ? '已暂停' : '就绪'} · ${status.chartName || '无谱面'} · ${status.notes} 音符`, 'success');
      return status;
    },
  });

  api.dispose(() => {
    if (window.rpenBridge === bridge) delete window.rpenBridge;
    chip?.remove();
  });

  api.log('rpen-bridge ready', api.manifest.version);
  return bridge;
}

export default function activate(api) {
  createBridge(api);
}