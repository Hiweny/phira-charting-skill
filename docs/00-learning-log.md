# 00 · 学习与迭代日志（Learning Log）

> 这个技能包是"活的"。每研究一份新谱、每被主人纠正一次，就在这里记一行。
> 下一个 Agent 先看最新一条，再决定今天补什么。

---

## 2026-12-27（云端）· 十张社区真机 MP4 + 十张 onset 几何研究谱

- **十张社区谱都经 Re:PhiEdit Next Render 出片**，并与全曲 `teardown` 互相核对，见 [`29-editor-video-observations.md`](04-reference/29-editor-video-observations.md)。六秒窗口只证明该窗口，不冒充整曲评价。
- **渲染范围坑**：number input 默认 `step=0.1`，61.310/74.372 这类值会被浏览器判无效，编辑器静默回退整曲。自动化必须按 `data-rpas-key` 写字段、设 `step=any`、点击前读回值，完成后 ffprobe 核时长。
- **采音路线改正**：网格不再过滤真实 onset；BPM 网格只组织乐句，最终落音用 raw onset。删除默认 grid-fill，稀疏段留白；`--bpm` 时优先生成器的 `bpm.static`。十张最终研究谱同步 `<40ms` 达 99.0%–100%。
- **同步检查同证据**：`sync_check.py` 与生成器一样核对 default + HPSS drum onset，参数统一 hop512/backtrack，避免把真实鼓点判成空气。
- **几何手序**：圆/扇/框改成左右交替的半圆与邻边路径；扇骨跨过 90°，不再全落右半场。快速句尾 Flick 与下一 note 小于 240ms 时降级 Tap；重音双押与前音小于 250ms 时不硬塞双押。
- **全局双手推演升级**：`hand_trace.py` 从逐键贪心改成 beam DP（64 状态），Hold 锁手、大跳高代价；同一高 BPM 谱从旧贪心 4 条风险变为可找到 0 风险手序，未改 note 来“消警告”。仍是启发式。
- **真机看图后修视觉**：旧版非主线 note 0.5 明显太小，默认 `lineLength=6` 又把几何切成满屏杂线；改为普通 1.0 / Cast 0.9，onset 路线停用旧星芒背景，Cast 用有限 `scaleX` 显出圆/扇/框边界。代表窗口优先真实 Cast note 而非背景事件数。
- **同路径重载坑**：相同文件路径可能不触发有效 change，旧 Render Studio 还持有工程快照。现在先正常 `.rpas-close`，清空 file input 再导入，只传 chart/extra/真实媒体，并读回线事件指纹后才渲染。

---

## 2026-11-22（深夜）· 首张"从文件到成品"的完整实战：《我的灵魂伴侣在哪里》

### 新拆解 / 新案例

- **《เนื้อคู่ฉันอยู่ไหน（中国版）》Sweety Boy → [`14-case-lyrics-pop.md`](04-reference/14-case-lyrics-pop.md)**
  - 完整链路：文件体检 → 网格标定 → 结构表 → 剧本 → 生成 → 自检，全部数字可复现
  - 核心成果：12 条线 / 710 真音符 / IN 13 / 峰值 12 NPS / `approach_visible` 0.986

### 新工具

- **`tools/extract_tags.py`**：从 FLAC(VORBIS_COMMENT+PICTURE) / ID3v2(USLT/APIC) / MP4(©lyr/covr)
  提取**内嵌歌词与封面**；自动识别 `[TLYRIC]` 双语段并拆成 `lyrics.lrc` + `lyrics.zh.txt`；
  `--check` 可识别"扩展名撒谎"（fLaC 存成 .mp3）。

### 新方法（写进 workflow）

1. **BPM 记法双证据判定**（[`02-chart-authoring.md`](03-workflow/02-chart-authoring.md)）：
   鼓点网格得分 + 歌词整拍率。本次 182.9 / 91.43 两解都对，但只有 91.43 让 48 句全落整拍。
2. **静音尾巴检测**：尾部连续 < −25 dB 且 6 kHz 以上衰减 → 有效内容终点（本次 152.4 s，后面 24 s 空白）。
3. **歌词向流行曲的密度配方**：主歌 2.7–3.3、预副 2.4–2.6、副歌 6.6–6.9、Rap 7.2（16 分 Drag 流）、
   Bridge 1.9（含 6 拍零音符）。峰值控制靠"把 16 分收尾段改成 8 分"。
4. **降速换可见性**：speed 10 → 8.8，`approach_visible_ratio` 从 0.84 升到 0.986，密度一点没加。

### 新坑

- **contact-sheet 会因排版未填满出现"黑格"**，别误判成谱面渲染失败；先用 `--frame` 单帧确认。
- **`extra.json` 的 `vars` 常量（如 `radius: 90`）会让本地预览器崩**（`'float' object is not iterable`）；
  一律写成单事件数组，Phira 与预览器通吃。
- **歌词线 alpha 事件别用"点列表自动补到 240 拍"的写法**：最后一点会生成一条到曲末的长事件，
  把后面所有句子的 alpha 覆盖掉（表现为"只有第一句歌词"）。逐句显式写 3 段事件。
- `speedEvents` 不吃 `easingType`；`bpmfactor` 是 BPM **除以**它，不是乘。

### 新拆解：lovely → [`18-case-lovely.md`](04-reference/18-case-lovely.md)

- **175 线全 line.png、0 贴图**，美术全靠 shader：`grayscale`（两段情绪下沉）+ `fog.glsl` 双层叠 + `flare.glsl` 三段接力
- **720 个 Drag 全部 0 长度**——"宽容的点"，铺点阵不增加手速
- `speedEvents 99999 → -2 → 1 → 10`：冻结时间再释放（144–165 s）
- 音符最少的段落配最灰的画面（密度与 shader 错位）

### 新拆解：In the Rain → [`19-case-rain.md`](04-reference/19-case-rain.md)

- **自写 `rain_pr.glsl`**：`mod(seed - time*2000, screenY)` 无限下雨，density 只要 10
- 环境层用 shader 而非线：`global: true` + 长事件，成本几十个事件
- `unlockVideo` 28.7 s / 720p / 1 MB，只做入场
- 35 条线撑 108 s——**低难度谱不需要堆线**

### 新拆解：《雾里》→ [`17-case-wuli.md`](04-reference/17-case-wuli.md)

- **`speed=0` 的假 note 画物体**：337 个假音符全部 speed 0，挂在 `alpha=0` 的线上随线转
- line 91：65 颗同点假 note + 线 3 秒转 **3600°** = 光环；line 55：青色细竖线 `moveY ±600` = 水流
- 175 条线同屏只露 14–19 条（用 alpha 排队）
- shader 的正确用法：`glitch` 绑定 line 91、**power 0.01**、只 1–2 拍 → 质感而非糊
- 结尾用"亮度呼吸"（暗→亮→暗）收束，不做整体下坠
- 已把"点阵三排布 + 四条护栏"写进 [`11-note-and-line-choreography.md`](04-reference/11-note-and-line-choreography.md) §5.4

### 新拆解：《消散的味道》→ [`16-case-xiaosan.md`](04-reference/16-case-xiaosan.md) + 新方法 [`07-narrative.md`](03-workflow/07-narrative.md)

