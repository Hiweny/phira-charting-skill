#!/bin/bash
# start|stop|eval <file>|shot <file>
BASE="/home/user/Doubao/chats/38461887088337154"
case "$1" in
  start)
    cd "$BASE/editor/RePhiEdit Next-linux-x64"
    RPE_RENDER_DIR="$BASE/exports/editor" setsid xvfb-run -a -s "-screen 0 1600x900x24" ./RePhiEdit-Next --no-sandbox --mute-audio --autoplay-policy=no-user-gesture-required --ignore-gpu-blocklist --enable-unsafe-swiftshader --use-gl=angle --use-angle=swiftshader --user-data-dir="$BASE/profile" >"$BASE/rpe.log" 2>&1 &
    echo $! > "$BASE/rpe.pid"
    sleep 14
    ;;
  stop)
    [ -f "$BASE/rpe.pid" ] && kill -- -$(cat "$BASE/rpe.pid") 2>/dev/null
    P=$(ss -ltnp 2>/dev/null | grep ':9223' | grep -o 'pid=[0-9]*' | head -1 | cut -d= -f2)
    [ -n "$P" ] && kill "$P" 2>/dev/null
    sleep 2
    ;;
  eval)
    node "$BASE/tools/cdp.mjs" Runtime.evaluate "$(python3 - "$2" <<'PY'
import json,sys
src=open(sys.argv[1]).read()
print(json.dumps({'expression':'(async()=>{'+src+'})()','awaitPromise':True,'returnByValue':True}))
PY
)"
    ;;
  shot)
    node "$BASE/tools/cdp.mjs" Page.captureScreenshot '{"format":"png"}' | python3 - "$2" <<'PY'
import base64,json,sys
d=json.load(sys.stdin); data=d.get('result',{}).get('data')
if not data: print('ERR', json.dumps(d)[:200]); raise SystemExit(1)
open(sys.argv[1],'wb').write(base64.b64decode(data)); print(sys.argv[1])
PY
    ;;
esac
