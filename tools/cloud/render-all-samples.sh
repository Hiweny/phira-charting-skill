#!/bin/bash
cd /home/user/Doubao/chats/38461887088337154
for dir in samples/*/; do
  id=$(basename "$dir")
  [ -f "exports/editor/sample-$id.mp4" ] && { echo "skip $id"; continue; }
  node tools/rpe.mjs load "$dir" >/dev/null 2>&1
  sleep 4
  node tools/rpe.mjs status >/dev/null 2>&1 || { echo "loadfail $id"; continue; }
  node tools/rpe.mjs eval-file tools/openrender.js >/dev/null 2>&1
  sleep 2
  bash tools/render-one.sh 40 55 "sample-$id"
  node tools/rpe.mjs eval-file tools/close.js >/dev/null 2>&1
  sleep 2
done
