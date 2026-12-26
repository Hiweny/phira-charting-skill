# 03 · Agent 全流程制谱（一首歌 → 能导入 Phira 的 zip）

> 这篇是**执行手册**：主人把歌丢过来，agent 从导入、分段制作、自我验收、落盘到打包，一条龙跑完。
> 手动怎么按快捷键见 [`01-manual.md`](01-manual.md)；为什么两条路线并存见 [`00-index.md`](00-index.md)；
> 编排手法怎么用见 [`04-choreography.md`](04-choreography.md)。

核心分工：**音符与事件我写，画面我自己看，主人只负责在旁边打断。**

---

## 0. 一句话流程

```
歌曲落位 → 建骨架工程 → 导入编辑器 → 分段写 + 定点截图验收 → dump 落盘 → pack 出 zip → 交主人手机导入
   assets/      charts/        setfile         script/shots            charts/      exports/       （他自己玩）
```

每一步都**落盘**，所以任何时刻关掉编辑器都不丢东西；下次 `setfile` 重开即续做。

---

## 1. 开工前：素材落位（别跳）

| 东西 | 放哪 | 硬要求 |
|---|---|---|
| 音频 | `assets/songs/曲名.mp3` | 原始文件，不剪不转。采样率任意，Phira 认 mp3/ogg/wav |
| 曲绘 | `assets/illustrations/曲名.png` | 建议 ≥1280px；没有就先留空，Phira 会显示底色 |
| 工程 | `charts/曲名-IN12/` | 目录名带难度，方便一张曲子做多个难度 |

## 3. 开谱前先定两件事：BPM 与预览比例

- **BPM/offset**：`python tools\analyze_music.py <音频> -o analysis.json` 先看个大概，再用网格拟合收相位；
  Love Faces 的教训是 librosa 报 123.05、实际按 120 收（周期 0.5004s）。
- **预览比例**：编辑器默认 `1.5`（3:2），跟 Phira 的 16:9 不一样，不切会在截图里看着"扁"。
  设置 → 预览 → **预览比例** 选 `16:9`；`info.yml` 里同时写 `aspectRatio: 1.7777778`。
  程序化改法：`ui_inspect` 找到 label 为「预览比例」的 `select` 句柄 →
  `cmd '{"name":"ui_action","args":{"handle":"control_xxx","action":"set","value":"16:9"}}'`。
  > 注意：设置面板的「完成」按钮不在 `ui_inspect` 的列表里（180 个控件里没有它），
  > 改完比例让主人点一下收面板，或者干脆别开面板、只改 select。

## 3.1 背景：别拿曲绘硬铺

精品谱面的做法是**曲绘只当卡面**，画面背景另给一张暗底。但实测 RPE Next 0.14.1：

- 预览里的"背景"就是**曲绘本身**；改 `META.background` 不生效（编辑器没有对应贴图时直接回落到曲绘）；
- 底栏那个 `背景` 按钮只是**开关显示**，不是换图；
- Phira 侧同理：`info.yml` 的 `illustration` 既当卡面，也当游戏内背景，只能靠 `backgroundDim` 压暗。

所以现阶段的做法：

1. 曲绘用**满幅 16:9 裁切**（`--cover-fit crop`），不要留模糊边——留边在卡面和游戏里都难看；
2. 想压住它，就把 `info.yml` 的 `backgroundDim` 提到 **0.85~0.9**（本谱 0.88）；
3. 真要换独立背景，得给编辑器补素材槽位（`bg.png` 已在谱面目录里，等确认槽位字段再接）；
4. 别忘了 `tools/make_background.py`：一条命令出暗底（渐变 + 暗角 + 雨丝 + 颗粒），
   以后有独立背景位就能直接用。

## 3.2 素材一条命令备齐

```powershell
python tools\fetch_music.py "曲名" --artist "作者" --out ..\assets\songs `
  --cover-dir ..\assets\illustrations --lrc-dir ..\assets\lyrics
