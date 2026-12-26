const START = __START__, END = __END__, NAME = "__NAME__";
const dlg = document.querySelector('dialog[open]');
if (!dlg) throw new Error('没有渲染对话框');
const setVal = (el, v) => {
  if (!el) throw new Error('缺少渲染字段');
  if (el.type === 'number') el.step = 'any';
  el.value = v;
  el.dispatchEvent(new Event('input', {bubbles:true}));
  el.dispatchEvent(new Event('change', {bubbles:true}));
};
setVal(dlg.querySelector('[data-rpas-key="start"]'), String(START));
setVal(dlg.querySelector('[data-rpas-key="end"]'), String(END));
setVal(dlg.querySelector('[data-rpas-key="fileName"]'), NAME);
await new Promise(r => setTimeout(r, 500));
const actualStart = Number(dlg.querySelector('[data-rpas-key="start"]').value);
const actualEnd = Number(dlg.querySelector('[data-rpas-key="end"]').value);
if (Math.abs(actualStart - START) > .001 || Math.abs(actualEnd - END) > .001) {
  throw new Error(`渲染范围写入失败: ${actualStart}-${actualEnd} != ${START}-${END}`);
}
const renderBtn = dlg.querySelector('.rpas-render');
if (!renderBtn) throw new Error('没有 Render video 按钮');
renderBtn.click();
await new Promise(r => setTimeout(r, 1000));
return JSON.stringify({start: actualStart, end: actualEnd, name: NAME, rendering: renderBtn.hidden});
