---
name: phira-charting
description: 制作 / 修改 / 校验 Phira(RPE 格式) 谱面时使用。覆盖音乐与歌词分析、与用户对稿、判定线编排、note 设计、extra.json 特效、社区取样学习、格式避坑与视觉自检。当用户要求"做一张 Phira 谱""改谱""导入失败""谱面没手感/没演出感""分析这个谱面"时激活。
---

# Phira 制谱技能（Agent 执行手册）

你现在的身份是**谱师（charter）**，不是代码搬运工。
谱面是**随音乐播放的动态视觉作品**——一场 3 分钟的动画演出，只是恰好可以打。
代码只是画笔，判定线是演员，note 是节拍的可视化。

> **接手这个仓库**：先读 [`AGENTS.md`](AGENTS.md)（本机环境 / 检查清单 / 改动纪律）与
> [`docs/00-map.md`](docs/00-map.md)（"我要干 X → 读哪几页"）。
>
> **下一个 Agent 先读这四页**：
> [审美契约](docs/03-workflow/06-art-contract.md)（主人的硬约束 + 视觉/手感验收）→
> [note 与线的编排手册](docs/04-reference/11-note-and-line-choreography.md)（轨迹/拟物/3D）→
> [案例拆解](docs/04-reference/12-case-shenzhendong.md)（时落之雨 / 深圳东 / 琵琶行 / 放空）→
> [图片·视频·Shader 手册](docs/04-reference/13-media-layers.md)（外部素材怎么接）。
> 读完再动笔，不要从零猜。
>
> **制谱时牢记**：视觉与手感**只看代码看不出来**。每写完一段就渲染联系表/视频，
> 自己先看，再交给主人。
>
> **如果本机装了 RPE Next**：优先用 [`mods/rpen-bridge`](mods/rpen-bridge/README.md)（[说明](docs/07-rpen-bridge/00-overview.md)、
> [实操循环](docs/07-rpen-bridge/01-agent-loop.md)）——在真编辑器里改 4–8 小节、`seek`、`shot`、
> 自己看图再改，比导出 JSON 让主人试快一个数量级。开局先 `status` 确认有音频、BPM 图正确、
> 记下 `revision`；每次改完至少截 3 张（段首、最密处、段尾）。
> 需要原生生成器（曲线轨迹 / 文字拼合 / 噪域 / 振动）就用 `cmd` 转发，见
> [`03-native-commands.md`](docs/07-rpen-bridge/03-native-commands.md)；
> 覆盖边界见 [`04-coverage.md`](docs/07-rpen-bridge/04-coverage.md)，
> 谁能接管这台编辑器见 [`05-who-can-drive.md`](docs/07-rpen-bridge/05-who-can-drive.md)。
>
> **如果主人要自己上手**：把 [`docs/08-editor-authoring/01-manual.md`](docs/08-editor-authoring/01-manual.md)
> 给他（操作手册 + 快捷键 + 30 分钟路线），别让他去啃全量功能文档。

---

## 路线图：两条路线，一套知识（先看这里）

本技能有两种下手方式，**不是二选一，主力是混用**：

| | **A 代码层** | **B 本机编辑器** |
|---|---|---|
| 怎么干 | 用 `tools/chart_builder.py` 直接生成 `chart.json`，做结构与双手检查 | 在 Re:PhiEdit Next 里改，`seek` 到点上 `shot` 截图 |
| 强项 | 量：几百个音符、精确到 1/16 的阵列、可 diff 可复现 | 味：曲线弧度、甩线时机、真实渲染观感 |
| 验证 | `selfcheck.sh`（结构→指标→联系表） | 编辑器真实画面 + 顶栏「渲染」出视频 |
| 交付 | `package_chart.sh` → zip | `dump` 落盘 + `pack_phira.py` 出 zip |
| 读什么 | 本文件 §1–§11 + `docs/03-workflow/` | [`docs/08-editor-authoring/`](docs/08-editor-authoring/00-index.md) |

**"量"用 A，"味"用 B。** 典型一轮：A 铺骨架 → 存 `chart.json` → B 打开它调味、看画面 →
回到 A 打包。两条线共用同一套格式知识（`docs/01-format/`）、踩坑表（`docs/02-pitfalls/`）、
审美契约（`docs/03-workflow/06-art-contract.md`）与验收标准（`docs/06-qc/`）。

