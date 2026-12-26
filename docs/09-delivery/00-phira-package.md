# 00 · 交付：能被 Phira 直接导入的 zip

> **修订（2026-12-26，按主人要求）**：不再在电脑上装 Phira。
> 电脑上的验收一律在**编辑器里**做（预览 + 渲染视频）；zip 的作用是给主人**导到他自己的手机上玩**。
> 包结构结论保留（它本来就在 `tools/package_chart.sh` 里，这次只是确认并补了 Windows 版脚本）。

---

## 1. 包内结构（平铺，不套文件夹）

```
曲名.zip
├── info.yml          ← 元信息，必须有
├── chart.json        ← RPE 谱面 JSON（info.yml 里 chart 指向它）
├── song.mp3          ← 音频（info.yml 里 music 指向它）
└── illustration.png  ← 曲绘（info.yml 里 illustration 指向它）
```

- 文件名随便叫，只要 `info.yml` 的 `chart` / `music` / `illustration` 三个字段和实际文件同名。
- 谱面额外引用的贴图、音效，跟 `chart.json` 一起平铺进去。
- **这个格式不是新结论**：`tools/package_chart.sh` 一直是按它写的（`info.yml` 必须在工程根、平铺打包）。
  `tools/pack_phira.py` 只是同一套逻辑的 Windows 版（本机没有 bash）。

---

## 2. `info.yml` 字段（照抄这份就够）

```yaml
name: "曲名"
difficulty: 12.0          # 数值难度
level: "IN 12"            # 显示用难度标签
charter: "谱师名"
composer: "作曲"
illustrator: "曲绘作者"
chart: chart.json
format: rpe               # rpe / pec / pgr / pbc，我们用 rpe
music: song.mp3
illustration: illustration.png
previewStart: 0.0
aspectRatio: 1.7777778
backgroundDim: 0.6
lineLength: 6.0
offset: 0
intro: ""
```

- `offset` 是整体偏移（毫秒），错了整首偏，**别乱填**。
- `tags`、`tip`、`unlockVideo` 之类的字段可以不写。

---

## 3. 打包

```powershell
cd D:\nothing\phira制谱项目\phira-charting-skill
python tools\pack_phira.py ..\charts\曲名-IN12 --out ..\exports\曲名-IN12.zip

# dump 时没带素材也能在这一步补（会拷进工程目录并同步 info.yml 文件名）
python tools\pack_phira.py ..\charts\曲名-IN12 --song ..\assets\songs\曲名.mp3 --illustration ..\assets\illustrations\曲名.png --out ..\exports\曲名-IN12.zip
```

打包前会卡三件事：

| 检查 | 不通过的意思 |
|---|---|
| 有 `info.yml` | 还没 `dump` 过 |
| `chart.json` 合法且 `judgeLineList` 非空 | 空谱，导入后黑屏 |
| `music` / `illustration` 文件存在 | 会没声/没图（`--allow-missing` 可强打，仅调试） |

---

## 4. 交付给主人：他自己在手机上导

1. 把 `exports\曲名-IN12.zip` 传到手机（微信文件传输 / 数据线都行）。
2. Phira → 谱面库 → 右上角 `+` → 选这个 zip。
3. 进「本地」→ 点开 → 玩。

**这一步是主人的活，不是 agent 的活。** agent 不要为了"验证导入"在电脑上装 Phira——
包结构由 `pack_phira.py` 的检查保证，演出效果由编辑器验收保证。

---

## 5. 导入失败对照表（主人反馈时按这个查）

| 现象 | 大概率原因 | 修法 |
|---|---|---|
| 列表里没这张谱 | zip 里套了文件夹 / 没有 `info.yml` | 解开 zip 看，文件必须都在根目录 |
| 有卡片，点开黑屏 | 谱面没判定线 / `chart` 字段名不对 | 重新 `pack_phira.py`（它拦前一种） |
| 有画面没声音 | `music` 指向的文件不在包里 | 确认包内有音频，重打 |
| 曲绘空白 | `illustration` 缺失 / 图太小 | 放 ≥1280px 的 png/jpg |
| 打起来整体偏 | `offset` 不对 | 用编辑器波形对 offset，改 `info.yml` 重打 |
| 判定线不动 / 特效消失 | 用了 Phira 不认的新特性（噪域、shader 等） | 编辑器「谱面检查」把目标切到 **Phira** 再修 |

> 兼容性口径：编辑器支持的新特性是给原 RPE 用的。目标平台是 Phira 时，
> 以"谱面检查 → 目标 Phira 无错误"为准，别拿编辑器预览画面当最终效果。

---

## 6. 为什么不在电脑上验（结论，别再改）

- 主人已经明确：**电脑上玩 Phira 不好玩**，他用自己的移动端体验；验收看编辑器就够。
- 所以电脑上**不装 Phira**、不下载桌面端、不做桌面端实机验收。
- 编辑器侧的验收手段（够用）：
  - `shots --beats ... --preview` 批量定点截图（看构图、遮挡、落点）；
  - 顶栏「渲染」出 MP4（看动效、节奏、甩线时机——截图看不出弧度，视频可以）；
  - `cmd diagnose` / `validate`（结构与越界检查）。