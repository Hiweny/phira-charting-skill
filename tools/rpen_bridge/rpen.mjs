#!/usr/bin/env node
// rpen.mjs — 从命令行驱动 Re:PhiEdit Next 里的 window.rpenBridge（模组 rpen-bridge）。
//
// 前提：编辑器以 --remote-debugging-port=9222 启动（开始菜单快捷方式已带该参数）。
// 用法：
//   node tools/rpen_bridge/rpen.mjs status
//   node tools/rpen_bridge/rpen.mjs context
//   node tools/rpen_bridge/rpen.mjs patch '{"ops":[{"op":"set","path":"/META/level","value":"13"}]}'
//   node tools/rpen_bridge/rpen.mjs script --file draft.mjs
//   node tools/rpen_bridge/rpen.mjs shot frames/00.png
//   node tools/rpen_bridge/rpen.mjs shots frames/sec1 --beats 8,12,16 --preview
//   node tools/rpen_bridge/rpen.mjs setfile "#file-input" chart.json   # 打开磁盘上的谱面
//   node tools/rpen_bridge/rpen.mjs dump charts/歌名 --song assets/songs/x.mp3 --illustration assets/illustrations/x.png
//   node tools/rpen_bridge/rpen.mjs eval "return window.rpenBridge.ops"
//
// 依赖：Node 18+（用全局 fetch / WebSocket）。不引三方包。

import { readFile, writeFile, mkdir, copyFile } from 'node:fs/promises';
import { dirname, basename } from 'node:path';

const args = process.argv.slice(2);
const portFlag = args.findIndex(a => a === '--port');
const port = portFlag >= 0 ? Number(args.splice(portFlag, 2)[1]) : Number(process.env.RPEN_DEBUG_PORT || 9222);
const fileFlag = args.indexOf('--file');
const fromFile = fileFlag >= 0 ? args.splice(fileFlag, 2)[1] : null;

const [command = 'status', ...rest] = args;

async function findTarget() {
  let targets;
  try {
    targets = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  } catch (error) {
    throw new Error(`连不上 ${port} 端口。请先用带 --remote-debugging-port=${port} 的方式启动编辑器。(${error.message})`);
  }
  const page = targets.find(t => t.type === 'page' && /rpe:|index\.html/.test(t.url)) ?? targets.find(t => t.type === 'page');
  if (!page) throw new Error('没找到可用的页面目标');
  return page;
}

class Cdp {
  constructor(url) { this.url = url; this.seq = 0; this.pending = new Map(); }
  open() {
    return new Promise((resolve, reject) => {
      this.ws = new WebSocket(this.url);
      this.ws.addEventListener('open', () => resolve(this));
      this.ws.addEventListener('error', event => reject(new Error('CDP 连接失败: ' + (event?.message ?? 'unknown'))));
      this.ws.addEventListener('message', event => {
        let message;
        try { message = JSON.parse(event.data); } catch { return; }
        if (message.id == null) return;
        const entry = this.pending.get(message.id);
        if (!entry) return;
        this.pending.delete(message.id);
        if (message.error) entry.reject(new Error(message.error.message));
        else entry.resolve(message.result);
      });
    });
  }
  send(method, params = {}) {
    const id = ++this.seq;
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        if (this.pending.delete(id)) reject(new Error(`${method} 超时`));
      }, 60000);
      timer.unref?.();
      this.pending.set(id, {
        resolve: value => { clearTimeout(timer); resolve(value); },
        reject: error => { clearTimeout(timer); reject(error); },
      });
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }
  close() { try { this.ws?.close(); } catch {} }
}

async function evaluate(cdp, expression) {
  const result = await cdp.send('Runtime.evaluate', {
    expression, awaitPromise: true, returnByValue: true, userGesture: true,
  });
  if (result.exceptionDetails) {
    const detail = result.exceptionDetails;
    const message = detail.exception?.description ?? detail.text ?? '页面执行出错';
    throw new Error(message);
  }
  return result.result?.value;
}

function print(value) {
  if (value === undefined) console.log('(undefined)');
  else if (typeof value === 'string') console.log(value);
  else console.log(JSON.stringify(value, null, 2));
}

