# ⭐ 踩坑清单（PITFALLS）

> 这一页是整个仓库最贵的部分——每一条都是真实报错换来的。
> **每次写谱前通读一遍，能省掉 90% 的导入失败。**

---

## 一、报错 → 病因 → 修法（精确对照表）

### P01 `invalid length 0, expected struct RPEEventLayer with 5 elements`

**病因**：`eventLayers` 里的层不是完整的 5 事件结构。
**修法**：每层必须同时写全 5 个数组，哪怕都是空数组。

```json
"eventLayers": [{
  "alphaEvents": [], "moveXEvents": [], "moveYEvents": [],
  "rotateEvents": [], "speedEvents": []
}]
```

---

### P02 `trailing characters at line 1 column 601`

**病因**：`chart.json` 不是**单个**合法 JSON。常见于：
- 文件末尾拼接了第二个对象
- 生成时先写了一个 header 再 append
- UTF-8 BOM

**修法**：

```bash
python3 -c "import json;json.load(open('chart.json',encoding='utf-8-sig'))"   # 先验证
```

生成端只调用一次 `json.dump`，且用 `open(..., 'w', encoding='utf-8')`（不要 `utf-8-sig`）。

---

### P03 `missing field endTime at line 1706 column 9`

**病因**：**Tap / Flick 没写 `endTime`**。很多人以为只有 Hold 需要。
**修法**：**所有 note 都写 `endTime`**；非 Hold 统一写 `[0, 0, 1]` 占位。

```json
{ "type": 1, "startTime": [4,0,1], "endTime": [0,0,1], "positionX": 0, ... }
```

> 这是本项目**复发次数最多**的错误。`tools/chart_builder.py` 的 `note()` 已强制补全。

---

### P04 `missing field positionX at line 1711 column 9`

**病因**：note 缺 `positionX`（以及同类必填的 `size` / `visibleTime` / `alpha` / `yOffset`）。
**修法**：只使用这份 11 字段白名单：

```
type, startTime, endTime, positionX, speed, above, isFake,
alpha, size, visibleTime, yOffset
```

多一个都可能出错（见 P08）。

---

### P05 `invalid type: floating point 0.5, expected u32`

**病因**：beat 三元组里出现小数，例如 `[14, 0, 0.5]`。
**修法**：转成分数。

```python
from fractions import Fraction
f = Fraction(0.5).limit_denominator(16)   # 1/2
[14, 0 + f.numerator, f.denominator]      # → [14, 1, 2]
```

更一般地：`beat + frac` → `[int(beat), frac_num, frac_den]`（时间 = 整拍 + 分子/分母）。
**永远不要**把 float 直接塞进三元组。

---

### P06 `invalid type: boolean false, expected u8`

**病因**：把 `isCover` 写成了 `false`。
**修法**：`isCover: 0` / `isCover: 1`（int）。

同类：
- `isGif`：**是 bool**，写 `true/false`（别反过来）
- `isFake`：int
- `noteUniformScale` / `holdPartialCover`（info.yml）：bool

> 记忆口诀：**JSON 里只有 `isGif` 是布尔**，其余 `is*` 全是整数。

---

### P07 `invalid type: string 'dangerous_maid_001', expected i32` / `invalid type: string 'maid', expected i32`

**病因**：`info.yml` 的 `id`、`uploader` 写成了字符串。
**修法**：

```yaml
id: 88001        # 不是 "88001"
uploader: 1233   # 不是 "maid"
```

> 注意 `chart.json → META.id` **是字符串**，两个文件规则不同，别混。

---

### P08 各种"多余字段 / 类型不符"

**病因**：把 RPE 编辑器内部字段（`tint`、`judgeArea` 等）原样抄进了 Phira 谱面。
**修法**：note 只保留 11 个白名单字段；判定线只保留 19 个规范字段。
拿不准时，**打开一张成功导入的谱，逐字段 diff**。

---

### P09 `mapping values are not allowed in this context at line 25 column 34`

