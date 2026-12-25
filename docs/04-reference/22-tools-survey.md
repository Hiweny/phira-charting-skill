# 22 · 工具调研：Re:PhiEdit Next 与 phira-chart-ai

> 2026-12-25 调研。两个项目的定位不同：一个是**给人（和它的内置 AI）用的图形化编辑器**，
> 一个是**给 AI agent 用的写谱工具链**。它们都值得看，但只有一部分该搬进我们的 skill。

---

## 一、Re:PhiEdit Next

| 项 | 值 |
|---|---|
| 在线使用 | https://kclg-ysj.github.io/rpe-next/ |
| 仓库 | https://github.com/kclg-YSJ/rpe-next |
| 桌面下载 | https://github.com/kclg-YSJ/rpe-next/releases |
| 作者 | **cmdysj**（原 Re:PhiEdit 作者；用 AI(GPT) 重构；仓库挂在 kclg-YSJ 账号） |
| 版本 / 活力 | 0.14.1；2026-10 创建；111★ / 21 fork；2026-12-22 仍在 push |
| 许可 | PolyForm Noncommercial 1.0.0（**非商业**，再分发保留声明） |
| 形态 | **网页版 + 桌面版（Win/macOS/Linux）共用界面** |

### 它解决什么

- **网页版不需要本机装任何东西**：纯静态站点（GitHub Pages），
  Canvas + Web Audio + WebGL + IndexedDB，谱面存在浏览器本地。
- 功能：音符/事件编辑、引导线与轨迹、自定义动画曲线、实时预览、视频渲染、
  音频分析（声部分离 / 显著音高 / 起音检测 / 节奏草稿）、
  JSON/PEC/PEZ 导入导出、谱面库与版本控制、编辑器皮肤、模组、**联机协作**。
- **AI 辅助**：内置 Agent 页签，可接 DeepSeek / OpenAI / OpenRouter / SiliconFlow /
  百炼 / Moonshot / 自定义 OpenAI 兼容接口；自然语言改谱、生成物件、分析音频；
  **默认逐次批准编辑**、改动进原生撤销栈、可查看完整请求/返回。
- **AI Agent 协议**（`protocols/AI-AGENT-PROTOCOL.zh-CN.md`，50KB）：
  把编辑器能力拆成工具（view / diagnose / project_save / preview_capture /
  editor_capture / web_search / ask_user …），带权限分级与诊断分层——**这是"人机协作"
  的工程范式**，值得以后我们做交互编辑器时抄思路。

### 网页 vs 桌面（哪些必须桌面）

| 只在桌面 | 说明 |
|---|---|
| Demucs 声部分离 | 网页可导入外部已分离的声部 |
| 本地语音输入 | 网页保留入口未实现 |
| 超大谱查看/编辑 | 流式 PEC |
| Mapperatorinator 节奏草稿 | 预训练模型 |
| 手机局域网试玩 | 桌面开房间 → 手机扫码收片段 |

> 网页与桌面谱面库独立，用 PEZ 转移。

### 和我们的关系

- 这是**前端**：用户手机浏览器能打开、能放音符、能看预览。
- 我们不该重造编辑器，而是做它的**后端接力**：
  用户在 Re:PhiEdit Next 排骨架 → 导出 PEZ/JSON → 我们跑
  `validate_chart.py` / `sync_check.py` / `playability_check.py` /
  `difficulty_predict.py` → 返回补全后的谱面。

---

## 二、phira-chart-ai（DSH 插件）

| 项 | 值 |
|---|---|
| 仓库 | https://github.com/dh-114/phira-chart-ai |
| 安装 | `dsh plugin install github:dh-114/phira-chart-ai` 或 `npx -y @deepseek-ai/dsh plugin --profile web add github:dh-114/phira-chart-ai` |
| 许可 | GPL-3.0 |
| 形态 | **DeepSeek Harness（DSH）插件**：27 个 Host 工具 + Client 侧 Web 面板 |
| 文档 | `docs/engine.md`（引擎语义）、`docs/FEATURES.md`（52 项能力）、`docs/WORKFLOW.md`（10 阶段流程）、`docs/difficulty-calibration.md`（难度公式） |

