# 原生命令转发（`cmd`）——不重写也全覆盖

> 一句话：编辑器里已经有一整套成熟的**命令注册表**（原项目 AI 面板用的就是它，54 条）。
> 我们把这条注册表直接接到本地 agent 手上，而不是在模组里重写一遍曲线拟合、文字拼合、噪域追踪。

版本基准：Re:PhiEdit Next **0.14.1**，`editor.agent.commands`（`src/core/agent-commands.mjs`）。
实测 **54 条**（会随版本和你装的其它模组变化）——升级后用 `cmd` 拉一次实时清单为准（见 §2）。

---

## 1. 为什么走转发

| | 自己重写 | 转发原生命令 |
|---|---|---|
| 曲线轨迹 / 文字拼合 / 噪域拟合 | 每样几百行算法，还很难抄准 | 一行调用 |
| 与编辑器的一致性 | 天天漂移 | 天然一致 |
| 出问题定位 | 两边都要查 | 只查编辑器 |
| 代价 | 无 | 放开了原生的人工审批（见 §6） |

所以分工是：**结构化的小改动走桥接自己的 `patch` / `script`（语义干净、可批量）；需要"原生手感"的走 `cmd`。**

---

## 2. 怎么用

```bash
# 列出全部内置命令（名称 + 说明）
node tools/rpen_bridge/rpen.mjs cmd '{}'

# 查某条命令的权威参数结构（不要猜字段名）
node tools/rpen_bridge/rpen.mjs cmd '{"name":"chart_templates","args":{"command":"trajectory_generate"}}'

# 执行
node tools/rpen_bridge/rpen.mjs cmd '{"name":"event_shake","args":{"line":0,"track":"moveXEvents","start":0,"duration":4,"amplitude":20,"cycles":2,"decayEasing":1}}'
```

页面里等价写法（`eval` 或自己的脚本）：

```js
await window.rpenBridge.cmd({ name: 'curve_notes', args: { line: 0, start: 0, end: 8, startX: -300, endX: 300 } });
```

**`revision` 不用自己填**：需要它的命令，桥接会先用 `editor_context` 现取当前修订号再补上
（形如 `chart_12`，编辑器没暴露 getter，只能这么取）。你显式传了就以你的为准。

返回形如：

```json
{ "command": "event_shake", "ok": true,
  "result": { "revision": "chart_5", "events": 32, "undoable": true, ... },
  "nativeRevision": "chart_4", "revisionBefore": 3, "revision": 4, "stats": {...} }
```

> 注意两个 revision 不是一回事：`nativeRevision` 是编辑器的（字符串），`revision` 是桥接自己的
> （谱面对象身份，整数）。判断"我这次改动生效了吗"看桥接的 `revision` 有没有变。

---

## 3. 命令清单（按用途分组，★ = 制谱最常用）

### 3.1 读与定位
| 命令 | 用途 |
|---|---|
| ★ `editor_context` | 当前修订号、元信息、BPM、线/层/拍数、音频、选择、已注册全局事件。**每项任务先调** |
| ★ `chart_read` | 按 JSON Pointer 读任意字段，数组分页，`fields` 投影 |
| ★ `chart_query` | 任意集合的条件/时间范围/排序/投影查询，返回原始下标 |
| `editor_source` | 只读浏览编辑器源码（搜索/带行号读取）。**不确定语义时先查证** |
| `editor_entities` | 检索命名实体：时间标记、判定线、分组、噪域、层、素材 |
| `editor_navigate` | 只移动播放头/工作区定位（谱面秒、音乐秒、全局拍、线局部拍），不改物件 |
| `chart_tools` | 谱面工具 ↔ 命令映射（"曲线轨迹/文字拼合该调谁"） |
| `agent_tools` | 全部工具的可搜索索引 |
| `diagnose` | 编辑器自己的真实检查（错误 + 重叠/超界警告），可分页 |
| `history` | 看历史 / undo / redo |
| `editor_view` | 切判定线、事件层、面板、预览、选中；**不接受时间** |
| `multi_line` | 多线编辑工作区设置（不改谱面） |
| `audio_view` | 波形/频谱视图显示设置 |