**病因**：`info.yml` 字符串里有裸冒号（`:`），YAML 把它当键值分隔符。
**修法**：给字符串加引号。

```yaml
intro: '谱师: Maid'                  # ✅
tip: "Dangerous! The girl..."       # ✅
```

另外：YAML **不能用 Tab 缩进**。

---

### P10 `missing field start at line 35840 column 11`

**病因**：事件对象缺 `start`。多见于自己手写事件时只写了 `startTime`+`end`。
**修法**：事件 10 个字段一个不能少：

```
startTime, endTime, start, end, easingType,
easingLeft, easingRight, bezier, bezierPoints, linkgroup
```

---

### P11 `missing field bpm at line 1043 column 1`（导入成功，加载谱面失败）

**病因**：`BPMList` 的元素缺 `bpm`，或 `extra.json` 的 bpm 段格式错。
**修法**：

```json
"BPMList": [{ "bpm": 128.0, "startTime": [0,0,1] }]
```

> 这类错误只在**加载**阶段暴露，所以"导入成功"≠"能玩"。**必须验证到能进游戏。**

---

### P12 `extra.json` 的 `start` / `end` 写成了数字

**病因**：以为特效时间是秒数。
**修法**：`"start": [2,0,1]`、`"end": [4,0,1]`，beat 三元组。

---

### P13 时间全部挤在歌曲前 1/4：把"小节"当成了 beat

**症状**：161 秒的歌，所有 note 都落在前 40 秒；谱面后半段完全空白。

**病因**：把三元组的 `[0]` 当成了"小节号"，写成 `[小节, 小节内拍, 0]`。
RPE 的 `[0]` 实际是**第几拍（quarter beat）**，且**分母不能是 0**。

**错误写法**（Dangerous 初版）：
```json
"startTime": [9, 2, 0]     // 以为 = 第 9 小节第 2 拍
```

**正确写法**：
```json
"startTime": [38, 0, 1]    // 9*4 + 2 = 38 拍
```

**自检法**：`max(beat) * 60 / BPM` 应该约等于歌曲时长。差 4 倍就是踩了这个坑。

---

### P14 info.yml 有两套字段命名，别混用

Phira 同时接受：

- **RPE 格式（推荐）**：`name / music / illustration / chart / level / composer / charter / difficulty / id / uploader ...`
- **旧版 Phi 格式**：`Name / Song / Picture / Chart / Level / Composer / Charter`（只有 7 个字段，也能导入）

真实案例：`你总是盘旋在我脑海里面.zip` 用的是旧版大写格式，Phira 照样能导入。

**规则**：一套用到底。混着写（比如同时有 `name` 和 `Song`）容易解析成半空对象。

---

### P15 `invalid type: integer 56, expected tuple struct Triple at line 1 column 72816`

**症状**：连导入都过不去，报错只给一个 column，压缩后的 JSON 根本看不出是哪。

**病因**：某个 beat 字段被写成了**裸数字**。三个最常见来源：

1. 手写 `extended` 事件（`colorEvents` / `textEvents` / `scaleXEvents`）时，
   `endTime` 忘了包 `bt()`——例如 `{"startTime": bt(0), "endTime": 56}`；
2. 把"点列表" `[(0, v), (56, v)]` 直接当事件用，只转了 `startTime`；
3. `extra.json` 的 `effects[].start` / `end` 写成了秒数。

**为什么库帮不了你**：`chart_builder` 的 `event()` 会 `bt()`，但 `colorEvents` 这种字段
库里没有封装，手写 dict 时很容易漏。**库不是保险，校验器才是。**

**修法**：

```python
# ❌ 只转了 startTime
{"startTime": bt(b), "endTime": nb}          # nb = 56 → 报 Triple
# ✅ 两个都转
{"startTime": bt(b), "endTime": bt(nb)}
```

**定位**：直接跑

```bash
python3 tools/validate_chart.py <工程目录>
```

