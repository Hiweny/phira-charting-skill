# rpen-bridge · 本地 Agent 桥

把 [Re:PhiEdit Next](https://github.com/kclg-YSJ/rpe-next) 的编辑能力暴露成一层**本地命令接口**，
不需要任何模型 API Key。外部 agent（命令行、脚本、你自己的 agent）通过 `window.rpenBridge` 读谱、改谱、
试听、定格截图；所有写操作走编辑器原生 `commit`，**一步撤销**，和手工编辑完全等价。

> 它替代的是「内置 AI 面板必须填 API Key」这条路径，不是替代编辑器本身。
> 内置面板那套 `chart_script` / `chart_patch` / `trajectory_generate` 的能力，
> 这里用同一台机器上的 `rpen.mjs` + 原生 `editor` 接口重做了一遍；**并且**通过 `cmd`
> 把编辑器原生的 54 条命令（曲线轨迹、文字拼合、噪域拟合、振动…）原样借来用——
> 见 [`docs/07-rpen-bridge/03-native-commands.md`](../../docs/07-rpen-bridge/03-native-commands.md)。

## 为什么是「模组 + CDP」而不是「模组 + 本地服务器」

- 编辑器页面有严格 CSP（`script-src 'self' blob:`，无 `unsafe-eval`；`connect-src` 只放行协作服务），
  模组里既不能 `eval`，也不一定能把 `ws://127.0.0.1` 连出去。
- Electron 自带 **CDP 调试端口**，这是官方保留的进程内调试通道：`Runtime.evaluate` 能直接调用页面里的
  `window.rpenBridge`，`Page.captureScreenshot` 能拿到**真实渲染结果**（不是另画的近似预览）。
- 模组负责「能力层」（语义清晰、带自检、带撤销），CDP 只负责「管道」。管道断了不影响编辑器，
  能力层也不会把编辑器搞成只能被 agent 用的东西。

## 安装

1. 编辑器里 **模组 → 导入文件**，选 `mods/rpen-bridge`（目录导入）或打包后的 `.rpenmod`。
2. 阅读弹出的风险说明 → 勾选「我理解外部模组拥有完整编辑器权限」→ 确认。
3. 在列表里启用 `本地 Agent 桥`。

启用状态会记在本机，重启后自动加载。

### 让 CDP 管道可用

编辑器默认不开调试端口。两种方式任选：

- **启动参数**：`RePhiEdit-Next.exe --remote-debugging-port=9222`
- **常开补丁**（本项目采用）：在 `resources/app/desktop/main.cjs` 顶部 `const origin = 'rpe://app';` 之后加一行

  ```js
  if (!app.commandLine.hasSwitch('remote-debugging-port')) app.commandLine.appendSwitch('remote-debugging-port', '9222');
  ```

  原文件已备份为 `desktop/main.cjs.rpen-bridge-backup`。**升级编辑器会覆盖 main.cjs，需要重新打这一行**——
  升级后跑一次 `pwsh tools/rpen_bridge/patch-upstream.ps1 -AppRoot "<...>\resources\app"` 即可。

端口只监听 `127.0.0.1`，但本机任何进程都能借此控制编辑器——不需要时删掉补丁或用启动参数按需开启。

## 用起来

```bash
node tools/rpen_bridge/rpen.mjs status            # 当前谱面状态
node tools/rpen_bridge/rpen.mjs context           # META / BPM / 线 / 选区
node tools/rpen_bridge/rpen.mjs script --file draft.mjs   # 在谱面副本上跑脚本
node tools/rpen_bridge/rpen.mjs seek '{"seconds":2}'
node tools/rpen_bridge/rpen.mjs shot frames/00.png        # 真实画面截图

# 调用编辑器原生生成器（曲线轨迹 / 文字拼合 / 噪域 / 振动 …）
node tools/rpen_bridge/rpen.mjs cmd '{}'                                  # 列全部内置命令
node tools/rpen_bridge/rpen.mjs cmd '{"name":"line_manage","args":{"action":"ensure","count":4}}'
```

操作全集见 [`docs/07-rpen-bridge/02-ops.md`](../../docs/07-rpen-bridge/02-ops.md)，
`cmd` 的用法与配方见 [`03-native-commands.md`](../../docs/07-rpen-bridge/03-native-commands.md)。

## 能力与边界

| 能做 | 不能做 |
|---|---|
| 读写谱面任意字段（JSON Pointer） | 联网、调模型、读你的密钥 |
| 调用编辑器原生 54 条命令（含全部生成器） | 拿到 Node、任意磁盘、终端 |
| 批量生成音符/事件、跑算法 | 拿到 Node、任意磁盘、终端 |
| 定位、播放、进预览、截图 | 绕过编辑器自己的校验（写坏的谱面会被自检拦下） |
| 一步撤销 / 重做 | 悄悄改你的谱面库（保存仍需 `save`） |

`script` 用 blob 模块动态 `import()` 执行（CSP 允许），**不是沙箱**——它和模组本身一样拥有整页权限。
只用来跑你自己写的、或你 review 过的代码。

## 打断

左下角有一个状态角标，显示最近一次操作，右侧「暂停」按钮会立刻拒绝后续的所有写操作。
你也可以直接在编辑器里点、拖、按 `Ctrl+Z`——桥接的每次写入都是普通的一步历史，撤销它不影响别的。

## 卸载

模组管理器里停用或删除即可；`window.rpenBridge` 随之消失。补丁按上面说明删掉那一行。