### 3.2 写（结构化）
| 命令 | 用途 |
|---|---|
| ★ `chart_patch` | 原子 JSON Pointer 编辑，`set/remove/insert/append`，带 revision 校验 |
| ★ `chart_transform` | 安全表达式批量变换（时间偏移、镜像、按条件改值） |
| ★ `chart_generate` | 模板 + 表达式批量生成任意物件（不限于内置示例） |
| ★ `chart_script` | Worker 里跑 JS，任意算法改整份谱面（相当于桥接的 `script`，但走原生审批/校验） |
| `bpm_set` | 应用完整 BPM 列表（起始拍可用 `3:1/2` 或 `[3,1,2]`），可附真实来源 |
| ★ `line_manage` | `ensure/duplicate/delete/reorder/parent`，自动维护引用重映射 |
| `global_events` | 全局事件列的读取/替换（含模组来源的列） |
| `note_track` | 音符追踪（把一条线上的音符轨迹复制到另一条，考虑父线与叠层） |

### 3.3 生成器（"艺术感"就在这几个里）
| 命令 | 用途 |
|---|---|
| ★ `trajectory_presets` | 列全部内置/自定义轨迹预设与表达式 |
| ★ `trajectory_generate` | 预设 / 参数方程 / 极坐标轨迹；`output=trajectory` 保留整体曲线，`events` 直接拆成 XY 移动 |
| `trajectory_split` | 把整体曲线轨迹拆成普通事件（段数/简化/容忍度） |
| ★ `curve_notes` | 曲线填充音符：首尾拍 + 首尾 X + 横线分格 × 密度 + 缓动 → Tap/Drag/Flick |
| ★ `text_fit` | 文字拼合：字体骨架 + 现有判定线 + 零速音符拼字 |
| ★ `noise_fit` | 噪域图案：文字或素材图二值化拟合（浮现顺序、出现缓动、激活） |
| `noise_track` | 噪域追踪：让噪域跟着判定线/音符走（考虑父线、倍率、下落、跳变） |
| `noise_circle` | 圆周运动噪域（只生成 XY 移动） |
| ★ `event_shake` | 正弦 × 衰减包络的振动，**末端精确回到 baseline** |

### 3.4 音频
`audio_sources`（音源列表/选择）· `audio_source`（切换播放与分析音源）· `audio_separate`（本机 Demucs 分离）·
`audio_detector`（采音方式/模型/难度/种子/门限）· `audio_analyze`（本机分析拍数区间给候选音符时间）·
`audio_taps`（由节奏草稿或起音候选生成 Tap）· `audio_prepend_silence`（开头补 4 拍静音，换成 WAV）

### 3.5 素材、文件、存档
`assets_list` · `asset_read`（文本/图片/信息）· `asset_write`（写入/替换/删除，`binding=song/background`）·
`workspace_files`（谱面独立工作区读写）· `workspace_download`（公开 HTTP 下载到工作区，≤128MiB）·
`workspace_import_asset`（工作区文件 → 谱面素材）· `project_save` · `version_control`（原生谱面版本库：提交/分支/差异）

### 3.6 UI 与截图
`ui_inspect`（可见控件 + 临时句柄）· `ui_action`（点控件/取值/点画布/发快捷键）·
`preview_capture`（预览截图，不含面板）· `editor_capture`（整窗 / 编辑区 / 右侧面板 / 弹窗）

### 3.7 模型侧（桥接用不上，别调）
`web_search` · `web_fetch` —— 走的是**模型服务**的联网工具，要 API Key。
本地 agent 自己就有搜索/读取能力，直接用那个，效果更好。
`ask_user` —— 内置面板的提问通道；本地场景直接对话问人即可。