2026-11-23 起它会**递归扫描所有 `startTime` / `endTime` / `time`**，
非 `[int,int,int]` 一律报 error，并打印精确路径：

```
[ERROR] beat 三元组非法：chart/judgeLineList[0]/extended/colorEvents[1]/endTime = 56
```

---

### P16 文字显示成方块 / 豆腐块（能导入，但歌词全废）

**症状**：谱面能玩，但 textEvents 里的文字变成一排 □。

**病因**：客户端字体没有对应字形。Phira 仓库打包的 `bold.ttf` 只有 1411 个字形
（拉丁 88 / 汉字 1010 / **泰文 0**）。中文实测正常（另有字体来源），
但**泰文、阿拉伯文、emoji 这类"非拉丁非中日韩"文字风险极高**。

**修法**：
1. 先只做 1~2 句，真机看是否显示；
2. 不支持就降级：中文 + 英文，或原文改用罗马音转写；
3. 生僻汉字同样可能缺字，换常用字最省事。

详见 [`13-media-layers.md` §1.3.1](../04-reference/13-media-layers.md)。

---

### P17 Y 轴方向：**正值向上**（写反了表演线会跑到屏幕另一半）

**症状**：想让"扇面"在上半屏，写了 `moveY: -250`，渲染出来却跑到了下方。

**病因**：RPE / Phira 的判定线坐标是 **Y 向上为正**（与常见屏幕坐标相反）。
`moveY: +250` 才是往上。

**修法**：写表演位移前先用一帧验证方向——渲染 `--frame` 单帧，
或者记住这条：**负 Y = 下，正 Y = 上**。
`19-case-rain` 里的"瀑布"、`17-case-wuli` 的"沉底"都吃这个约定。

---

### P18 `preview_render.py` 不渲染 `isFake` 的 note

**症状**：照着《雾里》做了"speed=0 假 note 光环"，预览里只看到一条线的颜色变了，
点阵完全不见，以为技法失效。

**病因**：预览器跳过 `isFake: 1` 的 note（它本来就不参与判定，也不画）。

**修法**：
1. 假 note 的效果**只能真机验证**，或读 chart.json 确认字段写对了；
2. 想先在预览里看个大概，可以临时把 `isFake` 改 0 渲一帧，看完改回来
   —— 但别用改过的文件打包；
3. 别因为"预览看不到"就删掉技法，这是预览的盲区，不是谱的问题。

---

### P19 同一条线、同一时刻的重叠 note（`stream` 撞上装饰音）

**症状**：`validate_chart.py` 报 `存在 N 个完全重叠的 note（同时间/同位置/同类型）`。
本曲一次出现 12 个。

**病因**：连续音函数 `stream(b0, b1, step=0.5)` 按 0.5 拍铺满，
后面又写了"轮指"（`b0+20.5 + k*0.25`）或十六分 fill，
两套网格在 `x.25 / x.75` 处撞车。**重叠只在"位置也相同"时才报**，
所以偶尔漏检，真机上表现为"一个音符吃两次判定"或判定线抖动。

**修法**：
1. 装饰音要么**换一条线**（L1），要么**错开 0.25 拍**并确认不与下一格重合；
2. 写完之后扫一遍：

```python
seen = {}
for n in line['notes']:
    k = (round(ft(n['startTime']), 3), n['positionX'], n['type'])
    if k in seen: print('重叠', k)
    seen[k] = 1
```

3. 段落交界最容易撞：前一段的 `stream` 结束时间要**卡死在段落拍号上**
   （本曲 V2 末句 `stream(b0, b0+4)` 就是为了不越过 197.25）。

---

### P20 `info.yml` 是 27 个字段，且是 `chart` / `music` 不是 `song`

**症状**：`package_chart.sh` 一口气报 13 个 `缺少必需字段`。

**病因**：Phira 的 info.yml 比 RPE 版多一堆字段；`analyze/build` 时容易照抄
旧模板只写 8 个键。

**修法**：照 `examples/minimal/info.yml` 全量写：

