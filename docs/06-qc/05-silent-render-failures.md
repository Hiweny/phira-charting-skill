# 渲染流水线的三个"静默错误"（云端实测，必看）

云端无头驱动 Re:PhiEdit Next 渲染时，有三种失败**不会报错**，
只会给你一段错的视频。任何一个都能让人误以为"我的谱做得还行/很差"。

## 1. 载入失败但截图照常

编辑器对"没有音符的谱面"会静默拒绝载入，页面仍停在上一个工程。
旧脚本 `load && sleep 3 && shot` 于是拍到上一张谱，被当成"新谱渲染结果"。

修法（已写进 `tools/rpe.mjs` 的 `load`）：
载入后读回 `judgeLineList` 的音符总数与 `META.name`，和目标 `chart.json` 比对，
不一致直接抛错。之后所有脚本都在"载入核验通过"的前提下继续。

## 2. 渲染面板持有打开时的谱面快照

只点一次 Render、之后反复 `load` 再填范围，
渲染出来的仍然是**第一次打开面板时的那张谱**（标题栏还显示新名字，内容却是旧的）。

修法（已写进 `tools/render-one.sh`）：
每次渲染前先 `close2.js` 关掉旧面板，再 `openrender.js` 开新面板，然后填范围。
顺序不能省：关 → 开 → 填 → 渲。

## 3. 定点截图可能是"未重绑定的预览"

`setPreview(true)` 打开的预览窗口绑定的是"打开那一刻"的文档。
先 seek 再开预览、或者先开预览再 load，都会得到上一张谱的画面。

可靠的定点观察顺序：

```bash
node tools/rpe.mjs load <工程>          # 内含载入核验
node tools/rpe.mjs eval-file tools/look.js <秒>   # 关预览 → seek(读回) → 开预览
```

`tools/look.sh` 用的是这个顺序；`tools/verify-repro.sh` 里对 seek 还做了读回重试
（`chartSeconds()` 与目标差 > 0.05s 就重试），因为大谱第一次 seek 经常落空。

## 4. 渲染范围写入也会静默失败

渲染面板的秒数输入框默认 `step=0.1`，`61.310` 这种值浏览器判为非法，
编辑器**静默回退整曲**。`tools/render-range.js` 现在先 `step='any'`、
写入后读回再点渲染，渲完用 `ffprobe` 核对时长（`render-one.sh` 负责）。

## 5. 一句话验收清单

- [ ] `load` 输出里有 `verified` 且音符数对得上
- [ ] 渲染前有"关旧面板"这一步
- [ ] 片长 = `end - start`（±0.5s），不是整曲
- [ ] 抽帧看到的图形/音符，能用 `stage_probe.py` 在谱面里复现出来