### 它比我们多出来的东西（挑最值钱的）

1. **引擎语义速查**（`engine.md`）：逐条对照 prpr 源码的硬事实
   —— 事件空隙「保持不插值」、关键帧不排序、空事件数组两种后果、零时长事件被跳过、
   判定横向容差 ±159.5px、Drag 不占手指、`extra.json` 的 `bpm.time` / vec4 0–255 等。
2. **可玩性 12 项检查**：音符出界/贴边/按键碰撞/开局无准备/多指超规格/判定线瞬移/
   可读性/长条异常/双押间距/长条内嵌/跨音符手数/撞键·连打·大跳（带具体阈值）。
3. **难度预测公式**（标定 25 张参考谱，MAE 0.86 / 剔除离群 0.40）：
   ```
   difficulty = 7.53 + 2.34·ln(1+平均密度) + 0.40·ln(1+min(60,峰值密度)) + 0.64·√(最大同刻按指数)
   ```
4. **横向分位**（24 张参考谱的 x 分布）与**类型配比基准**（Tap 57 / Hold 13 / Flick 5 / Drag 25）。
5. **AI 标识层**：`charter: "xxx (AI)"`、`tags: ["AI生成"]`、0–3s 谱内水印（可选）。
6. **工作流红线**（WORKFLOW.md）：判定线瞬移不要落在音符落点附近、`alpha<0` 会连音符一起隐藏、
   文字线不放音符、每条线只做 1–2 种变化、每个高潮后留 0.5–1s 空档、
   物量对齐（13 级 ≈ 4–5 音符/s）。

### 和我们 skill 的关系

**做的事确实高度重叠**——都是"给 AI 用的 Phira 写谱工具链：生成 / 校验 / 分析 / 预览 / 打包"。
差异：

| | 我们（phira-charting-skill） | phira-chart-ai |
|---|---|---|
| 载体 | Skill 仓库：SKILL.md + docs + Python 工具 | DSH 插件：JS 工具 + Web 面板 |
| 知识 | **21 篇真实谱面拆解 + 采音/手感方法论** | 50+ 页规格式文档、prpr 源码节选 |
| 校验 | validate（格式/Triple/speed） + **sync_check（同步率）** | 60+ 条 + 可玩性 12 项 + 难度预测 |
| 特色 | 采音同步率、社区下载（phira_community）、音乐分析、歌词、真实谱面案例库 | 引擎语义、难度公式、参考谱分位、AI 声明 |

---

## 三、已搬进本仓库的 4 项

| # | 搬了什么 | 落在哪 |
|---|---|---|
| 1 | 引擎语义速查 | [`docs/01-format/07-engine-semantics.md`](../01-format/07-engine-semantics.md) |
| 2 | 可玩性 12 项检查（Python 重写） | [`tools/playability_check.py`](../../tools/playability_check.py) |
| 3 | 难度预测公式（带标定表说明） | [`tools/difficulty_predict.py`](../../tools/difficulty_predict.py) |
| 4 | 三条新踩坑：事件空隙/不排序/空数组、零时长、extra.json 三个坑 | [`docs/02-pitfalls/PITFALLS.md`](../02-pitfalls/PITFALLS.md) P24–P26 |

验证：`difficulty_predict.py` 跑《时间尽头》→ **12.90**（标称 13.0，误差 −0.10）。

### 刻意没搬

- **AI 标识/水印**：我们的谱师署名是真人（愉是心上结），不默认打 AI 标；
  需要时可按 `info.yml` 的 `tags` 自己加。
- **60+ 校验的 JS 实现**：我们的 `validate_chart.py` 已有格式/重叠/Triple/speed 硬校验，
  再补 `playability_check.py` 的 12 项就够；避免同时维护两套。
- **MIDI 解析 / 自动生成器**：我们坚持「采音优先」（见 `08-groove-and-sync.md`），
  MIDI 只在有 MIDI 源时才有意义；`chart_builder.py` + 手写采音表更可控。
