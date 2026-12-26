# 几何演出工具箱（从社区谱反推出的积木）

来源：对 `samples/88254`《泡沫》与 `samples/78646`《瑠璃色》的逐线解剖（`python3 tools/teardown.py <dir>`）。
结论先说：**社区谱的"几何感"不是特效，是判定线的数量和寿命**。

## 一、硬数据（teardown 实测）

| 谱 | 线数 | 音符 | 有音符的线 | 纯演出线 | 单线旋转总量 | 主演奏线事件 |
|---|---|---|---|---|---|---|
| 泡沫 PL Lv.13 | 31 | 255 | 9 | 20 | 最高 1852° | moveX 87 / moveY 137 |
| 瑠璃色 IN Lv.17 | 24 | 1750 | 22 | 2 | 最高 3765° | moveX 1453 / moveY 1115 |

读法：

- **一条线只活一小段**。泡沫里 20 条线一个音符都没有，只在 4–8 拍内旋转 90°/180° 然后 alpha 归零消失。
- **旋转是主要语言**：`rotateAbsSum` 动辄上千度，说明线在不停转（半圈、整圈、来回摆）。
- **主演奏线一直在动**：瑠璃色主线 1453 个 moveX 事件，等于"每一拍都在改位置"。
- **瞬时出现**靠 `speedEvents = 10000`（下一拍立刻 0 冻结），不是靠 alpha 淡入。

## 二、积木清单（`tools/geometry.py`）

| 函数 | 做什么 | 用在哪 |
|---|---|---|
| `spawn(line, beat)` | `speed 10000 → 0`，线瞬间到位 | 所有演出线的第一步 |
| `park(line, x, y, deg, beat)` | 摆到指定位置与角度 | 贴边做边框、定点构图 |
| `ray(line, beat, deg, duration, alpha, spin)` | 一条光线：瞬间转到 deg、亮起、淡出并自转 | 星芒、扫光 |
| `sweep(line, a, b, deg0, deg1)` | 整段从 deg0 扫到 deg1 | 长音段落的扫线 |
| `spin(line, a, b, turns)` | 持续旋转 turns 圈 | 副歌旋转线 |
| `pulse(line, a, b, period, peak)` | 按拍呼吸闪白 | 边框、底色 |
| `orbit(line, a, b, cx, cy, r, turns)` | 圆/椭圆公转（折线采样） | 环绕构图 |
| `lissajous(line, ...)` | 利萨如曲线 | 预副歌"图形" |
| `rose(line, ..., petals)` | 玫瑰线 | 尾声花瓣 |
| `starburst(lines, start, beats)` | 12 条线同时射出的星芒 | 副歌重拍 |
| `build_frame(lines, ...)` | 四条线摆成菱形边框 | 舞台框架 |

关键实现细节（踩过）：**零时长事件会被编辑器丢掉**；Tap/Flick 的 `endTime` 也绝不能写 `[0,0,1]` 占位（会只计数不渲染），旧谱用 `tools/fix_note_endtime.py <dir> --write` 修复。，所有"瞬间到位"都要写成 `0 → 0.01 拍` 的两段事件，
再在 `+0.01` 处接正戏；`ray()` 里就是这么写的。

## 三、怎么用（一个副歌的例子）

```python
rays = [chart.add_line(f"Ray{i:02d}", group=chart.add_group("Rays")) for i in range(12)]
for line in rays:
    geo.spawn(line, 0)
    line.alpha([event(0, 0.01, 0, 0)])
geo.starburst(rays, 89, [89, 93, 97, 101], duration=0.45, alpha=170)
```

成品：`charts/BlindingLights-Geo`（21 线 / 460 音符 / 20 条纯演出线），
编辑器渲染片段 `exports/editor/Geo-starburst.mp4` 里能直接看到 12 条线从中心射出的星芒。

## 四、验收方式

1. `python3 tools/teardown.py <工程>` → 看「纯演出线数量 / 单线旋转总量 / 每 8 拍事件密度」是否达到社区量级
   （参考：纯演出线 ≥ 8、旋转总量 ≥ 800°、事件最密区间 ≥ 200/8拍）。
2. 编辑器里 `seek` 到副歌重拍出单帧 —— 画面里应当出现明确的图形（星芒/菱形/花瓣），
   而不是"几条线在飘"。这一步不能靠代码判断，必须看图。
3. `render-one.sh` 出 6 秒片段，逐帧确认图形出现→消失的节奏与鼓点对齐。

## 五、还没做到的

- 社区谱常用"线 + 音符联动"：音符本身就是图形的一部分（例如音符沿旋转线排成螺旋）。
  这需要按线的实时角度算音符 X，`geometry.py` 目前只做线的运动，尚未做"音符贴着线走"的求解。
- 图片判定线（`Texture` 非 `line.png`）没纳入工具集，社区里有 287 条图片线的极端案例。
- 十张社区谱的逐张复现还在进行，本文只沉淀了第一批可复用积木。