```yaml
id / uploader / name / difficulty / level / charter / composer / illustrator
chart: chart.json          # ← 谱面文件名（不是 song）
format: null
music: song.mp3            # ← 音频文件名
illustration: illustration.jpg
unlockVideo: null / previewStart: 0.0 / previewEnd: null
aspectRatio: 1.7778 / backgroundDim: 0.55 / lineLength: 6.0
offset: 0.0 / tip / tags[] / intro
holdPartialCover / noteUniformScale / forceAspectRatio
useRpe170Speed: null / useAttachUiFix: true
```

`useAttachUiFix: true` 影响 note 贴附位置，别省。

---

### P21 有音符、但 `speedEvents` 是空数组 —— **整首歌一个 note 都看不见**

**症状**：导入成功、能玩，但屏幕上一个 note 都没有；只有个别 Hold 因为有时长，
在判定线附近露出小长方形（玩家会说"开头那两个东西是两个小船？"）。

**病因**：`eventLayers[0].speedEvents` 为空时，prpr 不会用 RPE 编辑器的默认 10，
而是按缺省值（0 或 1）解析 → 音符几乎不下落，
**全部黏在判定线上互相重叠成一个点**；Hold 因为 `endTime` 有长度，才显出形状。

**为什么预览和校验都没抓到**：`preview_render.py` 的 `SpeedField.DEFAULT_RAW_SPEED = 10`
是兜底——没有事件也按 10 画，所以预览一切正常。这是**预览器的盲区**。
（已在预览器加了 WARN，在 `validate_chart.py` 加为 ERROR。）

**修法**：
1. 所有承载**真音符**的线，显式写流速，哪怕只有一个点：

```python
L0.speed(C([(0, 8.6), (37.25, 8.8, 4), (105.25, 9.6, 4), (365.25, 10.8, 4)]))
```

2. 常规 8~12；演出线没有音符也建议写 `speed(C([(0, 8.0)]))`，避免解析缺省；
3. 交接前先扫一遍：

```python
for l in chart['judgeLineList']:
    n = sum(len(x.get('speedEvents') or []) for x in l['eventLayers'])
    real = any(not x['isFake'] for x in l['notes'])
    if real and n == 0: print('致命：', l['Name'])
```

4. `chart_builder.to_dict()` 现在会自动补 `speed=10` 并打 WARN，但**别依赖兜底**——
   兜底掩盖的设计意图（比如渐变加速）永远救不回来。

---

### P22 音符全部踩在拍子上，打起来却像打空气（同步率 < 70%）

**症状**：谱面能玩、看着整齐，但玩家说「没有节奏感」「手感飘」。

**病因**：**把「拍子」当成了「声音」**。BPM 网格只保证音符落在拍上，
不保证那一拍上有声音。按 0.5 拍均匀铺满，等于给音乐凭空加了一倍节拍。

量化的证据（同一套口径，`tools/sync_check.py`）：

| | 《时间尽头》IN13 | 按网格铺 |
|---|---|---|
| 音符到最近 onset 中位偏差 | 5.9 ms | 76.9 ms |
| <40 ms 比例 | 88.3% | 25.3% |

Phigros/Phira 的 Perfect 窗口是 ±80 ms —— 76.9 ms 意味着大部分人打下去时，
音乐里响的不是你这个音符对应的那个声音。

**修法**：
1. 先导出 onset（`librosa.onset.onset_detect`），**按声音放音符**，不按格子；
2. 三层采音：骨架（鼓→双押/Hold）、旋律（主唱/主奏→Tap）、装饰（镲/琶音→Drag）；
3. 交付前跑 `python3 tools/sync_check.py <工程目录> --bpm <BPM>`，**<40ms 必须 ≥70%**。

详见 [`08-groove-and-sync.md`](../03-workflow/08-groove-and-sync.md)。

---

### P23 双押全落在半拍 / 正拍没重音

**症状**：音符密度够了，但打起来像节拍器，没有「心跳」。

