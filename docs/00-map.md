# 文档地图（我要干 X → 读这几页）

> 不确定从哪进就从这里进。**先选路线**（见 [`AGENTS.md`](../AGENTS.md) §1），再按任务找页。
> 一次别读超过 4 页——读完就动手，边做边回来查。

---

## 一、按任务查

| 我要干的事 | 先读 | 再跑 |
|---|---|---|
| 从 0 做一张能导入的谱 | [`SKILL.md`](../SKILL.md) §2 十阶段 | `python tools/analyze_music.py` |
| 拿到歌不知道从哪下手 / 要和用户对稿 | [`03-workflow/00-intake.md`](03-workflow/00-intake.md) | — |
| 真正听懂这首歌（节奏/结构/歌词/情感） | [`03-workflow/01-music-analysis.md`](03-workflow/01-music-analysis.md) | `tools/extract_tags.py` → `analyze_music.py` |
| 写音符：密度、手型、母题 | [`03-workflow/02-chart-authoring.md`](03-workflow/02-chart-authoring.md) + [`04-reference/08-pattern-lexicon.md`](04-reference/08-pattern-lexicon.md) | `chart_builder.py` |
| 批量产谱：onset 乐句、双手推演、外部教程规则 | [`04-reference/26-playability-pattern-mining.md`](04-reference/26-playability-pattern-mining.md) + [`04-reference/27-external-tutorials-to-rules.md`](04-reference/27-external-tutorials-to-rules.md) | `phrase_engine.py` → `build_from_song.py --planner onset` → `hand_trace.py` |
| 让判定线"演起来" | [`03-workflow/03-judge-line-choreography.md`](03-workflow/03-judge-line-choreography.md) + [`04-reference/11-note-and-line-choreography.md`](04-reference/11-note-and-line-choreography.md) | 路线 B 里 `seek` + `shot` 看 |
| **新一批高评分社区谱（5~108 线的对照）** | [`04-reference/34-new-community-batch.md`](04-reference/34-new-community-batch.md) | 抓取脚本、六张解剖表、spine 模式依据 |
- [35 · 平行判定线不能同时接音符 / RPE 事件插值陷阱](04-reference/35-parallel-lines-and-visibility.md)
- [36 · 逆推全过程（四阶段拆解 + 每层手法）](04-reference/36-reverse-engineering-walkthrough.md)
- [37 · 五张社区谱的阶段复现与一致性核对](04-reference/37-five-charts-stage-repro.md)
- [38 · 逐帧看谱：插图纹理线 / 文字事件 / 长 hold 当板面](04-reference/38-visual-teardown-two-charts.md)
- [39 · 事件级配方：文字线 / 插图线 / 柱阵 / shader / 假音符](04-reference/39-event-level-recipes.md)
- [40 · 编辑器叠层说明 + 81912 的贴图与 shader 体系](04-reference/40-overlays-and-texture-system.md)
- [41 · shader 参数关键帧 / camera 推拉镜 / 打击音分层 / 缓动枚举坑](04-reference/41-shader-vars-hitsound-easing.md)
- [42 · 结构层：父子线 / attachUI / 背面音符 / zOrder](04-reference/42-structure-father-attachui-above-zorder.md)
- [43 · 28 张社区谱技法统计（假音符 75%、变速 39%、贴图 14%…）](04-reference/43-technique-inventory-28-charts.md)
- [44 · 从空谱还原一段：插图过场的四步重做与四个坑](04-reference/44-rebuild-from-empty.md)
- [45 · 还原第二段：44~50 秒的三竖线层叠（含逐线参数）](04-reference/45-rebuild-segment-45s.md)
- [46 · 还原工具与配方（rebuild_segment.py + 四约束）](04-reference/46-rebuild-recipe-and-tool.md)
| **社区谱师的演出技法（采音依据/连贯性/父线/禁手）** | [`04-reference/33-techniques-from-charters.md`](04-reference/33-techniques-from-charters.md) | 读第 3、4、5 条，直接对应 `perform.py` 与 `stage.py` |
| **想看社区谱到底怎么"构图"（长线/镜像/负空间）** | [`04-reference/32-composition-language.md`](04-reference/32-composition-language.md) | `stage_probe.py` 拆社区谱 → `stage.corridor/funnel` |
| **用判定线拼出闭合图形并整组旋转/呼吸** | [`04-reference/31-line-geometry.md`](04-reference/31-line-geometry.md) | `stage.py`（先跑 `tmp-ring` 那种最小例）→ 编辑器 Render 验证 |
| **渲染出来却是别的谱 / 定不上时间 / 片长不对** | [`06-qc/05-silent-render-failures.md`](06-qc/05-silent-render-failures.md) | `rpe.mjs load`（自带核验）→ `render-one.sh`（先关旧面板） |
| **让真实 note 参与圆/扇/框/菱形，并检查双手路径** | [`04-reference/28-geometric-cast.md`](04-reference/28-geometric-cast.md) | `formations.py` + `build_from_song.py --planner onset` → `hand_trace.py` |
| **看社区/自制谱真机 MP4，反推线与手序** | [`04-reference/29-editor-video-observations.md`](04-reference/29-editor-video-observations.md) | 编辑器 Render → ffprobe 核时长 → 抽帧联系表 → `teardown.py` 对照 |
| 加图片 / 文字 / 视频 / shader | [`03-workflow/04-effects.md`](03-workflow/04-effects.md) + [`04-reference/13-media-layers.md`](04-reference/13-media-layers.md) | `add_paint` / `add_gif` / `add_effect` |
| 卡同步、调手感、排键 | [`03-workflow/08-groove-and-sync.md`](03-workflow/08-groove-and-sync.md) | `tools/sync_check.py` |
| 定难度、定画面比例 | [`03-workflow/05-difficulty-and-proportion.md`](03-workflow/05-difficulty-and-proportion.md) | `tools/difficulty_predict.py` |
| **在真编辑器里改，边改边看** | [`07-rpen-bridge/00-overview.md`](07-rpen-bridge/00-overview.md) → [`01-agent-loop.md`](07-rpen-bridge/01-agent-loop.md) | `rpen.mjs status / seek / shot` |
| **调用编辑器原生生成器**（曲线轨迹、文字拼合、噪域图案、振动…） | [`07-rpen-bridge/03-native-commands.md`](07-rpen-bridge/03-native-commands.md) | `rpen.mjs cmd '{"name":"..."}'` |
| 桥接的 op 语义 / 排错 | [`07-rpen-bridge/02-ops.md`](07-rpen-bridge/02-ops.md) | — |
| 桥接到底覆盖了哪些能力、缺什么 | [`07-rpen-bridge/04-coverage.md`](07-rpen-bridge/04-coverage.md) | — |
| 导入报错 | [`02-pitfalls/PITFALLS.md`](02-pitfalls/PITFALLS.md) | `bash tools/selfcheck.sh` |
| 写完自检、出联系表/视频 | [`06-qc/01-self-check.md`](06-qc/01-self-check.md) + [`02-visual-selfcheck.md`](06-qc/02-visual-selfcheck.md) | `preview_render.py` |
| 上真机验证手感 | [`06-qc/03-real-engine.md`](06-qc/03-real-engine.md) | — |
| 偷师社区高分谱 | [`04-reference/03-community-sampling.md`](04-reference/03-community-sampling.md) | `tools/phira_community.py` |
| 找歌 / 找皮肤 / 换材质 | [`05-resources/02-asset-sources.md`](05-resources/02-asset-sources.md) | `python tools/fetch_music.py "歌名" --artist "作者" --out ..\assets\songs` |
| 查字段类型、源码在哪 | [`05-resources/01-links.md`](05-resources/01-links.md) | `rpen.mjs cmd '{"name":"editor_source"}'` |
| 接手仓库、别弄坏已有内容 | [`../AGENTS.md`](../AGENTS.md) | — |
| **手动在编辑器里制谱（学操作）** | [`08-editor-authoring/01-manual.md`](08-editor-authoring/01-manual.md) | 打开 RPE Next |
| **一首歌全交给 agent 做完**（导入→分段→验收→落盘→打包） | [`08-editor-authoring/03-agent-driven.md`](08-editor-authoring/03-agent-driven.md) | `setfile` → `shots` → `dump` → `pack_phira.py` |
| **让谱"有味道"**：段落编排、甩线、层叠、仿精品谱 | [`08-editor-authoring/04-choreography.md`](08-editor-authoring/04-choreography.md) | `cmd trajectory_generate / curve_notes / event_shake` |
| **出包给 Phira 玩**（zip 结构、info.yml、手机导入、失败对照） | [`09-delivery/00-phira-package.md`](09-delivery/00-phira-package.md) | `python tools/pack_phira.py` |
| 编辑器路线怎么和代码路线分工 | [`08-editor-authoring/00-index.md`](08-editor-authoring/00-index.md) | — |
| 挑 / 装模组（内置与市场） | [`08-editor-authoring/02-market-mods.md`](08-editor-authoring/02-market-mods.md) | 顶栏「模组」 |
| 别的 agent / 脚本能不能接管编辑器 | [`07-rpen-bridge/05-who-can-drive.md`](07-rpen-bridge/05-who-can-drive.md) | `127.0.0.1:9222/json/list` |