```

同时记下三件事，后面写谱要用：**时长**、**BPM**（有变速就记变化点）、**offset**（音频开头的静音，用编辑器波形对）。

---

## 2. 建骨架工程

最省事的办法是拿 `examples/minimal/` 复制一份改：

```powershell
cd D:\nothing\phira制谱项目\phira-charting-skill
Copy-Item examples\minimal ..\charts\曲名-IN12 -Recurse
```

然后只改这几个字段（`chart.json` 的 `META`）：

| 字段 | 改成 |
|---|---|
| `name` / `level` / `charter` / `composer` / `illustrator` | 真实信息，`level` 写 `IN 12` 这种 |
| `song` / `illustration` | 文件名（跟目录里的实际文件同名） |
| `offset` | 毫秒整数，音频开头静音 |
| `duration` | 曲子秒数（不够长尾巴会被截） |
| `BPMList` | `[{"bpm": 174.0, "startTime": [0,0,1]}]`，变速就多几条，`startTime` 是 `[小节,分子,分母]` |

骨架里判定线留 **1–2 条、0 个音符**就够。先把"能开、有时间轴、有声音"跑通，再谈写法。

---

## 3. 导入编辑器（一次给三件）

```powershell
node tools\rpen_bridge\rpen.mjs setfile "#file-input" ..\charts\曲名-IN12\chart.json ..\assets\songs\曲名.mp3 ..\assets\illustrations\曲名.png
```

导入弹窗支持「JSON + 可选素材」一起给：谱面、音乐、封面各一格。

- 成功标志：`node tools\rpen_bridge\rpen.mjs status` 里 `hasDocument: true`、`seconds` 等于曲子时长。
- 音频是否真绑上，看 `cmd '{"name":"audio_sources","args":{}}'`：出现 `{"id":"original","name":"原音频"}` 就是绑上了
  （实测 2026-12-26：`chart.json` + `song.wav` 一起给，音源列表出现「原音频」）。
- 如果只进了谱面没绑上音乐：再给一次 `setfile` 只带音频，或点界面里音乐格子补选。
- 主人在旁边看的话，**这一步就把编辑器窗口摆到他能看见的位置**，后面全程别最小化（缩了 rAF 会被节流，截图也卡）。

---

## 4. 分段制作（这是主战场）

### 4.1 先切段

一首 2 分钟、174 BPM 的曲子，按 8 小节一段大约 11 秒，切 10–12 段。每段写进 `charts/曲名-IN12/notes.md` 当进度板：

```markdown
- [x] A1 0–8   前奏，单线入场
- [ ] A2 8–16  主歌，密度 2，跟人声
```

**永远只做当前这一段**：写完 → 截图 → 判读 → 通过再下一段。整首一起写完再回看，等于没验收。

### 4.2 写音符：优先 `script`

几十个音符用 `patch` 一条条写太啰嗦；用 `script` 在谱面副本上跑一段 JS，一次生成整段，还是一步撤销：

```js
// draft-a2.mjs
export default async function (chart, h) {
  const line = chart.judgeLineList[0];
  const notes = [];
  for (let beat = 8; beat < 16; beat += 0.5) {
    const x = Math.sin(beat * Math.PI / 4) * 220;      // 左右摆动
    notes.push(h.note(1, beat, x));                    // 1=Tap 2=Drag 3=Flick 4=Hold
  }
  line.notes.push(...notes);
  return { chart };
}
```

```powershell
node tools\rpen_bridge\rpen.mjs script --file draft-a2.mjs
```

写完立刻：

```powershell
node tools\rpen_bridge\rpen.mjs validate          # 结构自检，有 errors 必须修
node tools\rpen_bridge\rpen.mjs stats             # 音符数、密度
```

### 4.3 演出：交给原生命令，不要手搓事件

判定线的位移/旋转/透明度、曲线的缓动、文字拼合、噪域图案、振动，编辑器里都有**原生生成器**（54 条命令）。
本机 agent 用 `cmd` 原样转发，等于用它的算法，不用我重写：

```powershell
node tools\rpen_bridge\rpen.mjs cmd '{"name":"trajectory_generate","args":{...}}'
node tools\rpen_bridge\rpen.mjs cmd '{"name":"event_shake","args":{"track":"rotateEvents",...}}'
```

完整清单与配方（含参数坑）：[`../07-rpen-bridge/03-native-commands.md`](../07-rpen-bridge/03-native-commands.md)；
"哪种表演用哪条命令"：[`04-choreography.md`](04-choreography.md)。

---

## 5. 视觉验收：我自己怎么看

### 5.1 手段：定点批量截图

```powershell
node tools\rpen_bridge\rpen.mjs shots ..\frames\曲名-a2 --beats 8,10,12,14 --preview --port 9222
```

`--preview` 打开预览态（有皮肤、有判定反馈的样子），`--beats` 取拍点。产物：`frames/曲名-a2/beat-8.png` …

**为什么必须多张**：单帧看不出弧线、看不出"甩过去又回来"的节奏。曲线的味道只在序列里。

### 5.1b 动效：一段一段渲视频

截图看构图，**看动效必须看视频**。编辑器顶栏「渲染」出 MP4（只渲当前选中的小节范围，够用），
或者 `cmd '{"name":"preview_capture","args":{...}}'` 取预览帧。

判读：**手指跟不上 / 眼睛找不到下一个音符 / 抖到看不清落点**，这三种感觉只要出现一个，这段就不过。
Agent 自己看不出来时，把视频/连拍交给主人看——不要用"我觉得还行"结案。

### 5.2 判读五问（每张图都过一遍）

| 问 | 不合格长什么样 | 怎么改 |
|---|---|---|
| 音符**压没压到线**？ | 音符飘在线外、或全挤在一条竖线上 | 改 `positionX` 分布；线在动就同步补偿 X |
| 密度**跟没跟歌**？ | 副歌稀、主歌满 | 按段调密度（每拍 1/2/4 个） |
| **手型**顺不顺？ | 需要连点同一点、跨屏跳 | 相邻音符 X 差 ≤300；交替左右手 |
| 判定线**在不在演**？ | 一条静止横线从头到尾 | 加 moveX/rotate 事件，副歌给幅度 |
| 有没有**遮挡**？ | 特效/文字糊住落点 | 降透明度或抬层，别盖住判定区 |

通过标准（写死，别自我宽容）：**四个连续拍点的截图都挑不出上面五问里的问题**，才进下一段。

### 5.3 主人打断时

他说"这段太素/太满/线乱晃"→ 立刻 `seek` 到他说的拍点，截图确认问题，再改。
不要先解释再改；**先改再给他看下一张图**。

---

## 6. 落盘：随时可以关编辑器

```powershell
node tools\rpen_bridge\rpen.mjs dump ..\charts\曲名-IN12 `
  --song ..\assets\songs\曲名.mp3 `
  --illustration ..\assets\illustrations\曲名.png