async function main() {
  if (command === 'eval') {
    const source = fromFile ? await readFile(fromFile, 'utf8') : rest.join(' ');
    if (!source) throw new Error('eval 需要一段表达式');
    const page = await findTarget();
    const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
    try { print(await evaluate(cdp, `(async () => { ${source} })()`)); } finally { cdp.close(); }
    return;
  }

  if (command === 'setfile') {
    const [selector, ...paths] = rest;
    if (!selector || !paths.length) throw new Error('setfile 需要选择器与文件路径');
    const page = await findTarget();
    const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
    try {
      const { root } = await cdp.send('DOM.getDocument', { depth: -1, pierce: true });
      const { nodeId } = await cdp.send('DOM.querySelector', { nodeId: root.nodeId, selector });
      if (!nodeId) throw new Error(`页面上找不到 ${selector}`);
      await cdp.send('DOM.setFileInputFiles', { files: paths, nodeId });
      console.log(`已向 ${selector} 注入 ${paths.length} 个文件`);
    } finally { cdp.close(); }
    return;
  }

  if (command === 'shots') {
    // 批量：定点 seek + 截图。曲线轨迹在单帧上看不出弧度，必须多取几张对比。
    const raw = rest.slice();
    const takeFlag = name => { const index = raw.indexOf(name); return index >= 0 ? raw.splice(index, 2)[1] : null; };
    const beats = takeFlag('--beats');
    const seconds = takeFlag('--seconds');
    const preview = raw.includes('--preview') ? (raw.splice(raw.indexOf('--preview'), 1), true) : false;
    const outDir = raw[0] ?? 'frames';
    const targets = beats
      ? beats.split(',').map(v => ({ beat: Number(v) }))
      : seconds ? seconds.split(',').map(v => ({ seconds: Number(v) })) : [];
    if (!targets.length) throw new Error('shots 需要 --beats 8,12,16 或 --seconds 1,2,3');
    const page = await findTarget();
    const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
    const saved = [];
    try {
      if (preview) {
        try { await evaluate(cdp, `(async () => window.rpenBridge.call('preview', {visible: true}))()`); } catch {}
      }
      for (const target of targets) {
        const label = target.beat !== undefined ? `beat-${target.beat}` : `sec-${target.seconds}`;
        let warning = null;
        try {
          await evaluate(cdp, `(async () => window.rpenBridge.call('seek', ${JSON.stringify({ ...target, pause: true })}))()`);
        } catch (error) {
          // 超时不等于没执行：照样拍一张，由调用者从画面自行判断
          warning = error?.message ?? String(error);
        }
        await new Promise(resolve => setTimeout(resolve, 140));
        const shot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
        const file = `${outDir}/${label}.png`;
        await mkdir(dirname(file), { recursive: true });
        await writeFile(file, Buffer.from(shot.data, 'base64'));
        saved.push(warning ? { file, warning } : { file });
      }
    } finally { cdp.close(); }
    print(saved);
    return;
  }

  if (command === 'dump') {
    // 落盘：把编辑器里当前的谱面写成磁盘工程（chart.json + info.yml + 素材），
    // 这样编辑器随时可以关掉，后续打包/改稿都不再依赖它。
    const raw = rest.slice();
    const flag = name => { const index = raw.indexOf(name); return index >= 0 ? raw.splice(index, 2)[1] : null; };
    const songSrc = flag('--song');
    const illusSrc = flag('--illustration');
    const overrides = {
      difficulty: flag('--difficulty'),
      level: flag('--level'),
      charter: flag('--charter'),
      composer: flag('--composer'),
      illustrator: flag('--illustrator'),
      name: flag('--name'),
    };
    const dir = raw[0];
    if (!dir) throw new Error('dump 需要输出目录，例：dump charts/曲名');
    const page = await findTarget();
    const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
    let chart;
    try {
      // 先序列化成字符串再回传，避免 CDP 深拷贝遇到非 JSON 值报错
      const text = await evaluate(cdp, `(async () => JSON.stringify(await window.rpenBridge.call('get', { path: '' })))()`);
      chart = JSON.parse(text);
    } finally { cdp.close(); }
    if (!chart || !chart.judgeLineList) throw new Error('拿到的不是谱面对象（编辑器里没开谱面？）');

    const meta = chart.META ?? {};
    const yaml = value => '"' + String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"') + '"';
    const fromLevel = String(meta.level ?? '').match(/(\d+(?:\.\d+)?)/);
    const difficulty = overrides.difficulty ?? (fromLevel ? fromLevel[1] : '10');
    const songName = songSrc ? basename(songSrc) : basename(String(meta.song ?? 'song.mp3').replace(/\\/g, '/'));
    const illusName = illusSrc
      ? basename(illusSrc)
      : basename(String(meta.illustration ?? meta.background ?? 'illustration.png').replace(/\\/g, '/'));

    await mkdir(dir, { recursive: true });
    await writeFile(`${dir}/chart.json`, JSON.stringify(chart));
    if (songSrc) await copyFile(songSrc, `${dir}/${songName}`);
    if (illusSrc) await copyFile(illusSrc, `${dir}/${illusName}`);

    const info = [
      `name: ${yaml(overrides.name ?? meta.name ?? 'Untitled')}`,
      `difficulty: ${difficulty}`,
      `level: ${yaml(overrides.level ?? meta.level ?? 'IN 1')}`,
      `charter: ${yaml(overrides.charter ?? meta.charter ?? '')}`,
      `composer: ${yaml(overrides.composer ?? meta.composer ?? '')}`,
      `illustrator: ${yaml(overrides.illustrator ?? meta.illustrator ?? meta.charter ?? '')}`,
      'chart: chart.json',
      'format: rpe',
      `music: ${yaml(songName)}`,
      `illustration: ${yaml(illusName)}`,
      'previewStart: 0.0',
      'aspectRatio: 1.7777778',
      'backgroundDim: 0.6',
      'lineLength: 6.0',
      `offset: ${Number(meta.offset ?? 0)}`,
      'intro: ""',
      '',
    ].join('\n');
    await writeFile(`${dir}/info.yml`, info);

    const missing = [];
    if (!songSrc) missing.push(`音乐（META.song = ${meta.song ?? '空'}，用 --song 指定）`);
    if (!illusSrc) missing.push(`曲绘（META.illustration = ${meta.illustration ?? '空'}，用 --illustration 指定）`);
    print({
      dir,
      wrote: ['chart.json', 'info.yml', ...(songSrc ? [songName] : []), ...(illusSrc ? [illusName] : [])],
      lines: chart.judgeLineList.length,
      notes: chart.judgeLineList.reduce((sum, line) => sum + (line.notes?.length ?? 0), 0),
      missing,
      next: `python tools/pack_phira.py ${dir}`,
    });
    return;
  }

  // asset <本地文件> [--binding background|song] [--name 包内文件名]
  // 走编辑器官方 asset_write（带 binding），比灌文件对话框可靠：素材真正进工程并绑定。
  if (command === 'asset') {
    const local = rest[0];
    if (!local) throw new Error('asset 需要本地文件路径');
    const bindingIndex = rest.indexOf('--binding');
    const binding = bindingIndex > -1 ? rest[bindingIndex + 1] : undefined;
    const nameIndex = rest.indexOf('--name');
    const name = nameIndex > -1 ? rest[nameIndex + 1] : basename(local).replace(/\\/g, '/');
    const bytes = await readFile(local);
    if (bytes.length > 1100000) throw new Error(`asset_write 的 base64 上限约 1.1MB，当前 ${bytes.length} 字节，先压小一点`);
    const payload = {
      name: 'asset_write',
      args: { path: name, action: 'write', base64: bytes.toString('base64'), ...(binding ? { binding } : {}) },
    };
    const page = await findTarget();
    const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
    try {
      const value = await evaluate(cdp, `(async () => {
        const bridge = window.rpenBridge;
        if (!bridge) throw new Error('页面里没有 window.rpenBridge：模组 rpen-bridge 未启用');
        return await bridge.call('cmd', ${JSON.stringify(payload)});
      })()`);
      print(value);
    } finally { cdp.close(); }
    return;
  }

  if (command === 'shot') {
    const file = rest[0];
    if (!file) throw new Error('shot 需要输出路径');
    const page = await findTarget();
    const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
    try {
      const shot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true });
      await mkdir(dirname(file), { recursive: true });
      await writeFile(file, Buffer.from(shot.data, 'base64'));
      console.log(file);
    } finally { cdp.close(); }
    return;
  }

  const payload = command === 'script' && fromFile
    ? { source: await readFile(fromFile, 'utf8') }
    : fromFile ? JSON.parse(await readFile(fromFile, 'utf8')) : (rest[0] ? JSON.parse(rest[0]) : {});
  const page = await findTarget();
  const cdp = await new Cdp(page.webSocketDebuggerUrl).open();
  try {
    const value = await evaluate(cdp, `(async () => {
      const bridge = window.rpenBridge;
      if (!bridge) throw new Error('页面里没有 window.rpenBridge：模组 rpen-bridge 未启用');
      return await bridge.call(${JSON.stringify(command)}, ${JSON.stringify(payload)});
    })()`);
    print(value);
  } finally { cdp.close(); }
}

main().then(() => process.exit(0)).catch(error => {
  console.error('× ' + (error?.message ?? error));
  process.exit(1);
});