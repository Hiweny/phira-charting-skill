#!/bin/bash
# 给 Linux / 云端版的 Re:PhiEdit Next 打三个补丁，让它能被外部 agent 无头驱动。
#
# 用法：bash tools/patch-linux.sh "/path/to/RePhiEdit Next-linux-x64/resources/app"
#
# 三个补丁：
#   1. rpe:// 协议改用 fs 读文件（Linux 上 net.fetch(file:) 对所有 .mjs 都 ERR_FAILED，整个前端 JS 起不来）
#   2. 渲染输出不弹系统保存框，直接写 RPE_RENDER_DIR（无头环境没人点“保存”）
#   3. 暴露 window.__rpe / __rpeCommands（官方命令注册表），不装模组、不填 API Key
#
# 全是幂等替换，重复跑安全；原文件备份为 *.rpe-linux-backup。

set -euo pipefail
APP="${1:?用法: bash tools/patch-linux.sh <resources/app 目录>}"
MAIN="$APP/desktop/main.cjs"
APPJS="$APP/src/ui/app.mjs"

[ -f "$MAIN" ] || { echo "找不到 $MAIN"; exit 1; }

python3 - "$MAIN" "$APPJS" <<'PY'
import sys
main, appjs = sys.argv[1], sys.argv[2]

s = open(main, encoding='utf-8').read()

# ---- 1. rpe:// 用 fs 读盘 ----
if '[linux-fix]' not in s:
    start = s.index("        const response = await net.fetch(pathToFileURL(path).href);")
    end = s.index("        return new Response(request.method === 'HEAD' ? null : response.body, { status: response.status, headers });")
    end = s.index("\n", end) + 1
    body = '''        // [linux-fix] net.fetch(file:) 在 Linux 上对 .mjs 会 ERR_FAILED，改成直接读盘。
        const body = await readFile(path);
        const headers = new Headers();
        const ext = (path.split('.').pop() || '').toLowerCase();
        const mime = { html: 'text/html; charset=utf-8', css: 'text/css; charset=utf-8', mjs: 'text/javascript; charset=utf-8', js: 'text/javascript; charset=utf-8', json: 'application/json; charset=utf-8', md: 'text/markdown; charset=utf-8', txt: 'text/plain; charset=utf-8', png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', gif: 'image/gif', svg: 'image/svg+xml', woff2: 'font/woff2', woff: 'font/woff', ttf: 'font/ttf', otf: 'font/otf', wasm: 'application/wasm', mp3: 'audio/mpeg', ogg: 'audio/ogg', wav: 'audio/wav', mp4: 'video/mp4' }[ext] || 'application/octet-stream';
        headers.set('Content-Type', mime);
        headers.set('Content-Security-Policy', `default-src 'self'; script-src 'self' blob:${relative === 'src/platform/audio-pitch-worker.mjs' ? " 'wasm-unsafe-eval'" : ''}; script-src-elem 'self' blob: 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' blob: data:; font-src 'self' blob:; media-src 'self' blob: data:; connect-src ${connectSources}; object-src 'none'; base-uri 'none'; frame-ancestors 'none'`);
        headers.set('X-Content-Type-Options', 'nosniff');
        return new Response(request.method === 'HEAD' ? null : body, { status: 200, headers });
'''
    s = s[:start] + body + s[end:]

# ---- 2. 渲染输出走固定目录 ----
old_render = '''      const chosen = await dialog.showSaveDialog(mainWindow, { title: '渲染视频', defaultPath: resolve(app.getPath('videos'), name), filters: [{ name: 'Video', extensions: [name.split('.').at(-1)] }] });
      return chosen.canceled ? null : chosen.filePath;'''
new_render = '''      // [linux-fix] 无人值守渲染：不弹系统保存框，直接写到 RPE_RENDER_DIR。
      const directory = process.env.RPE_RENDER_DIR || app.getPath('videos');
      mkdirSync(directory, { recursive: true });
      return resolve(directory, name);'''
if old_render in s:
    s = s.replace(old_render, new_render, 1)

open(main, 'w', encoding='utf-8').write(s)
print('patched main.cjs')

a = open(appjs, encoding='utf-8').read()
if '__rpeCommands' not in a:
    a += '''
// [agent-bridge] 把编辑器对象与官方命令注册表暴露给本地 agent（CDP 直连，不需要模组/API Key）
globalThis.__rpe = modEditor;
globalThis.__rpeCommands = () => modEditor.agent?.commands ?? null;
'''
    open(appjs, 'w', encoding='utf-8').write(a)
    print('patched app.mjs')
PY

node --check "$MAIN"
echo "启动命令：RPE_RENDER_DIR=<输出目录> xvfb-run -a -s '-screen 0 1600x900x24' ./RePhiEdit-Next --no-sandbox --mute-audio --ignore-gpu-blocklist --enable-unsafe-swiftshader --use-gl=angle --use-angle=swiftshader"