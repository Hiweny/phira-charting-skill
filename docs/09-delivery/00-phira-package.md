# 00 · 交付：能被 Phira 直接导入的 zip

> 结论先给：**平铺 zip**（`info.yml` + `chart.json` + 音频 + 曲绘 全在根目录，不套文件夹）就能导入 Phira。
> 本文的格式结论来自源码 + 本机实测（Phira v0.8.3 桌面端，2026-12-26）。

---

## 1. 包内结构（就这四类文件）

```
曲名.zip
├── info.yml          ← 元信息，必须有
├── chart.json        ← RPE 谱面 JSON（info.yml 里 chart 指向它）
├── song.mp3          ← 音频（info.yml 里 music 指向它）
└── illustration.png  ← 曲绘（info.yml 里 illustration 指向它）
```

- **不能再套一层 `曲名/` 文件夹**。
- 文件名随便叫，只要 `info.yml` 里的 `chart` / `music` / `illustration` 三个字段和实际文件同名。
- 谱面里额外引用的贴图、音效，跟 `chart.json` 一起平铺进去即可（`pack_phira.py` 会把目录里除备份外的文件都打进去）。

依据：`prpr` 的 `ChartInfo`（`prpr/src/info.rs`）就是按"目录 + 三个路径字段"取文件的，
`chart` 默认 `chart.json`、`music` 默认 `song.mp3`、`illustration` 默认 `background.png`。

---

## 2. `info.yml` 字段（照抄这份就够）

```yaml
name: "曲名"
difficulty: 12.0          # 数值难度，Phira 排序/评级用
level: "IN 12"            # 显示用的难度标签
charter: "谱师名"
composer: "作曲"
illustrator: "曲绘作者"
chart: chart.json
format: rpe               # 明确写 rpe（RPE JSON）
music: song.mp3
illustration: illustration.png
previewStart: 0.0
aspectRatio: 1.7777778
backgroundDim: 0.6
lineLength: 6.0
offset: 0
intro: ""
```

- `format` 支持 `rpe` / `pec` / `pgr` / `pbc`，我们用 `rpe`。
- 其余字段（`tags`、`tip`、`unlockVideo`、`useAttachUiFix` 等）都可以不写，缺省有默认值。
- **`offset` 别乱填**：它是音频与谱面的整体偏移（毫秒），错了整首偏。

---

## 3. 打包

```powershell
cd D:\nothing\phira制谱项目\phira-charting-skill
python tools\pack_phira.py ..\charts\曲名-IN12 --out ..\exports\曲名-IN12.zip

# dump 时没带素材也能在这一步补：会拷进工程目录并同步 info.yml 的文件名
python tools\pack_phira.py ..\charts\曲名-IN12 --song ..\assets\songs\曲名.mp3 --illustration ..\assets\illustrations\曲名.png --out ..\exports\曲名-IN12.zip
```

脚本会先卡三件事再打包：

| 检查 | 不通过的意思 |
|---|---|
| 有 `info.yml` | 还没 `dump` 过 |
| `chart.json` 合法 JSON 且 `judgeLineList` 非空 | 空谱，Phira 打开是黑屏 |
| `music` / `illustration` 指向的文件存在 | 打包出来会没声/没图（`--allow-missing` 可强打，仅供调试） |

老脚本 `tools/package_chart.sh` 是 bash 的（本机没有 bash），逻辑一样，Windows 上用 Python 这版。

---

## 4. 导入 Phira（桌面端）

1. 开 `D:\nothing\phira制谱项目\phira-desktop\Phira-windows-x86_64-v0.8.3\phira-main.exe`（免安装，解压即用）。
2. 主菜单 **游玩** → **谱面库** → 右上角 **+**。
3. 文件对话框里选 `exports\曲名-IN12.zip`（也可以直接把 zip 路径粘进「文件名」框）。
4. 回到列表，`本地` 分类里出现这张谱，点开 → 右下播放键开打。

### 实测记录（2026-12-26，Phira v0.8.3 x86_64）

| 步骤 | 结果 |
|---|---|
| 平铺 zip（`examples/minimal`）拖进「谱面库 → +」 | 列表出现 `Minimal Demo`，标签 `IN 1` |
| 点开谱面 | 显示曲名、`Chart Maid`、`Cover Maid`，曲绘区空白（示例图是 1×1 占位） |
| 播放 | 进游戏 → 跑完 → 结算页：`MAX COMBO 0/18`、`MISS 17`、`误差 +243ms`、`UNRATED` |

**结论**：文件结构、`info.yml` 解析、音频/谱面载入、判定流程全部通过。
没操作所以全 MISS，属正常；`+243ms` 是示例谱 `offset: 0` 与我机器延迟的差，不是格式问题。

---

## 5. 导入失败对照表

| 现象 | 大概率原因 | 修法 |
|---|---|---|
| 列表里没这张谱 | zip 里套了文件夹 / 没有 `info.yml` | 解开 zip 看一眼，文件必须都在根目录 |
| 有卡片，点开黑屏 | 谱面没判定线 / `chart` 字段名不对 | `pack_phira.py` 已经会拦前一种；后一种对照 `info.yml` |
| 有画面没声音 | `music` 指向的文件不在包里，或格式不被支持 | 用 mp3/ogg；wav 也行但体积大 |
| 曲绘空白 | `illustration` 缺失 / 图太小 | 放 ≥1280px 的 png/jpg |
| 打起来整体偏 | `offset` 不对 | 用编辑器波形对 offset，改 `info.yml` 的 `offset` 重打 |
| 判定线纹丝不动 / 特效消失 | 用了 Phira 不认的新特性（噪域、shader、部分 Next 专有字段） | 编辑器「谱面检查」把兼容目标切到 **Phira** 再导出 |

> **兼容性口径**：Re:PhiEdit Next 支持的新特性（噪域、着色器、PEZ 的 `info.txt`）是给原 RPE 用的。
> 目标平台是 Phira 时，以"能过 Phira 的检查 + 能在 Phira 里跑完"为准，别拿编辑器的预览画面当最终效果。

---

## 6. 需不需要装 Phira（结论）

**需要，但它只当"最后一关"。**

- 编辑器是**制作端**，预览不等于真机：皮肤、打击特效、判定手感、帧率都只有 Phira 本体说了算。
- Phira 桌面端 43MB、免安装、不吃配置，装一次长期用。
- 但它**不能代替编辑器**：它没有制谱能力，只能看和打。

分工：`编辑器` 里做完 + 自己截图验收 → `pack_phira.py` 出 zip → `Phira` 里导入打一遍 → 有味道问题回编辑器改。

---

## 7. 桌面端怎么操作

- **用鼠标打**：桌面端把鼠标当手指——点击 = Tap，按住拖动 = Drag，快速划过 = Flick。
  没有 PC 音游那种"键位映射"，键盘只用于界面（退出/暂停一类）。
- 界面全部鼠标点选：主菜单 → 游玩 → 谱面库；谱面卡片点开是详情页，右下角播放键开打。
- 谱面库右上角 `+` 是导入，搜索/排序/收藏都在同一行。
- 结算页会给准度、误差、RKS 变化，**验收重点看 MISS 分布和误差**。

> 打真谱（判定手感、难度）建议仍在手机/平板上做——桌面鼠标的手感和触屏差得远，桌面端只用来验"能不能导入、能不能跑完"。