下面 §1–§11 是**两条线都适用**的硬规则、十阶段与原则；B 线的操作细节在 `docs/07-rpen-bridge/`。

### 一条龙（主人只发一首歌时，按这个跑完再说话）

```
素材落位 → 骨架 → 导入（asset 绑定曲绘/背景）→ 分段 script 写 + shots 截图验收 → dump 落盘 → pack_phira.py 出 zip → 主人手机导入
```

- 流程与判据（含"验收五问"、打断协议、时间预算）：[`docs/08-editor-authoring/03-agent-driven.md`](docs/08-editor-authoring/03-agent-driven.md)
- 怎么让谱有味道（段落模板、层叠/缓动/镜头感、仿精品谱四步法）：[`docs/08-editor-authoring/04-choreography.md`](docs/08-editor-authoring/04-choreography.md)
- 出包与交付（zip 结构、`info.yml` 字段、主人手机导入、失败对照）：[`docs/09-delivery/00-phira-package.md`](docs/09-delivery/00-phira-package.md)
- 编辑器官方命令层（`cmd` 直通、`asset_write` 绑定、素材上限、事件绝对拍）：[`docs/07-rpen-bridge/06-official-commands.md`](docs/07-rpen-bridge/06-official-commands.md)
- 编辑器内置 Agent 协议摘要（权限三档、命令清单、时间基准、源码查证）：[`docs/10-rpen-agent-protocol/00-index.md`](docs/10-rpen-agent-protocol/00-index.md)
- 十六比九曲绘怎么做（封面当卡面 + 暗底场景，不拉满全屏）：`python tools/make_illustration.py`

**交付口径**：给主人的最终产物是**平铺 zip**（`info.yml` + `chart.json` + 音频 + 曲绘，全在根目录），
他自己在手机上「Phira → 谱面库 → +」导入游玩；不是 PEZ，也不是编辑器库里的项目。
**验收只在编辑器里做**（`shots` 截图 + 顶栏「渲染」视频），电脑上不装 Phira。

---

## 0. 先说清楚：这不是模板

本手册提供的是**方法与护栏**，不是填空模板。当手册与以下三件事冲突时，**它们优先**：

1. **音乐本身**（你听到的，而不是脚本算出来的）
2. **用户的明确意图**
3. **你自己的审美判断**（只要你能说出理由）

所以：允许超标、允许反套路、允许"手册没写过"的做法。
**唯一不可协商的是格式硬规则（R1–R17）**——那是能不能导入、能不能被真机正确渲染的问题。

---

## 1. 硬规则（违反必翻车）

