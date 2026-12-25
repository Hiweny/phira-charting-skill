# 覆盖对照：本地桥 vs 编辑器内置 AI

> 回答两个问题：**模组这套到底覆盖了内置能力的多少？还差什么？**
> 结论先说：**不是"重写覆盖"，是"两层覆盖"** —— 桥接自己的 op 负责结构化改动与视口/截图，
> `cmd` 负责把内置的 54 条命令原样借来用。加起来实质全覆盖，真正缺的只有三类"模型侧"的东西。

版本基准：Re:PhiEdit Next 0.14.1 · 模组 `rpen-bridge` v0.2.0（2026-12）。

---

## 一、一句话架构

```
内置 AI 面板：  模型 ──(API Key)──> 编辑器命令注册表（54 条） ──> 谱面
本地桥接：      本地 agent ──(CDP/CLI)──> 桥接 op（18 个） ──┬─> 谱面（patch/script）
                                              └─> cmd ──> 同一套命令注册表（54 条）
```

关键在于右边那半截是**同一个注册表**。所以"能力"不是被复制，是被**多接了一个入口**。

---

## 二、桥接自有 op ↔ 内置命令

| 桥接 op | 内置对等 | 差异 |
|---|---|---|
| `status` | `editor_context` | 精简版状态 + 桥接自己的 `revision`（整数、判"我的改动生效了吗"更方便） |
| `context` | `editor_context` | 多给了每条线的分组/父线/事件计数汇总 |
| `get` | `chart_read` | 简化（`fields` 投影，无分页） |
| `query` | `chart_query` | 简化：条件/排序/投影/分页都有，**没有时间范围与 `startField/endField`** |
| `patch` | `chart_patch` | 等价；额外先过桥接自己的结构自检，纯 `dryRun` 可只回报计划 |
| `script` | `chart_script` | 等价（Blob 模块 + `export default`），额外给了一套 `bt/note/event` 小工具 |
| `stats` | 无 | **新增**：音符/事件/时长/峰值 NPS 一口算 |
| `validate` | `diagnose`（部分） | **新增**轻量结构自检：beat 三元组整数、note 类型、数值有限性、事件层五件套 |
| `travel` | `history` | 等价（undo/redo） |
| `seek` | `editor_navigate` | 简化（秒或拍，二选一） |
| `play` / `pause` | `editor_view` | 等价 |
| `preview` / `line` / `notify` | `editor_view` / UI | 等价 |
| `save` | `project_save` | 等价 |
| `shot` | `preview_capture` / `editor_capture` | **更强**：走 CDP `Page.captureScreenshot`，整窗/任意裁切、直接落盘成 png，给的是真实渲染像素而不是"给模型看的图" |
| `setfile` | `workspace_import_asset` | 另一个路子：`DOM.setFileInputFiles` 直接往文件选择器灌文件（打开现成 `chart.json` 用这个） |
| `eval` | `editor_api`（部分） | 逃生口：任意页面表达式。别拿它绕结构自检 |
| `pauseBridge` | 无 | **新增**：人从角标一键掐断，agent 的下一条写命令直接报错 |
| `cmd` | 全部 54 条 | **新增**：原样转发，`revision` 自动补（见 [`03-native-commands.md`](03-native-commands.md)） |

---

## 三、内置 54 条：现在都够得着

| 分类 | 命令 | 状态 |
|---|---|---|
| 读 / 定位（13） | `editor_context` `chart_read` `chart_query` `editor_source` `editor_entities` `editor_navigate` `chart_tools` `agent_tools` `diagnose` `history` `editor_view` `multi_line` `audio_view` | ✅ 桥接 op 覆盖常用几条，其余走 `cmd` |
| 写（8） | `chart_patch` `chart_transform` `chart_generate` `chart_script` `bpm_set` `line_manage` `global_events` `note_track` | ✅ 前四条有对等 op，后四条走 `cmd`（已实测 `bpm_set`） |
| 生成器（10） | `trajectory_presets` `trajectory_generate` `trajectory_split` `curve_notes` `text_fit` `noise_fit` `noise_track` `noise_circle` `event_shake` | ✅ 全部走 `cmd`（已实测 `event_shake`、`trajectory_generate`） |
| 音频（7） | `audio_sources` `audio_source` `audio_separate` `audio_detector` `audio_analyze` `audio_taps` `audio_prepend_silence` | ⚠️ 走 `cmd` 可达，但**依赖本机模型**（Demucs / Mapperatorinator / DDC），没配就报环境错 |
| 素材与文件（8） | `assets_list` `asset_read` `asset_write` `workspace_files` `workspace_download` `workspace_import_asset` `project_save` `version_control` | ✅ 走 `cmd`；文件读写其实直接用本机文件系统更快，只有"素材入谱面"必须借它 |
| UI 与截图（4） | `ui_inspect` `ui_action` `preview_capture` `editor_capture` | ✅ 走 `cmd`；截图另有 `shot` 更稳 |
| 模型侧（3） | `web_search` `web_fetch` `ask_user` | ❌ 见 §四 |
| 兜底（1） | `editor_api` | ✅ 走 `cmd`（语义等同 `eval`，危险） |

---

## 四、真正的缺口（三类，都不是能力问题）

1. **联网搜索 / 读网页**（`web_search` `web_fetch`）：那是**模型服务**的联网工具，靠 API Key 走。
   本地 agent 有自己的搜索与网页读取，没必要也不应该借它。
2. **面板内提问**（`ask_user`）：内置面板需要，是因为模型在面板里看不见人。
   本地 agent 本来就在和主人对话，直接问就行（"②对稿"那一步照常做）。
3. **人工审批 UI**：`cmd` 用 `permission:'full'` **跳过了审批弹窗**。
   保障换成：每次写入一条历史（一步撤销）+ 角标随时暂停 + 动手前先读。

> 除此之外**没有能力缺口**。反过来说，桥接多了几样内置面板没有的：
> 整窗截图落盘、可被任意语言/脚本调用（`node tools/rpen_bridge/rpen.mjs`）、
> 可离线批量跑（`script` 循环）、人可随时掐断（角标）、改动可 `diff`（都是 JSON）。

---

## 五、下一步该补什么（按性价比排序）

| 优先级 | 事项 | 理由 |
|---|---|---|
| 高 | 把 `cmd` 的常用配方固化成 CLI 子命令（`shake` / `traj` / `curve` / `text`） | 少写 JSON，少踩 schema 的坑 |
| 高 | 多时间点批量截图（`shots --beats 8,12,16`） | 曲线轨迹单帧看不出弧度，这是当前自检的短板 |
| 中 | 音频链路对接（`audio_analyze` 的候选时间 → 自动生成草稿音符） | 打通"听歌 → 铺草稿"这一环 |
| 中 | 素材一键导入（本机文件 → `asset_write`） | 现在还得手动走编辑器对话框 |
| 低 | `ui_action` 封装（把几个没有命令的原生面板功能点出来） | 脆弱，能用 `cmd` 就别点 UI |

---

## 六、一句话给主人

**不用填 API Key，也能用编辑器的全部真本事**——因为你已经有的那套命令，我只是又接了一个入口给它，
外加一双"能自己看画面"的眼睛（`shot`）和一只"随时能按住"的手（角标暂停）。