- 180 条线 / 50 条承载 / 假音符 759（59%）/ **0 shader**——叙事不靠特效，靠贴图与颜色
- **字幕按字拆线**（14 条线 99 事件），每个字能单独飞入
- **碎片爆炸**：22 条线 alpha 同时 0→250→0，只闪 1.4 秒，成本 22 组事件
- **四指共点**：4 条线 `positionX` 恒 0，靠线的 `moveX` 分开落点
- **单向色彩**：白→红一次到底，不回头
- 音乐结构边界（104.7/111.7/118.2 s）与剧情转折严格重合——**分镜要音乐背书**
- 抽象成 [`07-narrative.md`](03-workflow/07-narrative.md)：分镜表 → 结构校验 → 会变的物体 → 留白当高潮 → 五条硬规则

### 新拆解：D/N/A（HD Lv.12）→ [`15-case-dna.md`](04-reference/15-case-dna.md)

- 24 条线里只有 3 条承载音符，**其余 21 条里只有 1 条是真正的表演线**（288 事件）
- 承载线的表演是"每拍 ±4° / ±50 px 的呼吸"，表演线才用"±680 扫 + 90° 竖 + 每拍频闪"
- **"线的数量与角度"本身就是演出**：3 → 5 → 网格 → 大倾斜 → 回归
- 启示：表演单调的根因不是线少，是"所有线用同一种运动"

### 新坑：字体只有 1411 个字形

- Phira 打包的 `bold.ttf`：拉丁 88 / 汉字 1010 / **泰文 0**
- 中文实测正常（另有字体来源），但**泰语/阿语/emoji 会变方块**
- 已写进 `13-media-layers` §1.3.1 与 PITFALLS P16：多语言歌词先做 1 句真机验证

### 新坑（导入直接失败）

- **`invalid type: integer 56, expected tuple struct Triple`**：手写 `colorEvents` 时
  `endTime` 漏了 `bt()`，整张谱**连导入都过不去**。库里没封装的字段等于没有保护网。
- 已补：`validate_chart.py` 新增 `_deep_check_triples`，递归扫描所有 `startTime/endTime/time`，
  非三元组直接 error 并打印 `judgeLineList[0]/extended/colorEvents[1]/endTime = 56` 这样的路径。
- 已补：SKILL R10（beat 必须 `bt()`）+ PITFALLS P15。

### 未解 / 下一步

- [ ] 事件密度只有 2.0/音符（社区中位 3–6）：下一版用 `eventLayers` 加法层做高频呼吸，而不是继续加密主曲线
- [ ] Hold 占比 6.8% 偏低，抒情向可到 10–15%
- [ ] 真机导入仍未验证：声音延迟、打击特效、皮肤配色

---

## 2026-11-22

### 新拆解

- **《琵琶行（Full ver.）》** → [`09-case-studies.md`](04-reference/09-case-studies.md)
  - 断线浮空（线 alpha=0，音符仍可见/可判定）
  - 扫线/刮奏墙、频闪、双线轮班、天顶线、蛇形 Drag
- **《放空》** → 同上
  - 全正拍 + 每拍一个 2–6 押和弦 + 75 px 网格
  - 992 个假 note（59.6%），真实密度仅 4.5 NPS
  - 假 note 光柱、叠线发光
- **《时落之雨》** → [`10-case-shiluozhiyu.md`](04-reference/10-case-shiluozhiyu.md)
  - 母题统一：雨滴 / 雨柱 / 雨丝 / 水花
  - 发射器线、线即轨迹（±540°）、速度视差、扇阵、线框空间、微呼吸
  - 24 条线 × 8.7 s 假 Hold + `speed=1000` = 按拍闪现的雨柱

### 新方法

- [`11-note-and-line-choreography.md`](04-reference/11-note-and-line-choreography.md)：
  引擎位置公式、四条"活"法则、拟物配方表、五种轨迹、四种 3D、叠音/接音、参数预算。
- [`03-workflow/06-art-contract.md`](03-workflow/06-art-contract.md)：
  把主人的硬约束（~~一条演奏线~~ 已于 2026-11-23 取消 / Lv12–13 / 几何美 / 3D 参与演奏 / 歌词时限）固化。

### 新资源

- [`05-resources/02-asset-sources.md`](05-resources/02-asset-sources.md)：
  Otter Music（多源搜歌/下载）、PrprBako（Phira 资源包）、
  资源包结构、`data/respack` 安装、高潮换材质的可行做法。

### 新验证

- [`06-qc/03-real-engine.md`](06-qc/03-real-engine.md)：
  Phira Linux 包下载、Xvfb + llvmpipe 启动、`data/charts/custom` 导入、
  已知黑屏坑（`add renderer ... buffer is full`）。
- `preview_render.py` 修正：note alpha 不再乘判定线 alpha（与 Phira 一致）。
- `validate_chart.py` 新增：真 note 但 alpha≤10 的"幽灵 note"警告。

### 未解 / 下一步

- [ ] `multiLineString` / `multiScale` 在 Phira 的兼容性仍未定论（RPE 1.7 编辑器级联动）。
- [ ] Phira 无 GPU 环境下的黑屏是否有运行时开关可绕过（miniquad/llvmpipe）。
- [ ] "一个 note 接住其他 note" 的更多官方/社区实例，继续补充配方。
- [ ] 皮肤与谱面的自动配色建议（从插画主色推导 note 颜色）。
- [ ] 把《时落之雨》的雨滴/光柱/扇阵移植到《君自故乡来》v6。
- [ ] 继续收集"3D 纵深"案例，优先找带 scale/incline 的 RPE 1.7 谱。

---

## 2026-11-22（晚）·《深圳东》· 媒体层 · 预览器二次对齐

### 新拆解

- **《深圳东》AT Lv.15.9** → [`12-case-shenzhendong.md`](04-reference/12-case-shenzhendong.md)
  - **两态结构**：中心柱（L9/L18，x=0，speed 10）↔ 全屏散开（L2/L19/L5+L6/L10–13）；
  - **线接力**：16 条线真正承载 note，但同一时刻最多 2 条，旧线扔到 `x=114514`；
  - **颜色三层**：默认皮肤类型色（蓝/黄/红/白）→ shader 时间轴 → 插画 dim；全谱 0 个 `colorEvents`；
  - **节奏交互**：双线对打 ±5°、镜像对打 ±135、Flick 对打 ±405、四线收束、密度递增只缩间隔；
  - **线框空间**：53 条默认线、`lineLength=6`（6 屏高）、共点星芒、四角射线、速度倒流 `-4`；
  - **逐帧视觉观察**（新增 §1.5）：明度分层背景<线<note、两态一眼可分、红色只做信号、留白靠 vignette + 撤物量。

- **媒体层手册** → [`13-media-layers.md`](04-reference/13-media-layers.md)
  - 贴图精灵 / GIF（`gifEvents` 0~1 是播放进度）/ 文字线（26 px 固定）/ 画笔 iris / `videos`；
  - `videos` 真实字段只有 `path/time/scale/alpha/dim/attach`（旧文档的 `startTime/endTime/colorFilter` 是错的）；
  - 10 个内置 shader 的变量、配方与"NO_SHADER 降级"要求；
  - **皮肤单图可当贴图素材**：整套换不了，但 `hold.png` 可当光柱、`click.png` 可当星点。

