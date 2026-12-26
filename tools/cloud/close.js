const btn = [...document.querySelectorAll('button')].find(b => /Close/i.test(b.textContent||''));
if (btn) { btn.click(); return 'closed'; }
const dlg = document.querySelector('dialog[open]'); if (dlg) { dlg.close(); return 'dialog closed'; }
return 'none';
