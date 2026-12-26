# Linux / 云端无头驱动 Re:PhiEdit Next（0.14.1，实测）

Windows 上靠 `mods/rpen-bridge` 就能驱动；**Linux 版有两个上游 bug，必须打补丁**，
否则会出现"窗口开了、界面像静态页、所有按钮都没反应"的假象。

补丁脚本：`bash tools/patch-linux.sh "<resources/app 目录>"`（幂等，原文件备份 `*.rpe-linux-backup`）。

## 坑 1：所有 `.mjs` 都 404 —— 前端 JS 根本没起来

现象：窗口能开、有深色界面、按钮点了没反应；`window.rpenDesktopStorage` 存在（preload 正常），
但 `window.rpe` 之类业务全局都没有；控制台刷屏：

```
Failed to load resource: 404  rpe://app/src/i18n.mjs
Failed to load resource: 404  rpe://app/src/ui/app.mjs ...
```

原因：`desktop/main.cjs` 里 `rpe://` 协议处理用 `net.fetch(pathToFileURL(path))`，
在 Linux 这个 Electron 构建上对 `.mjs` 一律 `net::ERR_FAILED`（HTML/CSS 却能成功），
异常被 catch 成 404。前端模块树全挂 → 页面只剩 `index.html` 的静态骨架。

修法（补丁 1）：把 `net.fetch` 换成 `readFile` + 自己按扩展名给 MIME，直接 `new Response(body)`。
改完立刻正常：`window.__rpe` 有值、按钮可点、CJK 也正常显示（说明豆腐块是 JS 没跑，不是字体问题）。

## 坑 2：渲染视频卡死在系统保存框

`RenderOutputService` 的第一个参数是 `dialog.showSaveDialog`，无头环境没人点"保存"，
对话框一挂，编码永远不开始（对话框里只会停在 `Preparing scene…`）。

修法（补丁 2）：改成读环境变量 `RPE_RENDER_DIR`，`mkdir -p` 后直接返回目标路径。
渲染完成时对话框会显示 `Saved: <绝对路径>`，可以据此轮询。

## 坑 3：没有模组 API 时怎么驱动

不装模组也能拿到官方能力：在 `src/ui/app.mjs` 末尾追加

```js
globalThis.__rpe = modEditor;
globalThis.__rpeCommands = () => modEditor.agent?.commands ?? null;
```

- `__rpe`：`hasDocument / chart / session / save() / seek(sec,{pause}) / setPreview(bool,{stay}) / invalidate() / render() / commit(label,chart) / chartSeconds() / assets / images`
- `__rpeCommands()`：官方命令注册表，`registry.execute('chart_read', args, { permission: 'full' })`
  就是内置 AI 用的那 50 条命令（`editor_context`、`chart_patch`、`trajectory_generate`、`asset_write`…）。

## 启动参数（都是必需的）

```bash
RPE_RENDER_DIR=<输出目录> xvfb-run -a -s "-screen 0 1600x900x24" \
  ./RePhiEdit-Next --no-sandbox --mute-audio \
  --ignore-gpu-blocklist --enable-unsafe-swiftshader --use-gl=angle --use-angle=swiftshader
```

| 参数 | 为什么 |
| --- | --- |
| `--mute-audio` | 容器里没有 ALSA 设备，一 seek/播放就卡在 `PcmOpen` |
| `--ignore-gpu-blocklist --enable-unsafe-swiftshader` | 否则 `WebGL2 blocklisted`，渲染面板直接挂 |
| `--use-gl=angle --use-angle=swiftshader` | 无 GPU 时用软件光栅，预览与视频渲染才出画 |
| CDP 端口 | 默认 9222 常被云浏览器占用，改用 9223（`appendSwitch('remote-debugging-port','9223')`） |

## CLI：`tools/rpe.mjs`

```bash
node tools/rpe.mjs status                     # 有没有谱面、多少 notes
node tools/rpe.mjs load charts/xxx            # 用 #file-input 打开 chart.json + 音频 + 曲绘
node tools/rpe.mjs seek 66 --preview          # 定点 + 打开预览
node tools/rpe.mjs shot frames/a.png          # 整窗截图
node tools/rpe.mjs eval-file tools/foo.js     # 在页面里跑一段 async 函数体
node tools/rpe.mjs cmd '{"name":"editor_context","args":{}}'
```

## 出片流程（脚本化）

1. `node tools/rpe.mjs load <工程目录>`
2. 点顶栏 `Render`；对话框里设 `Start / end` 秒、分辨率、帧率、文件名
3. 点 `Render video`
4. 轮询对话框文本里的 `Encoding n / m frames` → 出现 `Saved: <路径>` 即完成
5. 关掉对话框，加载下一个谱面

实测 1280×720 / 60fps：14 秒片约 2 分钟渲完（软件光栅，单核 VM）。

## 顺带结论

- 编辑器**自带**的谱面载入、预览、渲染都能在无头环境跑通，不需要真机 Phira。
- 之前 Windows 上打 CDP 端口补丁的做法在 Linux 同样适用，只是端口要避开 9222。
- 这个环境里 `Local Storage` 不是模组开关的真源：桌面端开关存在原生库
  `preferences/ui-settings` 的 `rpe-next-mod-enabled-v1` 里，改 localStorage 没用。
## 云端跑通的状态（2026-12-26 晚）

- `tools/cloud/patch-linux.sh` 三个补丁全部打上后：界面正常、`__rpe` 可用、单谱加载 822 notes 正常。
- 编辑器内渲染实测：`1280×720 / 60fps`，14 秒片约 2 分钟（软件光栅，单核），输出
  `Saved: <RPE_RENDER_DIR>/<name>.mp4`，是**带判定线、音符、打击特效、combo/score 的真机级画面**。
- 一条命令的封装（在 `tools/cloud/`）：`render-one.sh <start> <end> <name>`；
  批量：`render-all-samples.sh`（遍历 `samples/*/`，40–55s 各出 15 秒片）。
- 两个坑：① 渲染面板的 `Loop` 勾选默认是开的，务必先取消，否则永远等不到 `Saved`；
  ② `tools/rpe.mjs status` 里访问 `line.notes.length` 要写成 `line.notes?.length ?? 0`，
  线上谱面有 `notes` 缺失的行。