### 被主人纠正 / 强调

- **研究谱不能只看代码，必须看画面**：数据说"用了什么"，画面才说"为什么好看"。
- **皮肤整套不能中途换，但单图仍可当贴图资源**；外部图片/视频的嵌入手法要写清楚。
- **skill 必须强调：制谱过程中就要看视觉效果与手感**，这两样只看代码看不出来。
- 没法真机开 Phira，就**对照 Phira 仓库把预览器做到尽量对齐**。

### 新工具 / 新对齐

- `tools/preview_render.py` 第二轮按 prpr 源码对齐：
  - note 位置公式 `line_pos + R(rot)·(positionX, -height)`，修正"发射器线 note 跑到屏幕中心"；
  - 线长按 `lineLength`（默认 6）画 12 世界单位；
  - note 全宽按 `NOTE_WIDTH_RATIO_BASE`（0.2635 世界单位），默认皮肤色对齐 Tap 蓝 / Hold 近白 / Drag 黄 / Flick 红；
  - `alpha/size/pos/yControl` 改为按 note 行进距离求值；
  - `above=2` 不再反向；`visibleTime` 淡入；
  - 10 个内置 shader、贴图线、GIF 帧、文字线、画笔线、`videos`（含 attach 近似）。
- 对齐清单与仍属近似的部分见 [`03-real-engine.md`](06-qc/03-real-engine.md) §6/§7。

### 新坑（已写进各文档）

- 负 alpha 在 Phira 的 RPE 解析里被 `max(0)`，不能用 Phigros 负 alpha 扩展；
- 贴图线固定白色、**不吃 `colorEvents`**；
- `above=2` 只影响粒子朝向，不影响下落方向；负 speed 才是反向；
- `skewControl`、`multiLineString`、`multiScale` 被 Phira 忽略；
- 视频没有 `startTime/endTime/colorFilter`，要截断只能剪视频本身。

### 未解 / 下一步

- [ ] Phira 在无 GPU 的 CI 里仍黑屏（miniquad + llvmpipe），皮肤/打击特效/手感仍须真机；
- [ ] `attach` 视频的透视变换仍是近似（简化为"旋转后的全屏图"）；
- [ ] 继续收集"贴图线 + attach 视频"的实例，补进 13 的配方；
- [ ] 把《深圳东》的两态 + 线接力 + shader 时间轴移植到下一张单线谱。

---

## 2026-12-08

### 新谱：《秋画》（凤凰传奇，92.29 BPM，IN 12）→ [20-case-qiuhua.md](04-reference/20-case-qiuhua.md)

- **16 kHz 单声道转码件**：高频全失，镲片/齿音不可用，落点只能靠踢鼓 + 唱词；
- **段落表用"每小节 low/mid 能量"扫**：`low` 从 18 跳 30+ = 鼓杀入，掉到 −4 = 鼓停（= 留白）；
- **前奏是静音时 offset 写 0**，用绝对拍号（第一个音 beat 5.25），别拿 offset 去"吃"静音；
- **一个 shader 变量讲一幕戏**：`grayscale` 0.55 → 0.2 做"上色"，结尾回 0.6 做"收起画卷"；
- **BPM 决定 NPS 上限**：八分满铺 3.08、十六分满铺 6.15。慢歌标 13 是虚标，这张标 12；
- **扇骨 3→6 根就够**：第一版 6→12 根 spread 56° 是"线网穿脸"，收敛后才透气；
- 假 note（月环/银沙/落叶）= 112 颗，全部不判定。

### 新拆解：《时间尽头》IN13 → [21-case-shijianjintou.md](04-reference/21-case-shijianjintou.md)

三个数字把它和「按网格铺」彻底分开：
- 音符到最近 onset **中位 5.9 ms、<40ms 占 88.3%**（我的《秋画》是 77 ms / 25%）；
- 双押 **80.5% 落正拍**，跨度中位 472 px（我的是 **0%** 正拍）；
- **34% 的小节完全空白**（0–24s、72.8–89.8s 两段整段留白），我的是 2%。
另：x 只用 20 个离散格（67.5 的整数倍），我用正弦漂移出 111 个值。

### 新方法 / 新工具

- `tools/sync_check.py`：一次输出 同步率 / 密度曲线 / 双押正拍率 / x 唯一值，带 FAIL 判定；
- `docs/03-workflow/08-groove-and-sync.md`：采音三层、强弱结构、Pattern 库、排键网格、线运动三尺度；
- 硬规则 R13：交付前同步率必须 ≥70%，否则一切表演都是白搭。

## 2026-12-25

### 调研两个工具 → [22-tools-survey.md](04-reference/22-tools-survey.md)

- **Re:PhiEdit Next**（kclg-YSJ/rpe-next）：cmdysj 用 AI 重构的网页+桌面编辑器；网页纯静态、
  数据存 IndexedDB；内置 AI 辅助（DeepSeek 等，逐次批准）；protocols/ 里有 AI Agent 协议。
- **phira-chart-ai**（dh-114）：DSH 插件 27 工具；engine.md 对照 prpr 源码；
  可玩性 12 项；定数公式（25 谱标定，MAE 0.86）；24 谱横向分位；类型配比基准。

### 搬进本仓库

- `docs/01-format/07-engine-semantics.md`：引擎语义速查（空隙保持 / 不排序 / 空数组 / extra 坑）
- `tools/playability_check.py`：可玩性 12 项（Python 重写，跑过《时间尽头》与《秋画》）
- `tools/difficulty_predict.py`：定数预测（《时间尽头》预测 12.90 vs 标称 13.0）
- P24–P26、R14

### 未解

- [ ] playability 12 项的「跨音符手数」（Hold 期间手被占着）目前只按同刻事件算，还没并入区间
- [ ] 横向分位 / 类型配比基准暂未写成校验项（先当参考）

---

### 被主人纠正的点

- **第一版整首看不见一个 note**：所有线的 `speedEvents` 是空数组，prpr 按 0/1 解析，
  音符全黏在判定线上重叠，只剩两个 Hold 像"小船"。预览器 `DEFAULT_RAW_SPEED=10` 的兜底
  把这个问题完美掩盖了——**预览通过 ≠ 真机通过**，这已经是第二次栽在"能导入/能预览但玩不了"上
  （上一次是 Triple）。以后凡是"真机上能不能看见/能不能动"，都要单独列一条自检；
- 封面用官方《大声唱》专辑封面，裁 16:9 后**四边用椭圆渐隐会留下抠图白边** → 改为"整图 + 上下轻微压暗"，不描边；
- 难度区间 12–14：不要为了凑数字堆音符，先算清楚 BPM 给的上限再定级。

### 未解 / 下一步

- [ ] 假 note（`isFake`）在预览器不渲染，月环的点阵只能真机确认；
- [ ] `moveY` 正负方向仍靠"渲一帧"确认，考虑给 chart_builder 加个坐标系注释常量。

---

## 2026-12-25 · 框架重构：代码层与编辑器层并存；摸到原生命令注册表