```

产出：`chart.json`（编辑器当前状态，原样）+ `info.yml`（按 META 自动生成，可 `--difficulty/--level/--charter` 覆盖）+ 素材副本。

- 这一步之后**编辑器关掉也不影响后续**，主人可以直接关。
- 编辑器里还是记得 `save` 一下（保存在编辑器自己的谱面库），双保险。
- `charts/` 里放素材副本是为了打包自洽；**源文件仍在 `assets/`**，别拿 `charts/` 里的当源改。

每完成一段就 `dump` 一次，等于自动存盘。

---

## 7. 打包成 Phira 能吃的 zip

```powershell
python tools\pack_phira.py ..\charts\曲名-IN12 --out ..\exports\曲名-IN12.zip
```

它会卡三件事：`info.yml` 在不在、`chart.json` 能不能解析且有判定线、`music`/`illustration` 指向的文件在不在。
输出是**平铺 zip**（文件都在根目录），这是 Phira 认的形态，详见 [`../09-delivery/00-phira-package.md`](../09-delivery/00-phira-package.md)。

---

## 8. 收尾：包交出去，责任交接

1. `pack_phira.py` 出 `exports\曲名-IN12.zip`，把**包内清单**贴给主人（谱面名/难度/判定线数/音符数/包内文件）。
2. 主人在他自己手机上导（Phira → 谱面库 → `+` → 选 zip → 本地 → 玩）。**这一步是他的活。**
3. 他反馈"没声/黑屏/偏了/判定线不动"，按 [`../09-delivery/00-phira-package.md`](../09-delivery/00-phira-package.md) §5 对照表查，改完重打。

**不在电脑上装 Phira、不做桌面端实机验收**——主人的口径是：效果他在编辑器和手机上自己看，
电脑上玩着不好玩，装一份纯属浪费。别自作主张再装回来。

---

## 9. 常见卡点

| 现象 | 原因 | 处理 |
|---|---|---|
| `status` 报连不上 | 编辑器没开 / 没带 9222 | 从开始菜单开；升级过就跑 `patch-upstream.ps1` |
| 命令超时但没报错 | 窗口在后台，`Runtime.evaluate` 被拖慢 | 先 `status` 核对再决定补不补，**不要重发** |
| `patch` 说结构自检没过 | 写坏了必填字段 | 看 `validate` 的 errors 前 5 条，从最后一条改 |
| 生成器报"目标区间已有事件" | 默认不覆盖 | 先 `query` 读，确认后带 `replace: true` |
| 截图全黑 | 编辑器被最小化 | 恢复窗口，重拍 |
| 主人反馈导入后黑屏/无音 | 素材没打进包 / `info.yml` 的 `music` 名字不对 | 重新 `pack_phira.py`，看输出的包内清单 |

---

## 10. 时间预算（给自己定节奏，别一首歌磨一天）

| 阶段 | 2 分钟曲子 |
|---|---|
| 素材落位 + 骨架 + 导入 | 10 min |
| 分段写音符（10 段） | 60–90 min |
| 演出/特效 | 30–45 min |
| 验收截图 + 修 | 20 min |
| 落盘 + 打包 + Phira 验收 | 10 min |