### 3.8 兜底
`editor_api` —— `describe/get/call/set` 通用底层入口，专用命令没覆盖的组件能力从这里进。
调用即视为危险操作，不承诺事务回滚。

---

## 4. 五个配方（都实测过）

### 4.1 让判定线抖一下（振动）
```json
{"name":"event_shake","args":{
  "line":0,"track":"moveXEvents","layer":0,
  "start":0,"duration":4,"amplitude":20,"cycles":2,"decayEasing":1
}}
```
→ `{"events":32,"undoable":true}`：4 拍内 2 个周期、32 段、末端回 0。
`track` 只能是 `moveXEvents` / `moveYEvents` / `rotateEvents`（不是 `moveX`）。
**目标区间已有事件时会被拒绝**（见 §5），确认要覆盖再加 `"replace": true`。

### 4.2 椭圆轨迹（参数方程）
```json
{"name":"trajectory_generate","args":{
  "line":0,"layer":0,"start":0,"end":4,
  "options":{"xExpression":"200*cos(2*pi*t)","yExpression":"80*sin(2*pi*t)"},
  "output":"events","replace":true
}}
```
`t` 在 `start..end` 之间归一到 0..1；`output:"trajectory"` 则保留为一条整体曲线（可在编辑器里继续手调），
`trajectory_split` 再拆。`options` 里还有 `trimStart/trimEnd`（截取）、`rotation/scaleX/scaleY`（变换）、
`alignStart`（起点对齐）、`tangentRotation`（沿切线转）、`easingX/easingY`（分轴缓动）。

> 截图提醒：曲线轨迹在**单个冻结帧上不一定看得出弧度**（只看得到位移）。要验证就在 2–3 个时间点各截一张，
> 对比线心的 X/Y 是否按预期变化；或者 `get` 出事件数组点数。

### 4.3 曲线音符
```json
{"name":"curve_notes","args":{
  "line":0,"start":0,"end":8,"startX":-300,"endX":300,
  "type":1,"division":4,"density":2,"easingType":1
}}
```
必填：`revision`(自动)、`line`、`start`、`end`、`startX`、`endX`。
`type` 1 Tap / 3 Flick / 4 Drag；`division` = 横线分格，`density` = 每格几个。

### 4.4 加线 / 设父线
```json
{"name":"line_manage","args":{"action":"ensure","count":4}}
{"name":"line_manage","args":{"action":"parent","line":3,"parent":0}}
```
`action` ∈ `ensure/duplicate/delete/reorder/parent`。删整条线是危险操作。

### 4.5 BPM
```json
{"name":"bpm_set","args":{"entries":[{"beat":0,"bpm":120},{"beat":[32,0,1],"bpm":174}],"source":"曲目说明页"}}
```
`beat` 接受十进制数字、`"3:1/2"`、`[3,1,2]` 三种写法。`source` 会进审批记录，**别把猜测写成来源**。

---

## 5. 冲突与拒绝（实测报错原文）

```
× Error: 目标区间已有事件；先读取现有事件，确认后使用 replace=true
```

原生生成器默认**不覆盖**已有事件。正确顺序：

1. `chart_query` 查目标区间现有事件，看清是什么；
2. 确认要替换 → 传 `replace: true`；
3. 生成后 `shot` 看一眼，不对就 `travel undo` 一步回退。

同样的"已有冲突默认拒绝"也适用于 `trajectory_generate`。

---

## 6. 风险与纪律

- `cmd` 用 `permission: 'full'` 执行，**跳过了原项目的审批弹窗**。这是为了能自动跑通改—看—改循环付出的代价。
- 靠三件事兜底：**每次写入一条历史**（`travel undo` 一次回退）、**左下角角标随时暂停**、
  **动手前先 `get`/`chart_read` 看清目标**。
- 标 `dangerous` 的操作（删整条线、大范围 replace、改音频/背景引用）先跟人确认，再执行。
- 素材变更（`asset_write`）**不能靠普通撤销回退**，也不进普通历史——改之前先 `assets_list` 记下现状。