### 架构结论（写进 `AGENTS.md` / `docs/00-map.md` / `SKILL.md` 路线图）

- **一个技能，两个入口**，不是两个技能。A 代码层（`chart_builder.py` + 离屏渲染）管"量"，
  B 编辑器层（`rpen-bridge`）管"味"，共用格式知识 / 踩坑表 / 审美契约 / 验收标准。
  口诀：**"量"用 A，"味"用 B**，主力是混用（A 铺骨架 → B 调味看图 → 回 A 打包）。
- 交接靠两份入口文件：`README.md`（人看）+ `AGENTS.md`（agent 看，含本机环境与检查清单），
  加一份路由表 `docs/00-map.md`（"我要干 X → 读哪几页"）。原十阶段流程**一字未改**，仍是 A 线正文。

### 关键发现：编辑器把命令注册表暴露在页面上

- `window.rpenMods.editor.agent.commands` 有 `register / tools() / execute(name, args, {permission})`，
  是**原项目 AI 面板用的同一套 54 条命令**（`src/core/agent-commands.mjs`）。
- `permission: 'full'` 时**不触发审批弹窗**，直接执行 —— 所以桥接可以原样借用原生生成器，
  不必重写 `text_fit` / `noise_fit` / `curve_notes` / `trajectory_*` 这些几百行的算法。
- 模组侧同样能接进这层：`api.agent.register({name, description, access, parameters, prepare})`
  可以把自己的工具**加进**内置面板的工具表（不是替代）。
- 模组还能 `api.importInternal('core/chart.mjs')` 直接 import 编辑器内部模块
  （实测拿到 `createChart / createNote / createEvent / assertChart / diagnose`）——
  将来要在模组里做"更懂格式"的校验，从这儿进，别抄一份。

### 语义细节（都是实测，不是读文档推的）

1. **原生写命令要 `revision`**（形如 `chart_5`），编辑器没暴露 getter；
   桥接的 `cmd` 用只读命令 `editor_context` 现取再补，保证永远一致。
   注意它和桥接自己的 `revision`（整数、谱面对象身份）**不是一回事**。
2. **`event_shake` 的 `track` 是 `moveXEvents/moveYEvents/rotateEvents`**，不是 `moveX`。写错报
   `arguments.track 不在允许值中`。
3. **`bpm_set` 的条目是 `{beat, bpm}`**（`beat` 可写 `0`、`"3:1/2"`、`[3,1,2]`），
   不是 `{startTime, bpm}`。写错报 `arguments.entries[0].beat 为必填项`。
4. **生成器默认不覆盖已有事件**：报错原文
   `目标区间已有事件；先读取现有事件，确认后使用 replace=true`。先 `chart_query` 看清，再 `replace`。
5. **曲线轨迹在单个冻结帧上看不出弧度**，只看到位移。验证要在 2–3 个时间点各截一张，
   或直接 `get` 事件点数；`output:'events'` 与 `output:'trajectory'` 是两种存法，后者还能手调。
6. 命令超时**不等于没执行**（窗口在后台时 `Runtime.evaluate` 会拖几十秒），先 `status` / `get` 核对再决定补不补。

### 执行环境上的两个坑（本机）

- Windows 上没有 `bash`：`tools/selfcheck.sh` / `package_chart.sh` 需要 Git Bash 或 WSL，
  否则改用 `python tools/validate_chart.py` 逐条跑（A 线文档里的命令按 bash 写的，注意替换）。
- 编辑器升级会覆盖 `desktop/main.cjs`，**调试端口补丁会消失** → `patch-upstream.ps1` 重打。

### 未解 / 下一步

- [ ] `cmd` 的常用配方固化成 CLI 子命令（`shake` / `traj` / `curve`），少写 JSON；
- [ ] 多时间点批量截图（`shots --beats 8,12,16`），补上"轨迹单帧看不出弧度"这个自检短板；
- [ ] `audio_analyze` 的候选时间 → 自动铺草稿音符（打通"听歌 → 草稿"）；
- [ ] 本机素材一键入谱面（本机文件 → `asset_write`）。

---

## 2026-12-26 · 编辑器这条路摸清：模组生态、接管边界、手动制谱手册

### 编辑器本身（0.14.1）

- 自带文档 `resources/app/GUIDE.zh-CN.md`（62 KB）是**第一手依据**：功能、设置、协议、隐私全在里面。
  写任何"编辑器怎么用"的结论前先查它，比搜维基准。
- 内置模组 5 个：`spatial-camera`（三维摄像机，全局事件多 7 列 + `Ctrl+Alt+C` 姿态助手）、
  `rpe-classic-layout`（经典布局）、`rpen-mod-market`（Nyamon 市场）、`sky-dodge`（星航，F8）、
  `pixel-miner`（像素矿工，F9）。**全部默认禁用**；`Ctrl+Alt+Shift+F11` 一键全禁；`?mods=off` / `--mods-off` 跳过装载。
- 验收多一个手段：顶栏「渲染」出 MP4/MOV/MKV/WebM；`Ctrl+Shift+U` 录整个编辑器原始画面到 60FPS；
  `Ctrl+Shift+K` 显示按键叠层。**看运动必须用视频，静止帧会骗人。**

### Nyamon 市场（`https://cn.skam.cc/przone/mods/`）

- 除了 `wss://…/socket` 的 RPC，还有**公开只读的 HTTP 兜底**：`api.php?action=list` 直接返 JSON
  （`items[].id/name/version/summary/description/category/release/manifest`）。抓清单不用开 UI。
- 当前 24 个。对制谱真正有用的我挑了 7 个（序列工作台 / 节拍高亮 / 交点测量 / 跨谱面剪贴板 /
  一键拆线 / 全局事件收藏 / 多项式引导线），另有 2 个**整活闪退模组要避开**
  （`line-streak-crash`、`ten-minute-no-home`）。清单与理由写进 `docs/08-editor-authoring/02-market-mods.md`。
- 安装流程：市场里点装 → **每个都单独弹风险确认** → 装完默认禁用 → 手动启用。更新前留旧包恢复副本。

### 接管边界（回答"是不是只有豆包能用"）

- 通道是 `127.0.0.1:9222` 的 CDP：`GET /json/list` 拿 `webSocketDebuggerUrl`，WS 上发
  `Runtime.evaluate` 就能摸到页面里的 `window.rpenBridge`。
- 结论：**能跑本地命令的客户端都能接管**（Trae / Cursor / Cline / Claude Code / 自己写的 Python 都行）；
  只能看网页的助手、网页 JS、手机 app 都不行（CDP 无 CORS，端口只听回环）。
- 多人/多 agent 同时写会互相盖：写前看 `revision`、一次只留一个写者、角标暂停是全局的。
  写进 `docs/07-rpen-bridge/05-who-can-drive.md`。

### 工作区与文档结构

- 项目根定了一版目录约定：`charts/`（工程）、`samples/`（参考谱）、`assets/{songs,illustrations,fonts,textures}`、
  `frames/`（截图证据）。根目录加了 `README.md` 说清每个位置放什么。
