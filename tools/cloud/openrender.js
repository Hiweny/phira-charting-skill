const btn = [...document.querySelectorAll('button')].find(b => /^Render$/i.test((b.textContent||'').trim()));
if (!btn) return 'no render button';
btn.click();
await new Promise(r => setTimeout(r, 600));
const dlg = document.querySelector('dialog[open]');
if (!dlg) return 'no dialog';
return JSON.stringify({text: dlg.innerText.slice(0, 800), fields: [...dlg.querySelectorAll('input,select')].map(i => [i.type||i.tagName, i.id||i.name, i.value])});
