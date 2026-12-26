const dlg = document.querySelector('dialog[open]');
if (!dlg) return JSON.stringify({open:false});
const text = dlg.innerText;
const saved = text.match(/Saved: (\S+)/);
const progress = text.match(/Encoding (\d+) \/ (\d+)/);
return JSON.stringify({open:true, saved: saved ? saved[1] : null, progress: progress ? progress[1]+'/'+progress[2] : null});