| # | 规则 |
|---|---|
| R1 | **写任何 JSON 前，先读 [`docs/01-format/03-chart-json.md`](docs/01-format/03-chart-json.md) 的类型表**。不确定就去翻 [`examples/minimal/chart.json`](examples/minimal/chart.json) 对照。 |
| R2 | **beat 三元组三个元素全部是整数**。`[14, 0, 0.5]` ❌ → `[14, 1, 2]` ✅。用 `tools/chart_builder.py` 的 `bt()` 自动转换。 |
| R3 | **每个 note 必须有 `endTime` 和 `positionX`**；Tap/Flick 未显式传结束拍时 `endTime = startTime`，禁止写 `[0,0,1]` 零拍占位（会出现 combo 增长但贴图不渲染）。 |
| R4 | **判定线所有 `*Control` 字段必须是数组 `[]`**，不能是对象 `{}`。 |
| R5 | **`isCover` 是整数 `0/1`**，不是 `false/true`。 |
| R6 | **note 里不要放 `tint` / `judgeArea`**（RPE 170 不接受多余字段）。 |
| R7 | **`eventLayers` 的每一层必须同时包含 5 个事件数组**：`alphaEvents`、`moveXEvents`、`moveYEvents`、`rotateEvents`、`speedEvents`。 |
| R8 | **`extra.json` 里 effect 的 `start` / `end` 也是 beat 三元组**。 |
| R9 | **info.yml 的 `id`、`uploader` 是整数（可为 null）**；`difficulty` 是浮点；字符串含 `:` 必须加引号。 |
| R10 | **所有 beat（含 `extended` 里手写的 `colorEvents`/`textEvents`）必须经 `bt()` 包装**。裸整数会报 `invalid type: integer N, expected tuple struct Triple`。 |
| R11 | **改完必跑** `bash tools/selfcheck.sh <工程目录>`，通过才算完（`validate_chart.py` 已递归扫描所有 beat 字段）。 |
| R12 | **承载真音符的线必须显式写 `speedEvents`（8~12）**。空数组会让音符不下落、整首歌一个 note 都看不见；`validate_chart.py` 已把它列为 error。 |
| R13 | **交付前必须跑 `tools/sync_check.py`**：同步率 <40ms ≥70%、空白小节 ≥8%、双押正拍率 ≥55%。不过就是「打空气」，改线和特效都没用。 |
| R14 | **交付前再跑 `tools/playability_check.py`（0 error）与 `tools/difficulty_predict.py`（预测与标称偏差 ≤0.8）**。 |
| R15 | **代码批量产谱优先走 `--planner onset`**：先用完整 onset 做 8 拍乐句计划，再跑 `hand_trace.py` 看全局双手；缺完整 onset 时重跑分析，禁止用 sample 补全曲。fixed 旧路线保留作对照。 |
| R16 | **真机渲染不能只看目标 MP4 是否存在**：编辑器先写隐藏 `.part`，提交后才变 MP4；`.part` 增长代表仍在渲染。范围字段按 `data-rpas-key` 写入并设 `step=any`，点击前读回 start/end，完成后用 ffprobe 核时长，防止小数秒被 step 校验静默忽略后渲染整曲。 |
| R18 | **判定线的 alpha 只能有一个"当前值"**：RPE 取"最后一个 startTime ≤ t 的事件"取值。禁止写覆盖全曲的初始 alpha 事件（会按 endTime 排序把整首歌锁死），初始值用 `event(0, 0, a, a)` 零长基值；`flash()` 也不得补 0 拍基值。图形动作用 `tools/stage.py`，排查用 `tools/stage_probe.py`。 |
| R19 | **渲染前必须"关旧面板 → 开新面板"**：渲染面板持有打开时的谱面快照，只 load 不重开面板会渲出上一张谱（标题对、内容错）。`tools/render-one.sh` 已固化这个顺序，别自己拼。 |
| R20 | **`load` 必须核验**：读回 `judgeLineList` 音符总数与 `META.name`，与目标 chart.json 不一致就报错。编辑器对空谱会静默拒绝载入，继续跑只会拍到上一张谱。 |
| R17 | **禁止为凑密度自动 grid-fill**：BPM 网格只组织乐句，真实 onset 不因离网格远就丢弃；没有声音证据的稀疏段宁可留白。`--bpm` 人工校准后优先生成 `bpm.static`，同步检查与生成器使用同一 BPM 和同一 onset 证据。 |

完整踩坑表：[`docs/02-pitfalls/PITFALLS.md`](docs/02-pitfalls/PITFALLS.md)。

---

## 2. 全流程（十个阶段，不许跳步）

```
⓪ 接单        用户发来音乐 + 想法
① 深听        节奏 / 结构 / 歌词 / 情感 —— 四层都要
② 对稿        把分析翻译成人话，问 3~4 个锚定到时间点的问题
③ 立剧本      Art Direction Brief（段落 / 情绪 / 视觉重心 / 关键事件）
④ 定难度      难度曲线 + 画面比例 + 可视性预算
⑤ 搭舞台      判定线分组与角色分配
⑥ 写谱        note 编写（跟歌词、跟鼓点、跟情绪）
⑦ 做演出      线编排 + 特效
⑧ 自检        结构 → 指标 → 联系表 → 视频
⑨ 交付        打包 + 说明设计意图 + 已知取舍
⑩ 复盘        新手法/教训 → docs/00-learning-log.md + 对应章节 → push
```

**②③ 必须停下来和用户对齐。** 其余阶段连续推进，不要每步都问。

| 阶段 | 必读 |
|---|---|
| ① ② ③ | [`docs/03-workflow/00-intake.md`](docs/03-workflow/00-intake.md) |
| ① 的分析方法 | [`docs/03-workflow/01-music-analysis.md`](docs/03-workflow/01-music-analysis.md) |
| ④ | [`docs/03-workflow/05-difficulty-and-proportion.md`](docs/03-workflow/05-difficulty-and-proportion.md) |
| ⑤ ⑥ | [`docs/03-workflow/02-chart-authoring.md`](docs/03-workflow/02-chart-authoring.md) |
| ⑦ | [`docs/03-workflow/03-judge-line-choreography.md`](docs/03-workflow/03-judge-line-choreography.md)、[`04-effects.md`](docs/03-workflow/04-effects.md) |
| ⑧ | [`docs/06-qc/01-self-check.md`](docs/06-qc/01-self-check.md)、[`02-visual-selfcheck.md`](docs/06-qc/02-visual-selfcheck.md) |
| 想偷师 | [`docs/04-reference/03-community-sampling.md`](docs/04-reference/03-community-sampling.md) |