**病因**：循环生成音符时起点写成 `b0 + 0.5`，或者副旋律统一加在「非整数拍」上，
结果**双押 0% 在正拍**（本项目实测就是 0.0%）。

**修法**：
- 正拍（1/2/3/4）→ 双押、Hold 头、Flick；半拍 → 单 Tap；
- 双押两侧跨 400+ px（左右手各一边），别挨在一起；
- `sync_check.py` 会报「双押正拍率」，**≥55%** 才算有强弱结构。

---

### P24 事件之间是「保持」不是「插值」；关键帧不排序会错位

**来源**：prpr `parse/rpe.rs` / `core/anim.rs`（经 dh-114/phira-chart-ai 的 `engine.md` 核对）。

- 每个事件生成两个关键帧 `(startTime, start, 缓动)` 与 `(endTime, end, tween 0)`，
  **tween 0 是阶跃**；**事件之间的空隙保持上一事件的结束值，不会自动插值**。
  → 想让它动，必须把事件首尾相接写满。
- **关键帧数组不排序**：顺序 = 时间顺序。写入必须 `startTime` 升序；
  唯一例外是 `speedEvents`（引擎自己会排序）。
  → 手写 `colorEvents` / 自定义 extended 时格外小心；乱序不崩但值会算错。

---

### P25 空事件数组 `[]` 与零时长事件

- `"xxxEvents": []`（显式空数组）不会被跳过：
  - 前面有层带事件 → `unwrap()` **闪退**；
  - 排在链首 → 后面各层事件被**静默丢弃**（不崩，画面全错）。
  修法只有一条：**删键**。
- **零时长事件（startTime == endTime）** 很多实现会跳过 → 拿它做「alpha 闸门」会失效。

---

### P26 `extra.json` 的三个解析坑

1. `bpm` 是 `Single(f64) | List([{ time: Triple, bpm }])` —— 字段名是 **`time`**，
   不是 chart.json 的 `startTime`。写错 → 客户端报
   `Failed to parse extra` / `data did not match any variant of untagged enum BpmForm`，整谱加载失败。
   → 常量 BPM 直接写数字。
2. `vars` 里的 `vec4`（如 `vignette.color`）是 **0–255 整数**，写 0~1 浮点 → 解析失败。
3. 自定义 GLSL 的 uniform 必须写成 `uniform <type> <name>; // %默认值%`。

---

## 二、能导入但"没法玩"的问题

