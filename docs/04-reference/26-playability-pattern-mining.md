# 键型与手感：从"密度够"到"乐句成立"

`tools/pattern_mine.py` 用来把"手感"拆成可比较的指标：音符类型、同键续打、跳位幅度、跨侧频率、左右负载、8 连键母题复读次数。
它不是评分器；指标只负责把问题暴露出来，最终仍以编辑器画面和"这双手怎么打"为准。

## 十张社区谱的中位数（本仓库 samples）

| 指标 | 社区中位数 | 说明 |
|---|---:|---|
| 有音符的判定线 | **19.5 条** | 不是只有后台线多才叫多线；音符本身也分到很多线上 |
| 同键续打占相邻音符 | **13.7%** | 同键连打是正常手法，不应被"优化"掉 |
| 跨左右侧 | **44.6%** | 交互、换手、回位是主要手感来源 |
| 最高频 8 连键母题重复 | **7.5 次** | 母题要复用，但整段复读会变成机器感 |

音符类型也绝不是全 Tap。常见结构约为：Tap 55–65%、Drag 20–30%、Hold 8–15%、Flick 4–8%。

典型例子：

- `86597`：22 条有音符线，Drag 343/1116；同键续打 15.4%，跨侧 38.7%。
- `87917`：21 条有音符线；`[2,-2,-1,1,2,-2,-1,1]` 这类跨侧母题重复 12 次。
- `88258`：只有 2 条有音符线，但 Flick 199/972，靠划键和线运动制造变化。**线数不是唯一解。**

## 我之前的生成器错在哪

1. `lane(i)` 全曲循环，5 个键一楼梯走到底。
2. `smooth_jumps` 强迫 0.6 拍内所有相邻音符换键，把锚点和同键连打全部破坏。
3. 99% Tap；没有 Drag/Hold 的句读，也没有 Flick 的句尾重音。
4. 音符全在一条线上，20 条装饰线再漂亮也只是背景。
5. 段落起点是小数拍，导致"每 4 拍双押"在代码里写了却永远不触发。

## 现在的可复用做法

### 1. 母题库（`tools/patterns.py`）

- `stair`：上行后下行，适合清晰歌词句。
- `pingpong`：左右交互，适合副歌推进。
- `zigzag`：中-侧-中-反侧，轨迹明确。
- `anchor`：同侧重复再跳另一侧，形成重音。
- `breathe`：收拢/展开。
- `stream`：小幅连打，避免高密度时全屏乱跳。

每 **8 拍换母题**，隔一个乐句镜像。母题是"可辨认的句子"，不是随机数种子。

### 2. 演奏线与装饰线分开

`build_from_song.py` 目前有 3 条演奏线：

- Main：自上而下；
- PlayLeft：偏上、-8°；
- PlayRight：偏下、+8°，音符 `above=-1`，从下往上进入。

后台另有 12 条 Ray、4 条 Frame、2 条 Orbit、1 条 Curve。
下一步应继续提高"有音符线"的比例，让几何图形本身也参与下落与判定。

### 3. 只修真正不可玩的跳位

`dedupe_and_limit_jumps` 只限制 **0.5 拍内 >368px** 的大跳；不再禁止同键续打和 184px 小跳。

### 4. 段落网格

音符生成从 `math.ceil(start)` 开始，对齐整拍；高能段正拍双押、句尾 Flick、低/中能段 Hold 收句。

## 验收清单

```bash
python3 tools/pattern_mine.py charts/Own-xxx samples/86597
python3 tools/validate_chart.py charts/Own-xxx
python3 tools/playability_check.py charts/Own-xxx
python3 tools/difficulty_predict.py charts/Own-xxx
```

然后必须在编辑器看连续片段，回答：

1. 这 8 拍是什么母题？下 8 拍是重复、镜像、展开还是收束？
2. 玩家左右手分别在哪里？有没有无意义的大跳和撞手？
3. Drag/Hold 是否对应延音，Flick 是否落在重音？
4. 几何线是在强调节奏，还是与键型各演各的？
5. 看不清 note 时先查数据（尤其 Tap/Flick 的 `endTime`），不要用"combo 在涨"判断画面正确。

## 此前未解决（保留作 fixed 路线对照）

- 目前 3 条演奏线仍低于社区中位数；要有选择地增加，而不是一次性把音符撒到 20 条线。
- 当前分析器按"每条线内"统计跨侧，因此多线分工会影响指标解读；需要补一个全局双手时间轴。
- 音频 onset 尚未直接驱动每个音符，只使用 BPM/段落/能量；下一步把 onset 强度映射到双押、Flick 与 Drag。

## 2026-12-27 v2：乐句计划与全局双手时间轴

上述最后两项已经开始补齐，保留旧 `fixed` 路线，同时新增 `onset` 路线：

```bash
# 旧分析文件只有前 20 个 onset sample，不能拿来生成全曲；必须重跑。
python3 tools/analyze_music.py song.mp3 --bpm 143.55 -o analysis-v2.json
python3 tools/build_from_song.py --analysis analysis-v2.json --song song.mp3 \
  --name "Onset Study" --level "IN 14" --out Own-v2 --planner onset
python3 tools/hand_trace.py Own-v2 --out Own-v2/hands.md
```

- `phrase_engine.py` 把默认 onset 与鼓 onset 量化到 1/4 拍，记录来源和量化误差；每 8 拍有能量、母题、主载线、焦点与类型计划。
- 缺完整 `default_times/drum_times` 时直接报错，禁止拿 sample 假装全曲。
- `analyze_music.py` 的能量标签改为**本曲段落 RMS 三分位**；旧绝对阈值曾把 86597 全曲都标为 high。
- 86597 试验：旧 fixed 谱 1635 notes、双手风险 16 条；v2 为 789 notes、计划 onset 来源 98.7%、双手风险 2 条，格式校验 0 error / 0 warning。这里的“风险下降”只是启发式筛查，仍需真机视频与真人复核。
- `hand_trace.py` 已把跨线相邻、Hold 占手、同刻左右分工与 Flick 后同位衔接放进同一时间轴，不再只看单线。
- `render_window.py` 同时按真实 note 和线运动事件选 6 秒代表窗口，避免所有社区谱都机械地从 30 秒开始。

后续几何版已不再只有 3 条固定载线：145 条短寿命 cast 按乐句接力，真实 note 参与圆/扇/框/菱形。
当前 86597 最终结构版为 167 线、706 notes、100% 真实 onset 来源、0 error/0 warning、双手启发式 0 风险；
同步中位 1.1ms、<40ms 100%、空白小节 8.3%。十张研究谱同步 <40ms 为 99.0%–100%，beam DP 均可找到 0 风险路径。
具体队形、手序修正与验收边界见 [`28-geometric-cast.md`](28-geometric-cast.md)，社区/自制真机对照见
[`29-editor-video-observations.md`](29-editor-video-observations.md)。风险数不能代替连续视频与真人手感。