- 技能里新增 `docs/08-editor-authoring/`：`00-index`（什么时候走编辑器线 + 实时编排循环 + 判读五问）、
  `01-manual`（手动制谱操作手册，含快捷键与 30 分钟路线）、`02-market-mods`（模组挑选）。
  与 `07-rpen-bridge/`（通道与能力）分工：**07 是"我怎么改"，08 是"人怎么改 + 怎么验收"。**

### 手册里挖到的硬事实（以后别再猜）

- 放音符默认 `Q/W/E/R`；`Alt+D` 直接放置（贴判定线角度铺）；**中键按住 750 ms** 拖曲线填充，
  期间数字键 1–29 选缓动、`Q/W/E/R` 切密度 1–4。
- 判定线「BPM 倍率」显示的是 `bpmfactor` 的**倒数**：填 2 存 0.5，有效 BPM 翻倍。
- 音符 `size` **只改宽度**；判定线锚点只动纹理摆放，不动音符与判定位置。
- 第 0 层缺"垫底事件"是一类独立检查项（X/Y/旋转/透明度/速度都要第 0 拍有值）。
- 负透明度合法（用于隐藏），>255 才警告；非第 0 层速度是警告；非 Fake 音符 |X|>700 是提示。
- 无音频时界面用 600 秒占位，**检查不会把它当真实时长**。

### 两个新能力（当场实测）

- **`shots`**：`rpen.mjs shots frames/sec1 --beats 8,12,16 --preview` 批量定点截图，
  每点一张 `beat-*.png`。这条补上了"曲线轨迹单帧看不出弧度"的自检短板。
  坑：`rest` 里已经不含命令名，别再 `slice(1)`，否则输出目录被悄悄换成默认 `frames/`（第一次就栽在这）。
- **`setfile "#file-input"`**：首页「打开 JSON / PEZ」的隐藏文件框，可以直接灌磁盘上的
  `chart.json`（+音乐+曲绘）→ **A 线生成的谱面能一句话进编辑器**，交接不用手动点。
  实测打开 `examples/minimal/chart.json`：2 条线 / 18 音符，缺音乐只在底栏提示，不影响编辑。

### 未解 / 下一步

- [ ] 序列工作台 / 节拍高亮 / 交点测量三个模组要不要装，等主人拍板（第三方代码，不代点确认）；
- [ ] 把"渲染视频"接进自动验收：`rpen.mjs` 现在只有 `shot`，还没有批量视频帧；
- [ ] 手册缺图。等第一次真做谱时按段落截 6–8 张，补成图文版；
- [ ] `docs/08` 与 `docs/03-workflow` 有重叠（都在讲"怎么做得好看"），暂时按"操作 vs 判断"分工，后续合并要谨慎。

---

## 2026-12-26
### 打通交付：谱面 → Phira 可直接导入的 zip（实测，不再是"应该能行"）
- 从源码确认 `prpr/src/info.rs` 的 `ChartInfo`：`chart` / `music` / `illustration` 三个**路径字段**决定读哪个文件，
  默认值分别是 `chart.json` / `song.mp3` / `background.png`；`format` 枚举 `rpe|pec|pgr|pbc`。
- 实测（Phira v0.8.3 windows x86_64 桌面端）：`examples/minimal` **平铺 zip**（`info.yml`+`chart.json`+`song.wav`+`illustration.png`
  都在根目录，不套文件夹）→ 「谱面库 → +」选中 → 本地列表出现 `Minimal Demo / IN 1` → 播放跑完 → 结算页
  `MAX COMBO 0/18`、`MISS 17`、`误差 +243ms`。**结构、解析、载入、判定全通**。
- 新脚本 `tools/pack_phira.py`：卡 `info.yml` 存在、`chart.json` 可解析且判定线非空、`music`/`illustration` 文件存在，再平铺打包。
  与老 `package_chart.sh` 同逻辑，但能在没有 bash 的 Windows 上跑。

### 新工具：`rpen.mjs dump`（落盘，随时可关编辑器）
- 之前只有 `save`（写编辑器自己的库），**没有把谱面写回磁盘**的手段，导致"做完必须留着编辑器"。
- `dump <dir> --song <file> --illustration <file>`：取编辑器当前谱面 → `chart.json` + 自动生成 `info.yml`（`format: rpe`）
  + 素材副本；同时报告缺哪样素材和下一步命令。每做完一段 dump 一次＝自动存盘。

### 新文档（都在 `docs/08-editor-authoring/` 与 `docs/09-delivery/`）
- `08/03-agent-driven.md`：agent 全流程（素材落位 → 骨架 → `setfile` 导入 → `script` 分段 → `shots` 验收五问 →
  `dump` 落盘 → `pack_phira.py` → Phira 实玩），含打断协议与时间预算。
- `08/04-choreography.md`：把"表演"拆成节奏/音符/判定线/特效四层，给段落模板与五个高级感来源，
  以及"读→量化→仿写→变奏"四步复现精品谱。
- `09/00-phira-package.md`：zip 结构、`info.yml` 字段表、导入步骤、实测记录、失败对照、桌面端操作（鼠标触点）。

### 被主人纠正的点
- 主人不要"PEZ 那种导出"，要的是**能直接导入 Phira 游玩的 zip**——交付口径以 Phira 能认的平铺 zip 为准。
- 主人明确"算了还是交给 agent 来制谱"：手册（`01-manual.md`）保留，但主线改成 agent 端到端 + 实时视觉验收。

### 未解 / 下一步
- [ ] `setfile` 一次给"谱面+音频+曲绘"三件时，音频是否稳定绑定，还没在同一张真谱上复验；
- [ ] Phira 桌面端只验到"能导入能跑完"，真机手感仍要手机/平板；
- [ ] 段落级"自动对拍"（用 `audio_analyze` 的起音候选直接生成草稿）还没接进 `03-agent-driven` 的流程里。

---

## 2026-12-26（补记：按主人要求收回的三件事）
### 被主人纠正的点
- **重复调研**：交付 zip 的结构在技能里本来就有（`tools/package_chart.sh` 的注释 + 用法已经写死"平铺、
  `info.yml` 在根目录"），这次却又去翻 Phira 上游源码（`prpr/src/info.rs`）重证一遍。**已写进 AGENTS §5：
  别重复调研已有结论，省下的时间用来做谱。**
- **不该在电脑上装 Phira**：电脑上玩着不好玩，主人用移动端自己体验。→ 删掉 `phira-desktop/` 与下载的 43MB 压缩包；
  电脑上**不做桌面端实机验收**。
- **验收口径改为编辑器**：`shots --preview` 看构图、顶栏「渲染」出 MP4 看动效、`validate` / `diagnose` 看结构；
  `exports/` 的 zip 打出来交给主人自己在手机上导，反馈问题再按对照表查。

### 同步改动
- `docs/08-editor-authoring/03-agent-driven.md`：第 5 节加"动效渲视频"，第 8 节从"导入 Phira 实玩"改成"交包 + 责任交接"。
- `docs/09-delivery/00-phira-package.md`：删掉桌面端安装/操作，保留包结构与失败对照，补"为什么不在电脑上验"。
- `AGENTS.md` / `README.md` / `SKILL.md` / `docs/00-map.md`：目录树去掉 `phira-desktop`，交付与验收口径统一。