| 症状 | 病因 | 修法 |
|---|---|---|
| note 全黏在判定线上，没有下落 | 判定线静止 + 没有 `speedEvents`；或 `speed` 太小 | 给演奏线写 `speedEvents`（如 10 → 12），note `speed` 用 1.0 |
| note 全挤在屏幕中间 | `positionX` 全是 0 / 随机范围太小 | 用离散对称坐标 ±490/±368/±306/±184/±122/0 |
| 有些 note 看不见 | `alpha=0`、`alphaEvents` 把线透明了、`above` 方向反了、`isFake=1` | 检查 alpha 与线透明度 |
| 下落太慢，手感拖沓 | `speedEvents` 值过小（<5），或 `bpmfactor` 不对 | 常规流速 8~12；变速段 3~20 |
| 判定线表演全在中间 | `moveX/moveY` 振幅只有 ±50 | 用满 X∈[-675,675]、Y∈[-450,450] |
| 演出挡视线，看不清 note | 表演线 `zOrder` 压在演奏线上；alpha 太高 | 表演线 `zOrder` 调低、alpha 100~200 |
| 特效加了比不加还难看 | 全局特效长时间堆叠 | 单段 ≤2 个特效，参数默认 0，只在拍点推峰值 |
| 越到后面越偏 | `BPMList` 漏变速点 | 补齐所有 BPM 段 |
| 判定全 Miss / 音符一闪而过 | `visibleTime` 太小（有人误写成 0.5） | 常规 `999999.0` |
| 多层 alpha 叠出"全黑"或"过曝" | `eventLayers` 是**叠加**语义（对应 prpr 的 `AnimFloat::chain`），不是相乘 | 每层只写自己负责的通道；占位层不要写 `alphaEvents: [{start:0,end:0}]` 这种归零事件 |
| 判定线位置莫名其妙 +1px / alpha 变成 1 | `posControl` 里出现 `x: 9999999` 的"未设置"哨兵值 | 只有 `[{pos:1.0, x:9999999}]` 这种单点值是哨兵，要**跳过**，回落到默认值 |
| 自己写的渲染器把 Tap 画成"永远不消失" | 把 `endTime` 当真了 —— 很多谱给 Tap 写了很远的占位 `endTime` | Tap/Flick/Drag 的可见窗口用 `time + 0.06s`，只有 Hold 用 `endTime` |
| 导出后长条变成会消失的蓝色滑键 | **note type 映射搞错**：RPE 是 `1=Tap, 2=Hold, 3=Flick, 4=Drag`，PEC 的 `n1~n4` 是另一套 | 写图表/统计前先按 prpr 源码对齐映射；两类文件不能共用常量 |
| 音符密度莫名偏高 | 把 `isFake`（演出用假音符）算进了音符数 | 统计与难度评估都要排除 `isFake: 1` |
| 文字/光圈「写了但没反应」 | 线类型判定顺序固定：贴图线优先；`line.png` 上 paint 又优先于 text | 文字与光圈都必须 `Texture: "line.png"`，且**不能同线共存** |
| 打字机没出来，文字直接整段出现 | `textEvents` 的 `start` 写成了与 `end` 相同 | 打字机要把 `start` 置为空串 `""` |
| 文字"跑偏"、没法居中 | 客户端锚点恒为 (0.5, 0.5)，且没有 align 参数 | 用空格/换行在字符串里排版 |
| shader 只在 RPE 编辑器里有，播放器没有 | `effects` 写进了 chart.json，而 prpr 只读 extra.json | 两处都写（`Chart.save()` 已自动双写） |
| GIF 判定线不动 | `gifEvents` 是**播放进度 0~1**，不是速度；写了恒定值等于定格 | 用 `0 → 1` 让它播一遍 |
| 下落速度怎么调都没反应 | 忘了 `speedEvents` 默认值是 **10**（RPE 编辑器默认），`1.0` 是"很慢"不是"标准" | 演奏线显式写 `speedEvents`，常规 8~12 |
| 整条线连同音符全消失 | `alphaEvents` 是编辑器写的**空白占位**：所有关键帧都是 `start:0,end:0` | 这等价于"没设置过"，应视为不透明（见下节） |
| 贴图把音符盖住了 / 音符穿过判定线后还在飘 | 绘制顺序与 `isCover` 语义搞混 | `isCover: 1` = 音符到达判定线即被"遮住"（常规）；`0` = 允许画到线另一侧 |
| 贴图位置对了但大小离谱 | 图片按**像素尺寸 1:1** 映射到 1350×900 逻辑空间 | 用文件名里的 `xNNN` 约定控制原始尺寸（如 `Block.x800.png` = 800px） |

> `SPEED_RATIO = 10 / 45 / 0.83175 ≈ 0.2671`（来自 `prpr`），
> 所以"每 1 原始速度 = 每拍前进约 0.267 个屏幕半高"。

### 2.1 空白 alpha 占位（真实翻车点）

RPE 保存时，**没用到的通道常常写成 `{"startTime":[0,0,1],"endTime":[0,0,1],"start":0,"end":0}`**。
如果渲染器把它当成"alpha = 0"，那么：

- 判定线不可见（对）
- **挂在上面的所有 note 也不可见**（错，会以为谱面坏了）

实测案例：《enchanted love》287 条线里有 21 条是这种占位，
它们恰恰是"永远可见的舞台布景"。按 0 处理会让 590/700 个音符消失。

判定规则：

