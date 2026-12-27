#!/bin/bash
# 批量逆推：对每个样本跑 reverse 画像 + 四阶段截图 + 拼图
cd /home/user/Doubao/chats/38461887088337154
set -u
for cid in "$@"; do
  bpm=$(python3 - "$cid" <<'PY'
import json,sys,yaml
cid=sys.argv[1]
info=yaml.safe_load(open(f'samples/{cid}/info.yml',encoding='utf-8'))
j=json.load(open(f'samples/{cid}/'+info['chart'],encoding='utf-8'))
print(j['BPMList'][0]['bpm'])
PY
)
  win=$(python3 - "$cid" <<'PY'
import json,sys,yaml
cid=sys.argv[1]
info=yaml.safe_load(open(f'samples/{cid}/info.yml',encoding='utf-8'))
j=json.load(open(f'samples/{cid}/'+info['chart'],encoding='utf-8'))
def bt(v): return v[0]+v[1]/v[2]
# 选音符最多的 6 秒窗口（主载线）
best=None
for i,l in enumerate(j['judgeLineList'][:3]):
    ts=sorted(bt(n['startTime']) for n in (l.get('notes') or []))
    for k in range(0,max(1,len(ts)-20),5):
        t=ts[k]
        c=sum(1 for x in ts if t<=x<t+6)
        if best is None or c>best[0]: best=(c,t)
b=best[1]; bpm=j['BPMList'][0]['bpm']
s0=b*60.0/bpm; print(f"{s0:.2f} {s0+6:.2f}")
PY
)
  s=$(echo $win | cut -d' ' -f1); e=$(echo $win | cut -d' ' -f2)
  mid=$(python3 -c "print(f'{float('$s')+1.5:.2f}')")
  echo "== $cid bpm=$bpm win=$s-$e"
  python3 phira-charting-skill/tools/reverse.py samples/$cid --bpm $bpm > frames/rev-$cid.md 2>&1
  python3 phira-charting-skill/tools/repro_stage.py samples/$cid charts/Rp$cid --start $s --end $e --bpm $bpm >/dev/null 2>&1
  node tools/rpe.mjs load samples/$cid >/dev/null 2>&1
  node tools/rpe.mjs seek $mid --preview >/dev/null 2>&1
  node tools/rpe.mjs shot frames/rp-$cid-orig.png >/dev/null 2>&1
  for st in 1 2 3 4; do
    node tools/rpe.mjs load charts/Rp$cid/S$st >/dev/null 2>&1
    node tools/rpe.mjs seek $mid --preview >/dev/null 2>&1
    node tools/rpe.mjs shot frames/rp-$cid-S$st.png >/dev/null 2>&1
  done
  python3 - "$cid" <<'PY'
import sys
from PIL import Image, ImageDraw
cid=sys.argv[1]
crop=(0,205,1060,722); sc=0.5
ims=[Image.open(f'frames/rp-{cid}-{tag}.png').crop(crop) for tag in ('orig','S1','S2','S3','S4')]
ims=[im.resize((int(im.width*sc),int(im.height*sc))) for im in ims]
w,h=ims[0].size
c=Image.new('RGB',(w*3,(h+20)*2),(8,8,10))
for k,im in enumerate(ims): c.paste(im,((k%3)*w,(k//3)*(h+20)))
d=ImageDraw.Draw(c)
for k,t in enumerate(['ORIGINAL chart','S1 line only','S2 +rotate','S3 +moveX/Y','S4 +notes']):
    d.text(((k%3)*w+8,(k//3)*(h+20)+h+2),t,fill=(235,235,235))
c.save(f'frames/stage-{cid}.png'); print('sheet',cid,c.size)
PY
done