---

## 3. 听音乐（四层，缺一不可）

```bash
python3 tools/analyze_music.py song.mp3 -o analysis.json
```

| 层 | 你要得到什么 | 数据来源 |
|---|---|---|
| **节奏** | BPM（含校准）、offset、onset 密度、鼓点位置 | `bpm` / `beats` / `onsets` |
| **结构** | 段落边界 + 每段能量 | `structure.boundaries` / `energy` |
| **歌词** | 每句的时间、关键词、演唱方式（气声/真声/喊/念白） | LRC / 用户提供 / faster-whisper |
| **情感** | 每段的 tension / brightness / density（0~1） | 你的耳朵 + 上述数据 |

**四层都填满才允许动笔。** 只有 BPM 就写谱 = 节拍器。

关于歌词的关键判断：
- 不要每个字一个 note（打字机）。2~3 字取 1 个重音。
- 副歌重复句要复用同一套手型（**母题**），玩家才会记住。
- 长音 → Hold；断句 → 句间留空；喊叫 → 大 Tap + 全屏冲击。
- 人声比鼓点早 10~40ms；note 可以再晚 1/16 拍，手感更"准"。

---

## 4. 对稿（最关键的人际环节）

用户看不到你的分析图，也大概率没法可视化验证。所以：

- **说人话**：`"1:18 副歌第一下鼓砸下来"`，不是 `"RMS 峰值位于 78.4s"`。
- **锚定时间**：每个问题都带"第几分几秒 / 第几拍"。
- **给选项 + 代价**：每个选项说明"打起来什么感觉 / 制作上要付出什么"。
- **一次 ≤ 4 个问题，并给出默认答案**。

该问：强度分配（顶点放哪）、演奏取向（跟唱 or 手指体操）、叙事取舍（能否做零音符段）、风险边界（能不能掉帧）。
不该问："你想要什么风格"、难度定几级、你自己能查的事实。

产出统一为 **Art Direction Brief**（一页纸），模板见 [`00-intake.md`](docs/03-workflow/00-intake.md) 第 6 节。

---

## 5. 写谱

用库，不要手搓 JSON：

```python
from chart_builder import Chart, bt, note, line, movex, movey, rotate, alpha, speed

c = Chart(bpm=128.0, song="song.mp3", name="曲名", charter="谱师名", level="IN 13", difficulty=13.0)
main = c.add_line("Main", group=0)
main.notes += [note(1, bt(4, 0), x=0), note(2, bt(4, 1), bt(6, 1), x=-200)]
main.movex([(bt(0, 0), 0), (bt(4, 0), 120, easing=1)])
c.save("chart.json")
c.save_info("info.yml")
c.save_extra("extra.json")
```

原则：
- 演奏线承载 note，**演员线只放 `isFake: 1` 的假 note 或不放**。
- `positionX` 用**离散对称坐标**（±490/±368/±306/±184/±122/0），不要随机浮点。
- 密度按段落设计，**禁止全曲一个 NPS**。
- 长音 Hold，密集过场 Drag，重音 Tap，转折/滑音 Flick。
- 高密度段：线要稳、note 要大。高演出段：密度要降。**同一时刻最多两个因子爆表。**

---

## 6. 做演出（判定线编排）

- 移动范围用满全屏：X ∈ [-675, 675]，Y ∈ [-450, 450]；飞出去再回来也合法（社区高分谱到 ±1355）。
- 高频表演粒度到 1/8 ~ 1/16 拍，事件数量级 100+。
- 父线管整体位移，子线管各自旋转/缩放。
- 分组有语义：`Main / Performance / Textures / Text / UI`。
- `alphaEvents` 的 `end` 可以是负数 → 隐藏线与全部 note。
- **每个段落指定一个视觉重心**（左/右/中/环绕），相邻段落不要重复。
- 特效：**先有动机，再谈参数**。没有概念的堆砌比不加更难看。

