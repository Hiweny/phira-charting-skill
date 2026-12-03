# 19 · 案例：In the Rain —— 自己写一个雨

> Jérémy Zag / Noam Kaniel《In the Rain》· **IN Lv.10** · 127.97 BPM · 108 s · Phira id 85844
> 谱师：YuaNxu（配置/动效）／软雪Reaser ｜ 35 条线、真 355 + 假 66、事件 1871
> 附件：**自写 `rain_pr.glsl`**、**`unlock.mp4`**（28.7 s，1280×720，HEVC）

这张谱最值钱的东西是那个 2 KB 的 GLSL 文件：**雨不是贴图，是算出来的。**

---

## 1. 雨滴 shader 拆解

```glsl
uniform float density;    // 雨滴数量
uniform float width;      // 宽度（占屏幕比例）
uniform float height;     // 长度
uniform vec4  rainColor;  // 颜色 + alpha

vec2 generateDropPosition(float index, float timeOffset) {
    float x = random(vec2(index, time + timeOffset + 10.0)) * screenSize.x;
    float y = mod(random(vec2(index, timeOffset)) * screenSize.y - time * 2000.0,
                  screenSize.y);
    return vec2(x, y);
}
```

要点：

1. **用 `mod(seed - time*2000, screenY)` 做下落**：`time*2000` 是速度（2000 px/s），
   `mod` 让它循环回顶部——**无限循环的雨，不需要任何素材**。
2. **雨滴是"矩形判定"**：`abs(gl_FragCoord.x - x) < width*screenX` 且 y 同理，
   命中就 `mix(bg, rainColor, rainColor.a)`。
3. **density 只有 10**：10 个"雨滴矩形"就够看了，因为每个矩形是 1.35 px × 45 px 的长条，
   横向随机分布。
4. **参数用事件驱动**：

```text
1–8 拍    density 0→10、width 0→0.001、height 0→0.05（easing 5，雨"渐起"）
8–212 拍  density 保持 10（雨一直在下）
212–224 拍 density 10→0、width/height→0（雨"停"）
```

> **这是"环境层"的正确做法**：雨不属于任何段落，它是整首歌的底噪。
> 用 `global: true` + 长事件，比用 200 条线画雨便宜一百倍。

---

## 2. 雨与判定的关系

- 雨是**全屏后处理**（`global: true`），画在所有线和音符之下；
- 参数极保守（alpha 0.5、宽 1.35 px），**不会遮挡判定**；
- 雨的密度变化只在开头与结尾，中段恒定——**不给玩家增加读谱负担**。

对比《雾里》的"水流"（用线做）：线的雨会参与构图（可能挡 note），
shader 的雨只是"滤镜"，两者可以叠加。

---

## 3. `unlock.mp4`：解锁动画

`info.yml` 的 `unlockVideo: unlock.mp4`——Phira 会在**首次解锁谱面时**播放这段 28.7 秒的视频
（1280×720，HEVC + AAC）。

- 它不是谱面内容，是"入场券"；
- 内容通常是 PV 剪辑或剧情片段；
- 体积控制在 1 MB 左右（本谱 1.0 MB），太大加载会卡。

> 制谱时如果要放，**先剪到 30 秒内、720p、≤2 MB**，否则移动端首次打开会明显等待。

---

## 4. 结构：35 条线怎么撑 108 秒

| 时间 | 判定线 | 音符 | 手法 |
|---|---|---|---|
| 0–20 | 1 条 | 极少 | 雨渐起 + 剪影 + 单线 |
| 20–60 | 2 条 | 中 | 双轨，Drag 铺点 |
| 60–100 | 3+ 条 | 多 | 分层轨道，密度递增 |
| 100–108 | 多 | 最多 | 光束 + 密集段收尾 |

**35 条线是全场最少的**（对比《消散》180、《雾里》175、《lovely》175），
说明：**低难度谱不需要靠线数堆演出**，一条雨 shader + 一张剪影就够。

---

## 5. 可直接复用的四条

1. **环境层用 shader，不用线**：雨/雪/雾/光这类"整屏氛围"交给后处理，成本是几十个事件。
2. **循环运动用 `mod`**：`mod(seed - time*speed, size)` 是无限下落/滚动的通式。
3. **参数要"渐起渐停"**：density/width/height 全部用 5 号缓动（InOutSine）从 0 到目标值。
4. **解锁视频 ≤30 s / 720p / ≤2 MB**，只做入场，不做内容。

---

## 6. 待验证

- 该 shader 的 `x` 每帧用 `random(index, time+offset)` 重新生成 → **雨滴可能横向抖动**；
  真机上如果看到"雨在闪"，把那行改成 `random(vec2(index, timeOffset))`（不依赖 time）。
- `rain_pr.glsl` 是 `#version 100` + `varying vec2 uv`，与 Phira 内置 shader 的约定一致，
  但**不同客户端版本对 `screenTexture` 的绑定可能不同**，导入后先看雨是否出现在正确图层。
