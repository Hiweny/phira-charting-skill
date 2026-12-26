# 04 · 在编辑器里编排表演（怎么让谱"有味道"）

> 代码线管"量"，这篇管"味"。**同一个手法在两边都能做，但编辑器里能立刻看到结果**，
> 所以调演出、调手感一律在这里调。
> 命令参数查 [`../07-rpen-bridge/03-native-commands.md`](../07-rpen-bridge/03-native-commands.md)；
> 流程节奏查 [`03-agent-driven.md`](03-agent-driven.md)。

---

## 1. 先分清四层，别混着改

| 层 | 管什么 | 主要工具 | 改坏了什么感觉 |
|---|---|---|---|
| **节奏层** | BPM、offset、段落划分 | `bpm_set`、`audio_analyze`、`audio_taps` | 全谱错位，怎么调都别扭 |
| **音符层** | 落点、密度、手型 | `curve_notes`、`chart_generate`、`script` | 打起来不顺手，像在"点屏幕" |
| **判定线层** | 位置、旋转、透明度、缩放 | `trajectory_generate`、`event_shake`、`chart_patch` | 画面死板，没有"镜头" |
| **特效层** | 文字、噪域、贴图、shader | `text_fit`、`noise_fit`、`noise_track`、`noise_circle` | 糊、闪、盖住落点 |

**顺序不能反**：节奏层没定死就写音符，等于白写；音符没排顺就上特效，只会把问题藏起来。

---

## 2. 段落模板（一首歌的表演骨架）

| 段 | 表演目标 | 具体做法 | 幅度参考 |
|---|---|---|---|
| 前奏 0–8 小节 | 把注意力收到判定线上 | 线从屏幕外平移入场（`trajectory_generate`，`t` 从 0 到 1 走 `-700 → 0`）；音符极稀（每 2 拍 1 个） | 位移 700，时长 4 拍，缓动 `easingX` 用 Out |
| 主歌 | 跟人声/鼓，手型稳 | `curve_notes` 横向铺，密度 2；线只做小幅呼吸（±20 位移） | 位移 20–40，周期 4 拍 |
| 副歌 | 爆发，画面跟着"炸" | 密度 4；线大位移 + 旋转（±15°）+ 一次 `event_shake` 收尾 | 位移 200–300，抖动 amplitude 16–24 |
| 间奏 | 玩花样，给眼睛新东西 | `noise_circle`（圆周噪域）或 `text_fit` 拼一句词；音符改 Drag/Flick | 噪域半径 ≈ 屏宽 0.4 |
| 尾奏 | 收，别拖 | 线淡出（alpha 事件 → 0），最后一个长 Hold；停手 | 淡出 2–4 拍 |

> 判据：**关掉声音只看截图，也能看出"这一段在干什么"**。看不出来就是没编排，只是把音符摆上去了。

---

## 3. "高级感"的五个来源

1. **缓动对比**：进场用 Out（快起慢收）、退场用 In（慢起快收），全用 Linear 会像机器画的。
   `trajectory_generate` 的 `easingX/easingY` 可以分轴给不同缓动，X 用 Out、Y 用 InOut 就有"甩出去再飘回来"的味道。
2. **层叠**：同一条轨迹复制到 2–3 条线，各自延迟 1/8 拍、透明度递减（`line_manage duplicate` + 事件时间偏移）。
   这是"残影"最便宜的来源。
3. **延迟呼应**：音符落点先动，判定线后到 0.25 拍。人对"因果"很敏感，晚一点点就显得"跟着音乐"。
4. **镜头感**：不是真的摄像机，而是让线在副歌前一拍**突然放大 + 上移**，制造推镜。
   `spatial-camera` 模组能做真三维，但先用手搓的位移/缩放，够 80% 的场合。
5. **留白**：连续 8 拍密集后，给 1 拍全空 + 一次甩线。空的那一拍比多塞 4 个音符值钱。

---

## 4. 复现精品谱：四步法（可执行）

不抄成品，抄**结构**。

### 第 1 步 读：把别人的手法拆成数字

参考谱放 `samples/`，用编辑器打开，然后只读不写：

```powershell
node tools\rpen_bridge\rpen.mjs cmd '{"name":"chart_query","args":{"path":"/judgeLineList/0/eventLayers/0/moveXEvents","limit":200}}'
node tools\rpen_bridge\rpen.mjs cmd '{"name":"editor_context"}'
```

看三样：**事件的时间间隔**（是每拍一个还是每 1/4 拍）、**首尾值差**（幅度）、**easingType 编号**（缓动性格）。

### 第 2 步 量化：写成一行动作描述

例：
> 副歌前 2 拍，线从 x=0 冲到 -260，用 4 号缓动（Quad Out），占 1 拍，然后 1 拍回到 0。

一行描述必须带：**起止拍 / 起止值 / 缓动 / 持续**。写不出这四个数，说明你还没看懂。

### 第 3 步 仿写：先用同参数复刻一遍

```powershell
node tools\rpen_bridge\rpen.mjs cmd '{"name":"chart_patch","args":{"ops":[{"op":"append","path":"/judgeLineList/0/eventLayers/0/moveXEvents","value":{"startTime":[16,0,1],"endTime":[17,0,1],"start":0,"end":-260,"easingType":4,"easingLeft":0,"easingRight":1,"bezier":0,"bezierPoints":[0,1,0,1],"linkgroup":0}}]}}'
```

### 第 4 步 变奏：改一个参数，看两张图

只改一个（幅度或缓动），`shots` 取同一组拍点对比。**能说出"改了哪个参数导致画面哪里不一样"，这个手法才算学到手**。

---

## 5. 三个"别做"

- **别全屏抖**：`event_shake` 只在收尾/重拍用，amplitude > 30 会晃到看不清落点。
- **别用特效遮判定区**：文字/噪域放在判定线上方 1/3 屏，或者透明度压到 120 以下。
- **别一条线干到底**：多线（`line_manage ensure`）分摊视觉压力，也让"层叠"有地方放。

---

## 6. 精修 checklist（副歌段专用）

- [ ] 每 4 拍至少有一次判定线的可见位移
- [ ] 相邻音符 X 差 ≤ 300，没有"同点连点"
- [ ] 密集段（每拍 4 个）连续不超过 8 拍，之后必有留白
- [ ] 缓动不是清一色 1（Linear）
- [ ] 特效不压落点、不闪超过 2 帧
- [ ] 四个连续拍点截图都对得上"这一段在干什么"

---

## 7. 和代码线的接口

- 在编辑器里调好的段落，`dump` 出来的 `chart.json` 就是标准 RPE JSON，代码线工具（`validate_chart.py`、`preview_render.py`）照样能读。
- 反过来，代码线批量生成的骨架，`setfile` 塞进编辑器继续调味。
- 所以**不需要二选一**：骨架 A 线出，味道 B 线调，最后都从 `pack_phira.py` 出包。