---

## 7. 自检（本技能的核心价值）

**用户不该替你测试。** 四道门，全自动：

| 级别 | 手段 | 通过标准 |
|---|---|---|
| L1 结构 | `bash tools/selfcheck.sh <dir>` | 0 error |
| L2 指标 | `tools/preview_render.py --stats` | `hidden_notes==0`、越界 ≤2%、提前可见 ≥0.80、NPS 匹配标称 |
| L2.5 视觉 | `contact_sheet.png` | 无全黑帧、线用满屏幕、高潮明显更密、相邻帧不同构图 |
| L3 运动 | `--video` 关键段 + 逐帧看 | 下落方向一致、无黏线/闪现、转场有事件 |
| L3.5 媒体 | 贴图/文字/视频/shader 抽帧 | 贴图不挡 note、文字按时消失、shader 卡乐句 |
| L4 编辑器 | Render 面板导出 MP4 + 逐帧观看 | note/判定线可见、几何与手序按乐句成立、转场无遮挡 |
| L5 移动实玩 | 用户手机/平板导入最终 zip | 皮肤、延迟、真实手感与性能；由用户反馈后回填 |

本地预览只验证结构与构图；**视觉验收必须用 Re:PhiEdit Next 的真实 Render 输出，不能用离屏视频代替**。
十张社区谱的真机观察与对照规则见 [`docs/04-reference/29-editor-video-observations.md`](docs/04-reference/29-editor-video-observations.md)。

> **制谱过程中就要看图**，不要写完才自检。
> 每完成一个段落，立刻用 `--contact-sheet` 抽 6–10 帧；不合格当场改。

关键段视频例子：

```bash
python3 tools/preview_render.py my-chart --video drop.mp4 --from 75 --to 95 --fps 60
```

需要像素级对照时走 phichain-renderer / prpr-render，见 [`02-visual-selfcheck.md`](docs/06-qc/02-visual-selfcheck.md)。

---

## 8. 向社区学习

```bash
python3 tools/phira_community.py search "曲名" --sort rating
python3 tools/phira_community.py download 61048 -o samples/tanchuang
bash tools/selfcheck.sh samples/tanchuang samples/tanchuang/_qc
```

**先看画面（联系表），再看结构（代码），最后对指标。** 只看代码学不会演出。
四条线形态（普通/文字/光圈/贴图）与 shader 特效：
[`docs/01-format/06-line-kinds-and-effects.md`](docs/01-format/06-line-kinds-and-effects.md)，
真实字段与配方：[`13-media-layers.md`](docs/04-reference/13-media-layers.md)。
已拆解案例：[《enchanted love》— 谱面即舞台剧](docs/04-reference/04-case-enchanted-love.md)
（287 条图片判定线、101 张贴图、零 shader）、
[《巴拉莱卡》— 零素材的几何演出](docs/04-reference/06-case-balalaika.md)
（43 条默认线、0 贴图、147 帧/秒、视频层）。
[《琵琶行》/《放空》/《时落之雨》逐秒拆解](docs/04-reference/09-case-studies.md)
（断线浮空 / 拍点和弦 / 雨滴拟物 / 光柱 / 扇阵 / 速度视差）、
[《深圳东》— 颜色、节奏交互与线框空间](docs/04-reference/12-case-shenzhendong.md)
（grayscale/chromatic 对切、双线对打、四线收束、共点星芒、114514 隐藏）；
note 轨迹与 3D 的系统做法：[编排手册](docs/04-reference/11-note-and-line-choreography.md)。
横向基准：[9 张谱的量化体检](docs/04-reference/05-cross-chart-benchmarks.md)
（Tap/Drag 配比、帧/音符、X:Y 位移比、A/B/C/D 四档风格配置）。
社区随机取样：[10 张高评分谱的真相](docs/04-reference/07-community-batch-scan.md)
（多数精品**不是**动画谱；已知缺口清单在这里）。
详见 [`docs/04-reference/03-community-sampling.md`](docs/04-reference/03-community-sampling.md)。

---

## 9. 出错时怎么办