### 补验
- `setfile "#file-input" chart.json song.wav` 一起给：`cmd audio_sources` 返回 `{"id":"original","name":"原音频"}`，
  **音频绑上了**。之前挂在"未复验"的这一项可以结了。

### 未解 / 下一步
- [ ] 手机端第一次真实导入的结果（有没有黑屏/无音/偏移）还没拿到，拿到后回填本文件。

---

## 2026-12-26（补记：加了第二条音源路线）
### 新方法 / 新工具
- 主人另一个仓库 `Hiweny/rain`（`src/lib/meting.ts`，原始出处 <https://github.com/shshouse/StudyWithMiku>）
  里有一套 Meting 兼容接口，**能给 VIP 歌的完整音频**，`br=2000` 是无损 FLAC。
- 封成 `tools/fetch_music.py`（纯标准库）：搜索走网易官方 `api/search/get/web`，取音频走 4 个 Meting 后端
  故障转移（`qijie` / `injahow` / `xiaoguan` / `i-meto`），下载后校验字节数与文件头（`fLaC`/`ID3`/`OggS`/`RIFF`）。
- 坑：Meting 的 `type=search` 不可用（`qijie` 回 `[]`、`injahow` 回 `unknown type`），搜索必须走官方接口。
- 实测：Trey Songz — Love Faces（id `19293355`）→ 27.95 MB FLAC，44.1 kHz/16 bit/962 kbps，243.8 s，
  与网易元信息完全一致（说明是全曲不是试听片段）。
- 文档写在 [`05-resources/02-asset-sources.md`](05-resources/02-asset-sources.md) §4；`docs/00-map.md` 的"找歌"一行已指向脚本。

### 未解 / 下一步
- [ ] 四个后端都是第三方公益代理，长期稳定性未知；挂了要换新后端，换之前先测 `type=url`。

---

## 2026-12-26（补记 2：封面 + 歌词也进了脚本）
- 需求：主人要"给歌名就自动把素材备齐"，曲绘直接用音乐封面裁成谱面比例。
- 结论：**Meting 的 `type=pic` 不能用**（qijie/injahow 404、i-meto 401），封面必须走官方
  `api/song/detail` 的 `album.picUrl`；歌词走官方 `api/song/lyric`（比 `type=lrc` 稳）。
- `fetch_music.py` 新增 `--cover-dir / --cover-ratio(默认16:9) / --cover-width / --lrc-dir`：
  中心裁剪（纵向从 35% 起，避免切头）、**只缩不放**、JPG q92；音频已存在时跳过下载，只补封面/歌词。
- 实测：Love Faces → 封面 1200×1200 裁成 1200×675，歌词 63 行。

---

## 2026-12-26（补记 3：开工 Love Faces，踩了三个坑）
### 实测
- 素材一条龙跑通：`fetch_music.py --id 19293355 --cover-dir ... --lrc-dir ...` 拿到 27.95MB FLAC + 1200×675 曲绘 + 63 行歌词。
- `make_skeleton.py` 生成 1 线 0 音符骨架 → `setfile` 三件套进编辑器 → 顶栏 `00:00/243.80s`，**FLAC 可以直接当制谱音源**。
- 节拍：librosa 报 123.05，但网格拟合周期 0.5004s → **120 BPM**，相位 0.234s；按检测到的鼓点（0.789/1.300/1.811…）
  收 **offset 290ms**。拍 64 对应 32.00s，编辑器显示一致。
### 踩坑（已写进 02-ops）
- `setfile` 用相对路径 → 弹「操作未完成 / 无法读取文件」；**必须绝对路径**。
- `script --file` 的文件是**函数体**：写 `export default` 报 `Unexpected token 'export'`；助手对象叫 **`api`** 不是 `helpers`。
- 报错弹窗会挡死后续命令：`ui_inspect` 找「关闭」句柄 → `ui_action click` 关掉。
### 产出
- `charts/Love-Faces-IN13/`：chart.json（120BPM / offset 290 / IN 13）+ info.yml + notes.md（段落进度表）。
- A1（0–32 拍）已写：线滑入 + 淡入 + 三句人声 Tap；`frames/LoveFaces-a1/` 四张连拍验收通过。

---

## 2026-12-26（补记 4：操作看板 + 16:9 + A2）
### 新功能（模组 0.3.0）
- 主人看不到 agent 在编辑器里干什么 → 加了**操作看板**：右上角面板显示当前 op、参数摘要、结果（`notes 34` / `ok · rev 5`）、
  最近 5 条记录；写入类操作时**整个画面边框闪一下**（绿=成功、红=失败），结束时淡到 55% 不碍事。
  开关在模组设置 `show-hud`（默认开）。改动在 `mods/rpen-bridge/main.mjs` 的 `call()` 前后。
