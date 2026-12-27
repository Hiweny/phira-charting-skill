#!/bin/bash
# 等编辑器自己把隐藏 .part 提交成 MP4；大谱在软件光栅下可能超过 5 分钟。
ROOT="${PROJECT_ROOT:-/home/user/Doubao/chats/38461887088337154}"
cd "$ROOT" || exit 1
start=$1; end=$2; name=$3
target="exports/editor/$name.mp4"
rm -f "$target"
sed -e "s/__START__/$start/" -e "s/__END__/$end/" -e "s/__NAME__/$name/" \
  phira-charting-skill/tools/cloud/render-range.js > "tools/.render-tmp-$name.js"
node tools/rpe.mjs eval-file "tools/.render-tmp-$name.js" || exit 1
last=0
stable=0
for i in $(seq 1 180); do
  sleep 8
  part=""
  for candidate in "exports/editor/.$name.mp4."*.part; do
    if [ -f "$candidate" ]; then part=$candidate; break; fi
  done
  if [ -n "$part" ]; then
    size=$(stat -c%s "$part")
    if [ $((i % 6)) -eq 0 ]; then echo "rendering $name part=$size"; fi
    stable=0
    last=$size
    continue
  fi
  if [ -f "$target" ]; then
    size=$(stat -c%s "$target")
    if [ "$size" -gt 0 ] && [ "$size" -eq "$last" ]; then stable=$((stable+1)); else stable=0; fi
    last=$size
    if [ "$stable" -ge 2 ]; then
      duration=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "$target") || exit 1
      python3 - "$duration" "$start" "$end" <<'PY' || exit 1
import sys
actual, start, end = map(float, sys.argv[1:])
if start == 0 and end == 0:
    raise SystemExit(0)
expected = end - start
if abs(actual - expected) > .5:
    raise SystemExit(f'渲染时长不符: {actual:.3f}s != {expected:.3f}s')
PY
      echo "done $name $size duration=$duration"
      exit 0
    fi
  fi
done
echo "timeout $name"
exit 1