```python
def is_blank(events):
    return all(e.get("start", 0) == 0 and e.get("end", 0) == 0 for e in events)
# 全 0 → 视为"该通道未设置"，回落到默认值（alpha 默认 1.0）
```

注意：真正的"淡出到 0"一般会写成 `start:255, end:0`（非全 0），不会被误判。

### 2.2 isCover 与绘制顺序

`isCover` 不是布尔，是 **u8**（`0/1`），控制**音符越过判定线之后是否继续绘制**：

- `isCover: 1` → `show_below = false`，音符到达判定线即消失（常规手感）
- `isCover: 0` → 音符可以继续画到判定线另一侧（穿透感，长条穿越时用）

源码依据（prpr）：`show_below: rpe.is_cover != 1`，note 渲染时
`if !config.draw_below && base <= -1e-5 { return; }`。

**它不影响贴图与音符的先后**：Phira 把所有判定线画完后统一绘制音符缓冲，
所以贴图不会盖住 note。真正会"藏音符"的是线/音符自己的 alpha。

---

## 三、为什么会反复踩同一个坑

真实教训：**格式错误不是"知识不足"，是"流程缺失"**。

错误做法：
```
凭记忆写字段 → 打包 → 导入 → 报错 → 改一个 → 再导入 → 又报错 → ...
```

正确做法：
```
① 打开一张已验证可导入的谱作为"类型基准"
② 用 chart_builder 生成（字段由库保证）
③ 跑 validate_chart.py（静态检查）
④ 再打包导入
```

**核心心法**：*不要问"这个字段应该是什么类型"，去问"参考谱里它是多少、什么类型"。*

---

## 四、字段类型总表（打印出来贴墙）

| 位置 | 字段 | 类型 |
|---|---|---|
| info.yml | `id` / `uploader` | **int（社区下载的谱常为 null，合法）** |
| info.yml | `difficulty` / `offset` / `previewStart` | float |
| info.yml | `tags` | list[string] |
| chart.json | `META.id` / `META.level` / `META.name` | **string** |
| chart.json | `META.offset` | **int（毫秒）** |
| chart.json | `META.RPEVersion` | int |
| chart.json | 所有 `startTime` / `endTime` | **beat[3]，全整数** |
| chart.json | `note.positionX` | **number（int/float 都可）** |
| chart.json | `note.type` / `above` / `isFake` / `alpha` | int |
| chart.json | `note.speed` / `size` / `visibleTime` / `yOffset` | number |
| chart.json | `note.judgeArea` / `note.tint`（可选） | 真实谱面常见，Phira 接受 |
| chart.json | `line.Group` / `father` / `isCover` / `zOrder` / `numOfNotes` | **int** |
| chart.json | `line.isGif` | **bool** |
| chart.json | `line.anchor` | [float, float] |
| chart.json | `line.bpmfactor` | float |
| chart.json | `line.posControl` / `sizeControl` / `skewControl` / `yControl` | **array（不能是 {}）** |
| chart.json | `line.extended` | **object** |
| chart.json | `event.easingType` / `bezier` / `linkgroup` | int |
| chart.json | `event.easingLeft` / `easingRight` / `bezierPoints` | float |
| chart.json | `textEvent.start` / `end` | **string** |
| extra.json | `effect.start` / `effect.end` | **beat[3]** |
| extra.json | `effect.global` | bool |
| extra.json | `effect.vars` | object |

---

## 五、血泪教训（不是技术，是态度）

1. **"导入成功了"不等于完成**。要玩到、要手感对、要好看。
2. **不要生搬硬套参考谱**。学的是"为什么这么排"，不是把别人的 event 复制过来。
3. **先分析音乐再碰谱面**。没有音乐理解的谱面，音符再多也是噪音。
4. **一次只改一类东西**（时间 / 位置 / 演出 / 特效），否则出了问题无法定位。
5. **每改必验**。`validate_chart.py` 5 秒，比导入失败后重来 5 分钟便宜。
6. **保留版本**。`v1` `v2` `v3` 都留着，用户说"上一版更好"时能立刻回滚。
