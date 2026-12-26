# 官方命令层直通：`cmd` 与 `asset`

编辑器内置 AI 用的不是"模拟点击"，而是一套注册在 `editor.agent.commands` 上的结构化命令。
`rpen-bridge` 的 `cmd` 这个 op **直接调用同一个注册表**，所以：

- 不需要 API Key，模型那层被绕过，命令层照常工作；
- 命令的校验、计划/审批、原生撤销、保存语义全部沿用官方实现；
- 官方新增命令，桥接不用改代码就能用（先 `cmd list` 查）。

```powershell
# 列出编辑器注册的所有命令
node tools/rpen_bridge/rpen.mjs cmd '{"list":true}'
# 调一条命令（参数按官方 schema）
node tools/rpen_bridge/rpen.mjs cmd '{"name":"editor_context","args":{}}'
```

## 素材：`asset_write`（背景/音乐绑定）

曲绘与背景在 RPE/Phira 里是**同一个槽位**（`info.yml` 的 `illustration` ↔ `META.background`），
所以"只当曲绘、不当背景"在引擎层做不到，只能靠画面构图与 `backgroundDim` 处理。
把图片写进工程并绑定，用官方命令：

```powershell
node tools/rpen_bridge/rpen.mjs asset "charts\Love-Faces-IN13\illustration.jpg" --binding background
node tools/rpen_bridge/rpen.mjs cmd '{"name":"project_save","args":{}}'
```

- 参数：`path` 包内文件名、`action=write|delete`、`base64` 或 `text`、`binding=song|background`；
- `base64` 上限约 1.5MB（base64 字符数），所以曲绘要控在 ~1.1MB 以内；音频建议直接走打包，不要灌进工程；
- 这条命令是 `dangerous` 级、**不进普通撤销**，写完必须 `project_save`。

## 关键命令速查

| 命令 | 用途 |
| --- | --- |
| `editor_context` | 当前 revision、BPM、线/层、音频、选中项 |
| `chart_read` / `chart_query` | 按 JSON Pointer / 条件查询音符与事件 |
| `chart_patch` / `chart_transform` / `chart_generate` | 原子改字段 / 批量表达式改 / 模板批量生成 |
| `chart_script` | 在 Worker 里跑 JS 改整份谱面副本（桥接的 `script` 就是它） |
| `line_manage` | 增删复制重排判定线、维护父线与引用 |
| `bpm_set` | 设置完整 BPM 列表 |
| `event_shake` | 正弦×衰减包络的抖动 |
| `trajectory_presets/generate/split` | 参数方程/极坐标轨迹，可保留整体轨迹或拆成普通事件 |
| `curve_notes` | 按横线分格填充曲线 Tap/Drag/Flick |
| `text_fit` / `noise_fit` / `noise_track` / `note_track` | 文字拼合、噪域图案、追踪 |
| `audio_analyze` / `audio_taps` | 本机 PCM 起音与 BPM 候选，可直接量化成 Tap |
| `assets_list` / `asset_write` | 素材查询、写入、绑定音乐/曲绘 |
| `ui_inspect` / `ui_action` | 可见控件句柄、点击、设值、画布点击 |
| `preview_capture` / `editor_capture` | 只截预览画布 / 截编辑器各区域（需模型支持图像） |
| `diagnose` | 真实谱面检查（判定位置、间接素材依赖等） |
| `project_save` | 保存谱面与素材 |
| `version_control` | 版本库状态、提交、分支 |

## 实测踩过的坑

- `chart_script` 的 `api.event(start, end, startBeat, endBeat, easing)` 第 3/4 参数是**绝对拍**，不是时长；
  写反了 `endBeat < startBeat` 会被静默丢弃，`script` 仍返回 `ok:true`。
- 拍号必须是 `[整拍, 分子, 分母]` 三元组；`1.5` 这类小数要自己换算，例如 `[1, 1, 2]`。
- `setfile` 灌文件走的是导入对话框，多文件时还会弹"切换谱面？"，选取消就什么都没进工程；
  **素材绑定一律用 `asset` 子命令**。
- `META.background` / `META.song` 的**显式空值表示"未绑定"**，清空后预览会回落到曲绘。
- `eval` 经 CLI 恒返回 `(undefined)`，不要用 `eval` 判断页面状态，改用 `status` / `context`。