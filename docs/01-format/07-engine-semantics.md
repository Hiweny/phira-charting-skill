# 07 · 引擎语义速查（prpr / Phira 源码核对版）

> 整理自 **dh-114/phira-chart-ai** 的 `docs/engine.md`（其逐条标注了 prpr 源码位置）。
> 这一页只放「写谱时真的会踩、又最容易记反」的硬事实；写校验器/生成器前先读它。

## 1. 坐标与时间

| 项 | 值 |
|---|---|
| 画布 | 1350 × 900，`x∈[-675, 675]`，`y∈[-450, 450]`，原点中心，**+y 向上** |
| 时间 | `[a,b,c]` = a + b/c 拍；**c=0 → NaN → panic** |
| 屏幕映射 | `X=(x+675)/1350*W`，`Y=(450-y)/900*H` |
| 旋转 | RPE 旋转值 `R` → 引擎用 `-R`；竖直线 = `±90` |

## 2. 事件求值（最容易搞反）

- 每个事件生成两个关键帧：`(startTime, start, 缓动)` 与 `(endTime, end, tween 0)`；
  **tween 0 是阶跃**。
- **事件之间的空隙「保持」上一事件的结束值，绝不插值。**
- 多层事件：`chain` 后**逐层相加**，不是覆盖。
- **关键帧不排序**：数组顺序 = 时间顺序。写入必须按 `startTime` 升序，
  不要写「撑到 9999999」的兜底事件挡在中间。
  - 唯一例外：**`speedEvents` 引擎会自己排序**；其它（alpha/moveX/moveY/rotate/color/incline/text）
    走通用 `parse_events`，**不排序**。
- **显式空数组 `"xxxEvents": []`** 是坑（`filter_map` 只丢「键不存在」的层）：
  1. 空数组前面有层带事件 → 对无关键帧的 `next` 直接 `unwrap()` → **闪退**；
  2. 空数组排在链首 → 首层无关键帧返回 `None`，后面各层事件被**静默丢弃**（不崩，画面全错）。
  唯一修法：**删键**。
- **零时长事件（startTime == endTime）** 很多实现会跳过 → 用它做「alpha 闸门」会失效。

## 3. 判定线渲染

- `Normal` 线（`Texture: "line.png"`）= 细线，厚度 `0.01` 世界单位（≈屏宽 0.5%），
  长度 `±lineLength`（默认 6，远超屏幕）。
- 线型只有：普通线 / 贴图 / 文字 / 粒子；**没有三角形图元**。
- 文字线：有 `textEvents` 时该线**不画线只画文字**；文字取「最后命中的事件」并**保持**
  （所以要用空串清屏）。
- 线透明度读事件层 `alphaEvents`；`alphaControl` 是另一套（**x 单位是秒**，不做拍→秒换算）。
- `incline`（倾斜）**不倾斜线**，只把音符横向位置按 `1 - sin(倾斜)×(base+yOffset)/360` 收缩。
- **`alpha < 0` 会连音符一起隐藏**（不是只藏线）。

## 4. 音符

| 项 | 值 |
|---|---|
| 类型 | 1 Tap / 2 Hold / 3 Flick / 4 Drag |
| 宽度 | `2 × 0.13175016 × 675` ≈ **177.86 RPE px**（屏宽 13.175%） |
| 下落 | `base = (音符 floor − 当前 floor) × 450 × speed`，沿**判定线局部 y**；线转音符跟着转 |
| 背面 | `above ≠ 1` → `scaling(1, -1)` → y 翻转、朝向 `-rot` |
| 淡出 | 判定后 `FADEOUT_TIME = 0.16s` 线性淡出 |
| 流速 | `SPEED_RATIO = 10/45/0.83175 ≈ 0.26717` 世界单位/秒/每 RPE speed |
| 出界 | 音符局部坐标 `positionX / 675`，**`|positionX| > 675` 即出界**；屏幕有效位置 = 线位移 + x·cos(旋转) |

## 5. 判定

| 项 | 值 |
|---|---|
| 窗口 | Perfect 0.08s / Good 0.16s / Bad 0.22s（Phira 另有 70ms Early offset） |
| 横向容差 | `X_DIFF_MAX ≈ 0.23625` 世界单位 → **±159.5 RPE px** |
| 判定维度 | **一维**：只比较触点与音符的 x；垂直方向无限 |
| `judge_area` | 是**容差倍数**（2 = 判定范围翻倍），不是几何尺寸 |
| 一次点击 | 只判给**closest 的一个**音符（不会双判；挤在一起会「判给错的」） |
| Drag | **不占手指**、点击事件不会判给它 → 只要触点经过就自动判定；统计「同刻手指数/撞键」必须排除 Drag |

## 6. `extra.json`（坑最多）

- 结构 `{ bpm, effects, videos }`。
- **`bpm` 的字段名是 `time`（Triple），不是 `startTime`**；写成 RPE 写法会让 serde 拒绝整个文件，
  客户端报 `Failed to parse extra` + `data did not match any variant of untagged enum BpmForm`。
  常量 BPM 直接写数字最省事。
- `ExtEffect = { start, end, shader, vars?, global? }`；`shader` 以 `/` 开头 → 读包内 glsl。
- `Variable = Float | Vec2 | Color`；**`vec4` 参数是 0–255 整数**（`[u8;4]`），写 0~1 浮点 → 解析失败。
- 关键帧字段 camelCase：`easingLeft? easingRight? easingType start end startTime endTime`；
  `startTime/endTime` 是拍三元组，用 **extra 自己的 bpm** 换算（与 chart.json 的 BPMList 无关）。
- 自定义 shader uniform 必须匹配 `uniform <type> <name>; // %默认值%`；`#version 100` + `precision mediump float;`。

## 7. 校验器该拦什么（对应 `tools/validate_chart.py` / `playability_check.py`）

1. `empty-event-array`（error）：第 2+ 层同键空数组 → 删键
2. `zero-duration-event`（warn）：alpha 闸门失效的常见原因
3. `unsorted-events`（warn）：乱序会让后面关键帧失效（speedEvents 除外）
4. `missing-asset`（error）
5. `numOfNotes` 不符（info 级，Phira 自己会数）
6. `hold-overlap`（warn）：同线两根 Hold 时间重叠且横向重叠
7. `hold-inner`（warn）：Hold 区间内同轨 Tap/Flick
8. 判定线 `alpha` 首帧不从 0s 开始 → 整首不透明
9. 音符出界 / 贴边 / 撞键 / 连打 / 大跳 / 多指超规格 → 见 `tools/playability_check.py` 的 12 项

## 来源

- dh-114/phira-chart-ai · `docs/engine.md`（GPL-3.0；此处为结论摘录与改写）
- prpr 源码位置：`parse/rpe.rs`、`parse/extra.rs`、`core/anim.rs`、`core/line.rs`、`core/note.rs`、`core/judge.rs`