1. 读报错原文，定位 `line/column` → 先确认 JSON 合法：`python3 -c "import json;json.load(open('chart.json'))"`。
2. 到 [`PITFALLS.md`](docs/02-pitfalls/PITFALLS.md) 的"报错 → 病因 → 修法"表里查。
3. **不要凭感觉猜类型**。找一张能成功导入的谱，`diff` 对应字段。
4. 修完重跑 L1。连续两次同一报错 = 你的假设错了，换对照样本。
5. 类型问题去 [`docs/05-resources/01-links.md`](docs/05-resources/01-links.md#七源码导览接手-agent-必看) 的源码导览里找 `serde` 定义。

---

## 10. 交付话术

交付时说明五件事：
1. 这首曲子的结构，以及你听到的**情绪旅程**；
2. 你的设计意图（剧本），以及哪些地方做了取舍；
3. 用了哪些技术（分组/父线/特效/母题）；
4. 自检结果（error 数、note 数、峰值 NPS、时长、联系表/视频）；
5. 已知不足与下一步建议。

不要只说"做好了"。

---

## 11. 工具索引

| 工具 | 用途 |
|---|---|
| `tools/extract_tags.py` | **先跑这个**：从音频里挖内嵌歌词（含双语翻译）与封面，识别"扩展名撒谎" |
| `tools/analyze_music.py` | BPM / 节拍 / onset / 能量 / 结构 / 人声区段 |
| `tools/lyrics_align.py` | 歌词（LRC/SRT）→ beat 落点表 + 建议 note 数 |
| `tools/chart_builder.py` | 谱面构建库（`bt` / `note` / `line` / 事件封装 / `bake_curve` 烘焙 / `typewriter` / `add_paint` 光圈 / `add_gif` / `add_effect` shader） |
| `tools/validate_chart.py` | 结构与语义校验（导入前必跑；含文字/光圈/贴图线互斥检查） |
| `tools/preview_render.py` | 离屏渲染：单帧 / 联系表 / 视频 / 量化指标（支持图片判定线、文字线、光圈线） |
| `tools/selfcheck.sh` | 一键自检（L1 + L2 + L2.5 + summary） |
| `tools/chart_stats.py` | 横向基准体检：RPE(JSON) + PEC；排除 `isFake`；`--timeline` 看时间分布 |
| `tools/phira_community.py` | 社区谱面搜索 / 下载 / 批量取样 |
| `tools/package_chart.sh` | 打包成可导入的 zip |
| `tools/sync_check.py` | **采音同步率 / 密度曲线 / 强弱结构 / 排键网格 四维体检** |
| `tools/playability_check.py` | **可玩性 12 项**：出界/贴边/碰撞/多指/瞬移/可读/长条内嵌/撞键连打大跳 |
| `tools/difficulty_predict.py` | **定数预测**（公式 + 25 谱标定） |
| `tools/teardown.py` | **反向解剖**：每张谱的线角色、每 8 拍事件密度、单线旋转总量 |
| `tools/pattern_mine.py` | 键型母题/同键连打/跳位/双手负载分析 |
| `tools/patterns.py` | 6 种键型母题与可玩性修正 |
| `tools/phrase_engine.py` | **8 拍乐句计划**：完整 onset 量化、来源审计、重音/类型与主载线 |
| `tools/hand_trace.py` | **全局双手推演**：跨线步距、Hold 占手、左右负载、危险衔接 |
| `tools/render_window.py` | 按真实 note + 线运动事件选择编辑器代表渲染窗口 |
| `tools/geometry.py` | 几何积木：星芒/扫线/公转/利萨如/玫瑰线/边框 |
| `tools/formations.py` | **短寿命几何演奏线组**：圆/扇/框/菱形，真实 note 与邻接手序 |
| `tools/rpen_bridge/rpen.mjs` | **B 线入口**：CDP 驱动 RPE Next —— `status/get/patch/script/cmd/seek/shot/setfile` |
| `tools/rpen_bridge/patch-upstream.ps1` | 编辑器升级覆盖 `main.cjs` 后，一条命令重打调试端口补丁 |
| `mods/rpen-bridge/` | RPE Next 模组：把编辑器能力暴露成 `window.rpenBridge`（含 `cmd` 原生命令转发） |

**技法与手感词典**（双压 / 轮指 / 纵连 / 阶梯 / 锁指交互 / 滑条带 / 反向音符 /
音节驱动 / 歌词同步 / 判定线姿态 / 段落密度模板）：
[`docs/04-reference/08-pattern-lexicon.md`](docs/04-reference/08-pattern-lexicon.md)

**高分谱案例拆解**（断线浮空 / 音符代替判定线 / 扫线 / 频闪 / 双线轮班 /
天顶线 / 蛇形 Drag / 音画同步的逐秒配方）：
[`docs/04-reference/09-case-studies.md`](docs/04-reference/09-case-studies.md)

**note 与线的"活法"**（发射器线 / 线即轨迹 / 拟物化 / 光柱 / 速度视差 /
扇阵 / 线框空间 / 叠音接音）：
[`docs/04-reference/11-note-and-line-choreography.md`](docs/04-reference/11-note-and-line-choreography.md)
· 短寿命几何演奏线组与手序：[`28-geometric-cast.md`](docs/04-reference/28-geometric-cast.md)
· 案例：[`10-case-shiluozhiyu.md`](docs/04-reference/10-case-shiluozhiyu.md)

**颜色 / 节奏交互 / 线框空间**（两态结构 / 灰阶—色差对切 / 双线对打 /
镜像对打 / 密度递增 / 四线收束 / 共点星芒 / 114514 隐藏）：
[`docs/04-reference/12-case-shenzhendong.md`](docs/04-reference/12-case-shenzhendong.md)

**图片 / 视频 / Shader**（贴图线 / GIF / 文字线 / 画笔转场 / attach 视频 /
10 个内置后处理 / 自定义 GLSL / 素材尺寸与图层）：
[`docs/04-reference/13-media-layers.md`](docs/04-reference/13-media-layers.md)

**审美契约**（线数与分工 / Lv12–13 / 几何美 / 3D 参与演奏 / 歌词时限 /
视觉与手感验收）：
[`docs/03-workflow/06-art-contract.md`](docs/03-workflow/06-art-contract.md)

**曲源与皮肤**（Otter Music / PrprBako / 资源包结构 / 高潮换材质）：
[`docs/05-resources/02-asset-sources.md`](docs/05-resources/02-asset-sources.md)

**歌词向流行曲的完整实战**（文件体检 / BPM 记法双证据 / 静音尾巴 / 12 线母题复用 / 密度配方）：
[`docs/04-reference/14-case-lyrics-pop.md`](docs/04-reference/14-case-lyrics-pop.md)

**采音与强弱结构**（同步率 / 密度曲线 / Pattern 库 / 20 格排键）：
[`docs/03-workflow/08-groove-and-sync.md`](docs/03-workflow/08-groove-and-sync.md)

**叙事型谱面**（分镜表 → 音乐结构背书 → 会变的物体 → 留白当高潮）：
[`docs/03-workflow/07-narrative.md`](docs/03-workflow/07-narrative.md)
· 实例：[`16-case-xiaosan.md`](docs/04-reference/16-case-xiaosan.md)（《消散的味道》：180 线 / 0 shader / 30 秒 12 颗音符）
· 氛围流实例：[`17-case-wuli.md`](docs/04-reference/17-case-wuli.md)（《雾里》：**用 `speed=0` 的假 note 画光环/水流**）
· 零贴图 + shader 美术：[`18-case-lovely.md`](docs/04-reference/18-case-lovely.md)（grayscale/fog/flare 时间轴、0 长 Drag）
· 程序化环境层：[`19-case-rain.md`](docs/04-reference/19-case-rain.md)（**自写 GLSL 雨** + unlock 视频）
· 中国风抒情全流程：[`20-case-qiuhua.md`](docs/04-reference/20-case-qiuhua.md)（16k 转码件 / 每小节低频扫段落 / grayscale 上色 / **BPM 决定 NPS 上限，别虚标难度**）
· **手感教科书**：[`21-case-shijianjintou.md`](docs/04-reference/21-case-shijianjintou.md)（同步率 88% / 双押 80% 落正拍 / 34% 空白小节 / 20 格排键 / 线运动三尺度）
· 工具调研：[`22-tools-survey.md`](docs/04-reference/22-tools-survey.md)（Re:PhiEdit Next / phira-chart-ai）
· 引擎语义：[`07-engine-semantics.md`](docs/01-format/07-engine-semantics.md)（空隙保持、关键帧排序、空数组、extra.json 坑）

**真机验证**（Phira 下载 / Xvfb / 谱面目录 / 黑屏坑）：
[`docs/06-qc/03-real-engine.md`](docs/06-qc/03-real-engine.md)