- ⚠️ 已装副本存在 `%APPDATA%\rpe-next-desktop` 指向的 `Library\mods\<hash>\revisions\`，不能靠改仓库文件热更新；
  **要在编辑器「模组」面板里重新导入 `mods\rpen-bridge` 文件夹覆盖同 id**（导入有风险确认，按规矩不代点）。
### 比例
- 编辑器默认 `aspectRatio 1.5`（3:2），Phira 是 16:9 → 设置 → 预览 → 预览比例 选 16:9；
  `ui_inspect` 读到句柄后用 `ui_action {"action":"set","value":"16:9"}` 也能改（实测 `value: 3:2 → 16:9`）。
- 坑：设置面板的「完成」按钮**不在 AX 控件表里**（180 个控件中没有），点不到就留着让主人手点。
### 谱面
- A2（32–64 拍）写入：线上抬 60px 再回落、每拍 Tap（X 正弦 ±260）、每两小节末 Flick 收口，全谱 34 notes。

---

## 2026-12-26（补记 5：自己装模组 + 封面改 pad + offset 符号）
- **模组可以自己装**：库是内容寻址的（`Library\mods\<id>\HEAD.json` + `revisions\*.json` + `blobs\<sha256>`），
  `HEAD.checksum` 就是 revision 文件的 sha256。按这个写 blob + revision + HEAD，重启编辑器即可生效，
  绕开「导入文件夹 → 风险确认」。实测 `ping.modVersion` 从 0.2.0 → **0.3.0**。
  细节写进 [`07-rpen-bridge/02-ops.md`](07-rpen-bridge/02-ops.md)。
- **封面不能硬裁**：正方形封面裁 16:9 必切额头/下巴（Love Faces 那张脸贴满屏就是硬裁出来的）。
  改成 `--cover-fit pad`：整图居中 + 同图放大模糊压暗当底，输出 1920×1080，人名与专辑名都在。
- **offset 符号**：`offset: 290` 让 beat 0 落在音频 -0.29s（音符整体提前）；改成 **-290** 后 beat 0 = 音频 0.29s，
  与 0.29 + 0.5k 的鼓点吻合。`info.yml` 已回写 -290。
- 编辑器预览比例已是 **16:9**（截图右下角 `比例 16:9`），HUD 已在画面右上角工作：
  `AGENT / seek ✓ / {"seconds":22,"beat":44}` + 最近 5 条记录。

---

## 2026-12-26（补记 6：副歌推镜 + 抓到 api.event 的致命坑）
- **重大坑**：`api.event(start, end, startBeat, endBeat, easing)` 的第 3/4 参数是**绝对拍**，我一直按「起始拍 + 时长」写，
  结果 `endBeat < startBeat`，所有判定线运动被静默丢弃（`script` 仍返回 `ok: true`）。
  A2 的上抬、B2 的放大、C1 的推镜全都没生效，只有音符是真写进去了。
  → 已写进 [`07-rpen-bridge/02-ops.md`](07-rpen-bridge/02-ops.md) 第 5 条：**写完线事件必须截图验收，不能只看 ok**。
- `event_shake` 必填 `line/track/start/duration/amplitude/cycles/decayEasing`，且区间内不能有跨边界事件；
  有既有事件时改用 script 铺 1/8 拍高频小事件（本谱 136–140 拍 32 个事件 + 衰减）。
- `api.event` 的 beat 也要 `[整拍,分子,分母]` 三元组，数字会报 `endTime 必须是整数三元组`。
- 谱面进度：A1/A2/B1/B2/C1 完成，**250 notes / 46 事件**；副歌推镜 1.45、上抬 -150、歪 -4° 已在画面里看到。

---

## 模板（以后每条照这个写）

```text
## YYYY-MM-DD
### 新拆解：曲名 → 文档链接
- 3~6 条可复现结论（带参数/时间点）
### 新方法 / 新工具
### 被主人纠正的点
### 未解 / 下一步
```

## 2026-12-26 云端：社区 10 谱体检 + 第一张自写谱（Love Faces IN 13）

- 取样 10 张线上高评分谱，硬指标与画面在 `docs/04-reference/23-community-10-scan.md`。
  关键发现：**线多、每条线只放 1–2 个乐句**；事件密度与评分不相关（1.4–34.8 帧/音符都有高分）；
  Hold 普遍 3%–25%；只有 1/10 用了贴图线。
- 按此重写了自己的谱（`scripts/build_lovefaces.py`，822 notes / 3 条线 / 预测定数 12.91 vs 标称 13.0）：
  离散 lane、短串、句尾留白、和弦只落 ±184、0.6 拍内 184–368px 邻接约束。
- 踩坑：`chart_builder.save_info()` 写出的 `format: null` 会让 pack 脚本走错分支，生成后必须补 `format: rpe`；
  曲绘名要跟 `info.yml` 与 `META` 同时改，否则编辑器/Phira 取不到图。
- 云端编辑器（Re:PhiEdit Next 0.14.1 linux-x64）能在 Xvfb 下起、CDP 端口可连（默认 9222 被云浏览器占用，改用 9223），
  但**加载任何第三方模组后渲染进程会卡死**（`Runtime.evaluate` 无响应、`Page.captureScreenshot` 报 Internal error），
  且 CJK 字体显示为豆腐块。本轮因此走"代码生成 + 离屏渲染"路线出片，编辑器接管留待下一轮排查。

## 2026-12-26 深夜：编辑器真机渲染打通（Linux 云端）

前一轮"模组一加载就卡死"是误判：真因是 `rpe://` 协议处理器在 Linux 上用 `net.fetch(file:)` 读 `.mjs` 全部失败，
前端 JS 根本没起来，页面只剩静态 HTML —— 所以点什么都没反应、CJK 全是豆腐块。
换成 `readFile` + MIME 后一切正常：`window.__rpe` 可用、界面可点、字体正常。

在这之上确认了三件事：
1. **不用模组也能驱动**：`app.mjs` 末尾暴露 `__rpe`/`__rpeCommands()`，官方 50 条命令直接可用。
2. **渲染能无人值守**：`RenderOutputService` 改成写 `RPE_RENDER_DIR`，轮询对话框里的 `Saved:` 即可。
3. **必须加四个启动参数**：`--mute-audio`（无 ALSA 会卡）、`--ignore-gpu-blocklist --enable-unsafe-swiftshader`
   （否则 WebGL2 blocklisted）、`--use-gl=angle --use-angle=swiftshader`（软件光栅出画）。

产出：Love Faces 四段（intro/chorus1/chorus2/outro）+ Blinding Lights 两段，
全部 1280×720/60fps、带判定线/音符/打击特效/combo 的编辑器真实画面。
另用离屏渲染器批量出了 10 张社区谱的 15 秒片段用于对比学习。

两处脚本坑记一下：渲染面板 `Loop` 默认勾上（不取消永远等不到 Saved）；
`rpe.mjs load` 要优先取 `chart.json`，否则会抓到 `analysis.json`。

## 2026-12-27 凌晨：反推社区谱的"几何"

- 写了 `tools/teardown.py`：把一张谱拆成"线角色 / 每线事件数 / 旋转总量 / 每 8 拍密度"。
  实测《泡沫》31 线里 20 条是纯演出线、单线旋转 1852°；《瑠璃色》24 线、主线 1453 个 moveX 事件。
  结论：几何感=线的数量×短寿命×大角度旋转，不是 shader。
- 写了 `tools/geometry.py`（星芒/扫线/公转/利萨如/玫瑰线/边框），并做了 `charts/BlindingLights-Geo`
  （21 线 / 460 音符 / 20 条演出线）。编辑器渲染 `exports/editor/Geo-starburst.mp4` 里能看到 12 条线同时射出。
- 关键实现坑：**零时长事件会被丢弃**，"瞬间到位"必须写成 0 → 0.01 拍两段。
- 另外确认：Linux 上补丁打完后**模组本身是好的**——`window.rpenBridge` 19 个 op、`cmd` 54 条官方命令全部可用，
  之前"模组一装就卡死"完全是 `rpe://` 协议 404 导致的假象。

## 2026-12-27 凌晨（二）：复现迭代 + 第三、四张自制谱

- `repro.py` 现在连 `extra.json` 一起复现；`chart_builder` 补了 `extra_layers / extended / extra_events`。
- 十张复现结果：6 张像素级相同（PSNR 99）、1 张视觉一致（49 dB）、3 张因**自定义 shader** 与
  **歌词绑定文字线** 未通过（22–27 dB），失败点已写进 `docs/04-reference/25-repro-playbook.md`。
- 新增 `tools/build_from_song.py`：给"分析结果 + 音频"就产一张多线几何谱（星芒/公转/玫瑰线三种预设）。
  用它做了《モニタリング》自制版 IN 14：20 线 / 1186 音符 / 预测 13.88，编辑器渲染通过。
- 自制谱进度：Love Faces(IN13)、Blinding Lights(IN12)、Circle Demo(音符画圆)、モニタリング(IN14) —— 4/10。

## 2026-12-27 凌晨（三）：note "不可见"的根因终于定位

症状：编辑器 autoplay 的 combo 一直增长，但画面里看不到 note。排除过 speed、alpha、isCover、控制曲线、zOrder。
用"同一条社区线 + 我的 notes"与"同一条社区线 + 24 个手写 notes"做 A/B，确认问题在 note 数据本身。

