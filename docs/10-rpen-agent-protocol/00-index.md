# 编辑器内置 Agent 协议（官方手册摘要）

原文：`RePhiEdit Next-win32-x64/resources/app/protocols/AI-AGENT-PROTOCOL.zh-CN.md`（约 5 万字符）。
这份摘要只保留"外部 agent 接管时真正会用到的部分"，细节以原文为准。

## 一、它是什么

谱面工具 → **AI 辅助**。填 API Key 后，模型不是"聊天窗口"，而是一个完整的 agent 运行时：

- `src/application/agent.mjs`：模型/工具循环、消息、轮次、停止与失败恢复；
- `src/core/agent-commands.mjs`：命令注册、JSON 参数校验、计划、审批、执行；
- `src/application/agent-chart-tools.mjs` / `agent-workspace-tools.mjs` / `agent-scripting-tools.mjs`：谱面、多媒体、脚本命令；
- `src/application/agent-editor.mjs`：把编辑器能力包成命令（不把编辑器实例交给模型）；
- `src/core/agent-source.mjs`：当前构建源码的只读检索；
- `src/platform/agent-provider.mjs`：DeepSeek / OpenAI / OpenRouter / SiliconFlow / 百炼 / Kimi / 自定义兼容接口。

每轮：模型选命令 → 生成计划 → 按权限审批 → 一次性提交（进原生撤销栈）→ 读结果继续，直到完成或到轮数上限。

## 二、权限三档

| 模式 | 只读 | 普通编辑 | 关键操作 |
| --- | --- | --- | --- |
| 请求批准（默认） | 自动 | 每次批准 | 每次批准 |
| 危险操作批准 | 自动 | 自动 | 每次批准 |
| 完全访问 | 自动 | 自动 | 自动 |

关键操作：删整条线、替换整张谱面/整条线、批量删除大量物件、覆盖生成区间旧事件、素材写入/替换/删除、保存。
`prepare` 只读生成计划，`apply` 才执行；`revision` 是谱面修订标识，审批期间谱面变了计划即失效。

## 三、命令清单（按用途）

- **上下文**：`editor_context`、`editor_entities`、`editor_navigate`、`editor_view`、`history`、`diagnose`
- **读写**：`chart_read`、`chart_query`、`chart_patch`、`chart_transform`、`chart_generate`、`chart_templates`、`line_manage`、`bpm_set`
- **演出生成**：`event_shake`、`noise_circle`、`trajectory_presets/generate/split`、`curve_notes`、`text_fit`、`noise_fit`、`noise_track`、`note_track`、`multi_line`、`global_events`
- **音频**：`audio_sources`、`audio_separate`（本机 Demucs 四/六声部）、`audio_source`、`audio_detector`、`audio_analyze`、`audio_taps`、`audio_view`、`audio_prepend_silence`
- **素材**：`assets_list`、`asset_read`、`asset_write`（`binding=song|background`）
- **界面**：`ui_inspect`、`ui_action`、`charts_tools`（面板命令映射）
- **截图**：`preview_capture`（只截预览/着色器画布）、`editor_capture`（整窗/时间轴/侧栏/弹窗/单控件，自动遮盖 AI 区与凭据）
- **脚本**：`chart_script`（Worker 内跑 JS 改整份谱面副本）、`editor_api`（`describe/get/call/set` 的组件后备入口）
- **文件与网络**：`workspace_files`、`workspace_download`、`workspace_import_asset`、`web_search`、`web_fetch`
- **项目**：`project_save`、`version_control`、`ask_user`

## 四、几处容易踩的语义

1. **时间基准**有三种：谱面秒 `chartSeconds`、音乐秒 `musicSeconds = chartSeconds + offset/1000`、全局拍 / 线局部拍。
   轨迹与曲线音符用**目标线局部拍**；噪域图案与追踪用**全局拍**。
2. **事件是绝对拍区间**，`startBeat/endBeat` 不是时长；拍号写成 `[整拍, 分子, 分母]`。
3. **`META.song` / `META.background` 显式空值 = 未绑定**；`META.background` 同时就是 `info.yml` 的 `illustration`。
4. **生成命令不伪装点击**：`curve_notes` / `text_fit` / `noise_fit` 复用原生光栅化与拟合 Worker；
   `generated:false` 就是不达标，不能报"已生成"。
5. **depth 检查**要用户手动点"手动深度检查"，`diagnose` 不会自己跑耗时检查。
6. **上下文压缩**默认按模型长度 65%，单任务默认上限 128 轮模型请求。

## 五、和 rpen-bridge 的关系

同一套命令层，两种驱动方式：

```
内置 agent：模型 ──► editor.agent.commands ──► 编辑器
外部 agent：本机 CLI ──► 模组 window.rpenBridge.call('cmd') ──► 同一注册表
```

所以桥接的 `cmd` 能跑官方任何命令；`asset`、`preview_capture`、`event_shake` 这些"官方有、桥接没包"的能力，
**先用 `cmd` 直通，不要在模组里重复实现**。反过来，模组只补官方没有的东西：CDP 端口、看板/闪框反馈、`shots` 批量截图、`dump` 落盘。

## 六、接手时要读的东西

1. 本文与原文协议；
2. `protocols/MOD-PROTOCOL.zh-CN.md`（模组 API：`api.editor` 的 `addAsset/save/commit`、`Preview.drawBackground` 补丁点）；
3. `protocols/VIDEO-RENDER.zh-CN.md`（顶栏"渲染"出 MP4）；
4. `GUIDE.zh-CN.md`（安装、桌面端、协作、许可）。

注意：`GUIDE.zh-CN.md` 是**使用/开发说明**，不是制谱教程；制谱技巧看 `docs/08-editor-authoring/`。