---

## 二、四个目录各管什么（别放错地方）

| 目录 | 管什么 | 不是什么 |
|---|---|---|
| `docs/01-format/` | **事实**：字段类型、时间系统、引擎语义 | 不是教程，不写"建议怎么做" |
| `docs/02-pitfalls/` | **后果**：报错原文 → 病因 → 修法 | 不是规范 |
| `docs/03-workflow/` | **方法**：先做什么后做什么、怎么判断 | 不写字段表 |
| `docs/04-reference/` | **样本**：拆解、案例、手法词典 | 不是可直接抄的成品谱 |
| `docs/05-resources/` | **外部**：链接、曲源、素材 | — |
| `docs/06-qc/` | **验收**：怎么证明它好了 | — |
| `docs/07-rpen-bridge/` | **桥接这条通道**：能干什么、谁都能接、排错 | — |
| `docs/08-editor-authoring/` | **编辑器路线**：手动怎么制谱、实时编排循环、模组怎么挑、agent 全流程、表演编排 | 不是代码线的替代 |
| `docs/09-delivery/` | **交付**：出 zip、交给主人手机导入、失败对照 | 不是格式规范（格式在 `01-format/`） |
| `docs/00-learning-log.md` | **时间线**：谁在哪天试了什么、错了什么 | 只追加，不改旧条目 |

---

## 三、编号约定（新加文档照这个来）

- `docs/NN-主题/NN-名字.md`，两位数字，顺序即阅读顺序；`00-` 留给总览。
- 案例：`04-reference/NN-case-曲名拼音.md`。
- 一份文档只回答一个问题；跨主题的内容写交叉链接，不复制段落。
- 写完在**本文件**的表里加一行，否则下一个 agent 找不到它。