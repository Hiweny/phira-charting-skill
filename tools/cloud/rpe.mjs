// Re:PhiEdit Next 本地 agent 入口（无需模组、无需 API Key）
// 依赖：编辑器打过 [linux-fix] 补丁（rpe:// 走 fs 读取）+ app.mjs 末尾暴露 window.__rpe
// 用法：
//   node tools/rpe.mjs status
//   node tools/rpe.mjs load charts/Love-Faces-IN13
//   node tools/rpe.mjs seek 66 --preview
//   node tools/rpe.mjs shot frames/a.png
//   node tools/rpe.mjs eval-file tools/foo.js
//   node tools/rpe.mjs cmd '{"name":"editor_context","args":{}}'

import { readFile, readdir } from 'node:fs/promises';
import { extname, join } from 'node:path';

const port = Number(process.env.RPEN_PORT || 9223);
const [op = 'status', ...rest] = process.argv.slice(2);

async function page() {
  const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
  const target = list.find(t => t.type === 'page');
  if (!target) throw new Error('没有页面目标');
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  let seq = 0;
  const pending = new Map();
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id && pending.has(message.id)) { pending.get(message.id)(message); pending.delete(message.id); }
  };
  await new Promise(resolve => ws.onopen = resolve);
  const send = (method, params = {}) => new Promise(resolve => { const id = ++seq; pending.set(id, resolve); ws.send(JSON.stringify({ id, method, params })); });
  const evaluate = async source => {
    const reply = await send('Runtime.evaluate', { expression: `(async () => { ${source} })()`, awaitPromise: true, returnByValue: true });
    if (reply.result?.exceptionDetails) throw new Error(reply.result.exceptionDetails.exception?.description ?? 'evaluate failed');
    return reply.result?.result?.value;
  };
  return { send, evaluate, close: () => ws.close() };
}

const shot = async (client, file) => {
  const { writeFile } = await import('node:fs/promises');
  const reply = await client.send('Page.captureScreenshot', { format: 'png' });
  if (!reply.result?.data) throw new Error('截图失败');
  await writeFile(file, Buffer.from(reply.result.data, 'base64'));
  return file;
};

const c = await page();
try {
  if (op === 'status') {
    console.log(await c.evaluate(`const r = window.__rpe; return JSON.stringify({ hasDocument: r.hasDocument, home: r.home, chartName: r.chartName, notes: r.hasDocument ? r.chart.judgeLineList.reduce((s,l)=>s+(l.notes?.length??0),0) : 0, seconds: r.hasDocument && r.chartSeconds ? (()=>{try{return r.chartSeconds()}catch{return 0}})() : 0, dirty: r.dirty });`));
  } else if (op === 'load') {
    const dir = rest[0];
    const { resolve } = await import('node:path');
    const names = (await readdir(dir)).filter(name => ['.json', '.mp3', '.ogg', '.wav', '.png', '.jpg', '.jpeg', '.glsl'].includes(extname(name).toLowerCase()) && !['info.yml', 'analysis.json'].includes(name));
    const chart = names.includes('chart.json') ? 'chart.json' : names.find(name => name.endsWith('.json'));
    const media = names.filter(name => name !== chart && (extname(name).toLowerCase() !== '.json' || name === 'extra.json'));
    const files = [join(dir, chart), ...media.map(name => join(dir, name))].map(p => resolve(p));
    const doc = await c.send('DOM.getDocument', { depth: -1, pierce: true });
    const q = await c.send('DOM.querySelector', { nodeId: doc.result.root.nodeId, selector: '#file-input' });
    await c.send('DOM.setFileInputFiles', { files: [], nodeId: q.result.nodeId });
    await new Promise(resolve => setTimeout(resolve, 150));
    await c.send('DOM.setFileInputFiles', { files, nodeId: q.result.nodeId });
    console.log(JSON.stringify({ injected: files.length, files }));
  } else if (op === 'seek') {
    const seconds = Number(rest[0]);
    const preview = rest.includes('--preview');
    console.log(await c.evaluate(`const r = window.__rpe; ${preview ? 'r.setPreview(true, { stay: true });' : ''} r.seek(${seconds}, { pause: true }); r.invalidate(); r.render(); await new Promise(res => setTimeout(res, 300)); return JSON.stringify({ seconds: r.chartSeconds() });`));
  } else if (op === 'shot') {
    console.log(await shot(c, rest[0]));
  } else if (op === 'eval-file') {
    console.log(await c.evaluate(await readFile(rest[0], 'utf8')));
  } else if (op === 'cmd') {
    const payload = JSON.parse(rest[0]);
    console.log(await c.evaluate(`const registry = window.__rpeCommands(); if (!registry) throw new Error('no commands'); const revision = (await registry.execute('editor_context', {}, { permission: 'full' }))?.result?.revision; const out = await registry.execute(${JSON.stringify(payload.name)}, Object.assign({}, ${JSON.stringify(payload.args ?? {})}, revision ? { revision } : {}), { permission: 'full' }); return JSON.stringify(out).slice(0, 4000);`));
  } else {
    throw new Error(`未知操作 ${op}`);
  }
} finally {
  c.close();
}