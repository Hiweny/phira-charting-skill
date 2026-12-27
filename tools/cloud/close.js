const dlg = document.querySelector('dialog[open]');
if (!dlg) return 'no dialog';
const btn = dlg.querySelector('.rpas-close') || [...dlg.querySelectorAll('button')].find(b => /Close|关闭/i.test(b.textContent || ''));
if (!btn) throw new Error('对话框没有可靠关闭按钮，不强制 DOM close，以免 Render Studio 状态残留');
btn.click();
await new Promise(resolve => setTimeout(resolve, 500));
return document.querySelector('dialog[open]') ? 'still open' : 'closed';
