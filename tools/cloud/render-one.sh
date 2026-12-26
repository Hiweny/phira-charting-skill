#!/bin/bash
cd /home/user/Doubao/chats/38461887088337154
start=$1; end=$2; name=$3
target="exports/editor/$name.mp4"
rm -f "$target"
sed -e "s/__START__/$start/" -e "s/__END__/$end/" -e "s/__NAME__/$name/" tools/render-range.js > tools/.render-tmp.js
node tools/rpe.mjs eval-file tools/.render-tmp.js >/dev/null 2>&1
last=0
for i in $(seq 1 40); do
  sleep 8
  if [ -f "$target" ]; then
    size=$(stat -c%s "$target")
    if [ "$size" -gt 0 ] && [ "$size" -eq "$last" ]; then echo "done $name $size"; exit 0; fi
    last=$size
  fi
done
echo "timeout $name"; exit 1