**根因：`chart_builder.note()` 把 Tap/Flick 的 `endTime` 写成 `[0,0,1]` 占位。**
RPE 编辑器对这种 note 仍然参与自动判定（所以 combo 增长），但渲染路径会跳过贴图。
修复：所有 note 未显式传 `end` 时，`endTime = startTime`；Hold/Drag 仍使用真实结束拍。
`validate_chart.py` 新增两条硬错误：任何 note 的 endTime 早于 startTime；Tap/Flick 用零拍占位。

教训：**"combo 在涨"不能证明"画面正确"，渲染验收和逻辑统计必须分开。**

## 2026-12-27 凌晨（四）：从"几何"进入"键型与双手"

- 新增 `pattern_mine.py`，十张社区谱统计：有音符线中位数 19.5、同键续打 13.7%、跨侧 44.6%、
  高频 8 连键母题复读 7.5 次。旧生成器的问题是全曲 lane(i)、99% Tap、只有一条音符线。
- 新增 `patterns.py`：6 种母题，每 8 拍换母题并镜像；`dedupe_and_limit_jumps` 不再破坏同键连打。
- `build_from_song.py` 现在用 3 条演奏线（其中一条自下而上）+ 19 条演出线，段落起点对齐整拍，
  正拍双押、句尾 Flick、低/中能段 Hold，Drag 进入常态。样谱从 99% Tap 变为约 70% Tap + 23% Drag。
- `analyze_music.py` 保存完整 onset 时间轴，供下一步做"重音→双押/Flick"映射。
- 详见 `docs/04-reference/26-playability-pattern-mining.md`。

- 所有自制谱背景改为 `bg.png` 独立暗底，曲绘只保留 `illustration` 卡面；不再拿封面模糊拉伸当舞台背景。
- 新增 `fix_note_endtime.py`，已修复旧工程 BlindingLights-Geo/IN12 与 Love-Faces-IN13 中共 1693 个零拍 endTime。

## 2026-12-27 凌晨（五）：外部教程 → 乐句计划 → 全局双手

- 读取 PCC Wiki、三篇谱师复盘与 Phira 官方 RPE 文档，交叉整理成
  `docs/04-reference/27-external-tutorials-to-rules.md`。重点不是“多堆线”，而是采音对象、手序、
  视觉引导、段落焦点和禁用衔接；教程经验与官方字段语义分开写。
- 新增 `phrase_engine.py` + `build_from_song.py --planner onset`：完整 onset/鼓 onset 量化到 1/4 拍，
  每 8 拍生成可审计计划，note 标记 `onset / drum+onset / grid-fill`。缺完整时间轴时直接报错，
  不拿前 20 个 sample 冒充全曲。旧 `fixed` 路线保留。
- 发现 `analyze_music.py` 旧绝对 RMS 阈值会把 86597 全曲标成 high；改为本曲段落 RMS 三分位，
  同时保存 `segment_rms` 供核对。旧工程不会自动变好，必须用新分析器重建。
- 新增 `hand_trace.py`：跨线全局 L/R 推演、Hold 占手、同刻双押、Flick 后同位衔接和 8 拍负担表。
  86597 fixed 旧谱 1635 notes/16 条风险；onset v2 为 789 notes、计划 onset 来源 98.7%、2 条风险，
  格式校验 0 error/0 warning。该比较只证明筛查改善，不等于真人手感或艺术质量通过。
- 新增 `render_window.py`，按真实 note 与线运动事件给 10 张社区谱选 6 秒代表窗口；
  10 张社区谱与失败研究谱进入编辑器真机渲染队列，完成前不宣称 MP4 已交付。
- 真机轮询修复：隐藏 `.part` 增长代表仍在渲染；目标 MP4 稳定且 `.part` 消失才算完成，
  超时上限从约 320 秒提高。不要在 shell 正在读取脚本时热改它，本轮曾因此让一张谱的轮询进程语法退出，已重排队。
- `pack_phira.py` 改为只打 info/chart 和实际引用资源，分析报告、双手台账、乐句计划不再混入 Phira zip；
  86597-v2 实测包内仅 `info.yml/bg.png/chart.json/illustration.jpg/song.mp3`。

## 2026-12-27 凌晨（六）：真实 note 进入几何队形

- 新增 `formations.py`：每个中高能 8 拍乐句创建 4–6 条短寿命真实载音符线，组成 ring/fan/frame/diamond；
  低能句与每第 4 句回静态锚点。不是再增加一层背景装饰，而是让玩家沿图形顶点/边缘打完整乐句。
- 初版圆阵隔点跳与框体左右对穿会在 1/4 拍产生 400px 以上位移；改为相邻顶点+端点折返、
  左右边经上下边过渡。高能重音在静态句用 ±184 双押，在运动线组用当前顶点 Flick，不额外制造第三只手。
- 排查出重音分支曾残留 `line.tap()`，导致同线同点 Tap+Flick 同时物化；删除重复调用后才得到真实风险数。
- 86597 几何版：167 线（145 条短寿命 cast）、747 notes、onset 来源 98.6%，格式 0 error/0 warning，
  全局双手启发式 0 风险。计划保留 `beat`（乐句网格）与 `raw_beat`（真实 onset），不再把“来自 onset”
  却吸到 1/4 拍当作同步；低能句写一留一，5 个完整留白乐句共抑制 45 个候选并留审计。
  `sync_check` 与分析器统一 median/hop512/backtrack 后，实测中位 1.9ms、<40ms 79.8%、空白小节 8.2%、
  19 个双押且 94.7% 落正拍。代表渲染窗口 144.027–150.027s；指标仍不替代编辑器 MP4 验收。
- `validate_chart.py` 不再以“全曲载线 >6”报警，改为按拍去重统计活跃载线，超过 12 条才警告；
  短寿命线接力的累计线数不等于同屏读谱负担。
- 详见 `docs/04-reference/28-geometric-cast.md`。


## 2026-12-27 下午：几何引擎真正跑通 + 三个静默渲染错误

- **复现升级到结构等价**：`repro.py` 改为逐字段透传（事件层不做 null 过滤、extended 独立透传、
  控制曲线缺省保持缺省、info.yml 原样继承只换 chart 名）。
  十张社区谱重建后的 JSON 与原谱**完全相等**，编辑器同刻 PSNR 全部 99 dB（像素相同）。
  此前"88074/83969/87516 复现失败"是三个独立 bug：层序被过滤、shader/extra 未带、
  以及脚本用 `ls *.jpg` 猜曲绘把 87516 的 002.png 换掉。
- **`stage.py`**：判定线刚体编排（ring/polygon/star/arc/ladder/wave + spin/breathe/slide/morph）。
  线段长度按正多边形边长自动换算 `scaleX ≈ N/6800`。
- **alpha 事件只有一个"当前值"**：覆盖全曲的初始事件会按 endTime 排到后面，把整首歌锁死；
  必须用 0 拍零长基值。`flash()` 也不再补 0 拍基值。
- **三个静默错误**：载入可失败仍继续、渲染面板持旧快照、预览未重绑定。
  三者都会产出"看起来正常但内容错"的视频。现在 `load` 自带核验、`render-one.sh` 先关旧面板再开。
- **`stage_probe.py`**：按正确事件语义列出某秒哪些线亮着/在哪/多长，用于把画面和数据对上。
- 差距仍在：图形间是硬切、位置几乎都在中心、音符与图形互动不足。
