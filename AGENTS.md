# AGENTS.md — 给接手的 Agent

> 这个仓库是一套 **Phira / RPE 制谱技能**：一套知识库，两条执行路线。
> `SKILL.md` 是技能本体（怎么当一个谱师）；**本文件是接手须知**（怎么在这台机器上把活干起来、别把已有的东西弄坏）。
> 第一次进这个仓库，按 §4 的检查清单走一遍，再动手。

---

## 1. 两条路线（先选路线，再读文档）

同一份知识，两种下手方式。**不是二选一，主力打法是混用。**

| | **路线 A：代码层**（原有） | **路线 B：本机编辑器**（新增） |
|---|---|---|
| 一句话 | 用 Python 库直接生成 `chart.json`，离屏渲染验证 | 在 Re:PhiEdit Next 里改，`seek` 到点上截图看 |
| 适合 | 从 0 造一张谱；几百个音符的批量铺排；精确到 1/16 拍的事件阵列；版本可 diff、可复现 | 调手感、调演出、找"味道"；改轨迹曲线；看真实渲染长什么样 |
| 入口 | `tools/chart_builder.py` + `tools/selfcheck.sh` | `tools/rpen_bridge/rpen.mjs` + `mods/rpen-bridge` |
| 验证 | `validate_chart.py` → `preview_render.py`（离屏近似） | 编辑器真实渲染 → `shot` 截图 |
| 交付 | `package_chart.sh` → zip 导入 Phira | `dump` 落盘 + `pack_phira.py` 出 zip |
| 文档 | `SKILL.md` §2 十阶段 + `docs/03-workflow/` | `docs/07-rpen-bridge/` |

**混用（推荐）**：路线 A 铺骨架（音符密度、判线分组、事件基线都靠代码算准）→ 存 `chart.json` →
路线 B 打开它，在这里调演出、看画面、微调手感 → 截图给自己看 → 满意后回到 A 打包。

> 判断口诀：**"量"用 A（几十上百个物件、要对称、要精确），"味"用 B（一条曲线的弧度、一次甩线的时机）。**

### 全流程一条龙（主人丢一首歌过来时照这个跑）

```powershell
cd D:\nothing\phira制谱项目\phira-charting-skill
# 1 素材落位：assets/songs/曲名.mp3、assets/illustrations/曲名.png
#   （没本地文件就先下：python tools\fetch_music.py "歌名" --artist "作者" --out ..\assets\songs，拿网易 VIP 无损）
# 2 骨架：复制 examples/minimal → charts/曲名-IN12，改 META/BPMList
node tools\rpen_bridge\rpen.mjs setfile "#file-input" ..\charts\曲名-IN12\chart.json ..\assets\songs\曲名.mp3 ..\assets\illustrations\曲名.png
node tools\rpen_bridge\rpen.mjs shots ..\frames\曲名-a1 --beats 8,12,16,20 --preview   # 分段验收
node tools\rpen_bridge\rpen.mjs dump ..\charts\曲名-IN12 --song ..\assets\songs\曲名.mp3 --illustration ..\assets\illustrations\曲名.png
python tools\pack_phira.py ..\charts\曲名-IN12 --out ..\exports\曲名-IN12.zip
```

zip 打出来就**交给主人自己导到手机**——电脑上不装 Phira，也不做桌面端实机验收；
演出效果全在编辑器里看（`shots` 截图 + 顶栏「渲染」视频）。

细节、验收判据、打断协议：[`docs/08-editor-authoring/03-agent-driven.md`](docs/08-editor-authoring/03-agent-driven.md)。
交付格式与 Phira 实机验收：[`docs/09-delivery/00-phira-package.md`](docs/09-delivery/00-phira-package.md)。

---

## 2. 真源（说法冲突时听谁的）

按优先级从高到低：

1. **编辑器自身的实际行为** —— 有疑问就直接问它，别猜：
   `node tools/rpen_bridge/rpen.mjs cmd '{"name":"editor_source","args":{"action":"search","query":"..."}}'`
   或 `cmd '{"name":"chart_templates","args":{"command":"chart_patch"}}'` 拿权威模板。
2. **格式真源**：`docs/01-format/03-chart-json.md` + 能跑通的真实样例 `examples/minimal/chart.json`。
3. **踩坑表**：`docs/02-pitfalls/PITFALLS.md`（报错 → 病因 → 修法）。
4. **审美底线**：`docs/03-workflow/06-art-contract.md`（主人的硬约束 + 验收标准）。
5. **进度与教训**：`docs/00-learning-log.md`（**只追加，不改历史条目**）。
6. 编辑器自带的 `resources/app/protocols/*.md`、`schemas/*.d.ts`：随版本变，**以本机这份为准**，
   引用了就在文档里写上版本号（当前 `0.14.1`）。

`docs/00-map.md` 是"我要干 X → 读哪几页"的路由表，不确定从哪读就从那里进。

---

## 3. 本机环境（换机器要逐项重新核对，别照抄路径）

| 项 | 当前值 | 怎么验 |
|---|---|---|
| 编辑器 | `D:\nothing\phira制谱项目\RePhiEdit-Next-x64\RePhiEdit Next-win32-x64\RePhiEdit-Next.exe`（0.14.1，x64） | 启动后看状态栏版本 |
| 调试端口 | `9222`（`desktop/main.cjs` 里已插入 `appendSwitch`，开机自带） | `node tools/rpen_bridge/rpen.mjs status` |
| 模组 | `mods/rpen-bridge`（v0.2.0）已导入并启用 | `status` 里的 `revision`；页面里 `window.rpenBridge` |
| 开始菜单 | `RePhiEdit Next.lnk`（带 `--remote-debugging-port=9222`） | Win 键搜 "RePhiEdit" |
| Node | v22.x（全局 `WebSocket`，无三方依赖） | `node -v` |
| Git | 便携版 `%LOCALAPPDATA%\MinGit\cmd\git.exe` | 系统里可能没有其它 git |
| Python | 3.13，需 `librosa numpy scipy soundfile matplotlib pyyaml` | `python -c "import librosa"` |

**编辑器升级后**：`main.cjs` 会被覆盖 → 端口补丁消失 → 桥接连不上。
跑 `pwsh tools/rpen_bridge/patch-upstream.ps1` 重打（已打则跳过，改动前自动备份）。

### 工作区目录（素材别乱放）

项目根 `D:\nothing\phira制谱项目\` 下：

```
charts/     在做的谱面工程（一曲子一文件夹，含 _qc/）
exports/    出好的 Phira zip（可直接导入游玩，按曲名-难度命名）
samples/    参考谱、社区取样（只读学习，不二次分发）
assets/     原始素材：songs / illustrations / fonts / textures
frames/     截图与联系表（验收证据，可随时删）
```

**素材只进 `assets/`，工程只进 `charts/`，截图只进 `frames/`。** 别把音频拷进 `charts/`——
换歌时你会分不清哪个是源。

> 补充（2026-12-26）：`dump` 会把音频/曲绘**副本**写进 `charts/曲名-IN12/`，这是为了让工程能独立打包。
> 规则不变：**源文件在 `assets/`，`charts/` 里的副本不当源改**。

### 模组现状

- 自制：`mods/rpen-bridge`（v0.2.0，已装已启用，见 §1 路线 B）。
- 内置 5 个：三维摄像机 `spatial-camera`、RPE Classic 布局、Nyamon 市场 `rpen-mod-market`、
  星航 `sky-dodge`（F8）、像素矿工 `pixel-miner`（F9）。除市场外默认禁用。
- 市场（`https://cn.skam.cc/przone/mods/`）24 个候选，推荐清单与"别装哪两个"见
  [`docs/08-editor-authoring/02-market-mods.md`](docs/08-editor-authoring/02-market-mods.md)。
- **装第三方模组不要代主人点风险确认**——那是给人看的。agent 只推荐、只解释。
- 出事按 `Ctrl+Alt+Shift+F11` 禁用全部模组。

---

## 4. 接手检查清单（五分钟）

1. `git -C <repo> status --short` + `git log -3 --oneline` —— 有没有别人没提交完的活。
2. `node tools/rpen_bridge/rpen.mjs status` —— 编辑器在不在、模组在不在、当前 revision 是多少。
   报"连不上"→ 编辑器没开（或没带端口），见 §3。
3. 读 `SKILL.md`（尤其 §1 硬规则 R1–R14）和 `docs/00-map.md`。
4. 翻 `docs/00-learning-log.md` 最后三条 —— 上一个 agent 踩过什么、试过什么。
5. 按 §1 选路线，照 `docs/00-map.md` 读该读的 4 页，然后开工。

---

## 5. 改动纪律（"不要破坏现有内容"的具体执行）

- **只增不改**：加新编号文档、加新 op、加新工具都安全；改现有文档时**追加小节**并标 `> 补充（日期）`，
  不要重写别人写的结论。要推翻旧结论，写"旧说法 → 新发现 → 证据"三段。
- **每条硬结论都要有证据**：截图、命令输出、报错原文、源码行号。没证据的写"待验证"。
- **别重复调研已有结论**：交付包结构（平铺 `info.yml` + `chart.json` + 音频 + 曲绘）与
  `tools/package_chart.sh` 里写的完全一致，`docs/09-delivery/00-phira-package.md` 有定论。
  上游源码（`prpr/src/info.rs` 之类）**不用再翻一遍**——需要确认就打开本仓库文档，省下的时间用来做谱。
- **每次实质改动**：追加一条 `docs/00-learning-log.md`，同步相关文档，再 commit。提交信息中文、一句话说清改了什么/为什么。
- **别动用户的数据**：`examples/minimal/song.wav`、编辑器里未保存的谱面、`frames/` 下的截图都别删。
- **`mods/` 与 `tools/` 一一对应**：加 op 就同步 `docs/07-rpen-bridge/02-ops.md` 与 `mods/rpen-bridge/README.md`。

## 6. 已知边界（别承诺做不到的事）

- 编辑器内截图是**真实渲染**但不是**真机**：皮肤、打击特效、掉帧还得过 Phira 本体（`docs/06-qc/03-real-engine.md`）。
- 桥接的命令**超时不等于没执行**（窗口在后台时 `Runtime.evaluate` 会拖很久）：先 `status` / `get` 核对，别急着重发。
- `cmd` 转发原生命令时用 `permission:'full'`，**绕过了原项目的人工审批**。风险控制靠三件事：
  一步可撤销（每次写入都是一条历史）、左下角角标可随时暂停、危险操作前先 `get` 看清目标。
- 内置 AI 面板仍然存在、仍然要 API Key。它是**并列**选项，不是被替代——桥接只是让"不填 Key 也能用编辑器"。

## 7. 往哪沉淀

| 学到什么 | 写哪 |
|---|---|
| 一个新手法 / 一次翻车与修法 | `docs/00-learning-log.md`（追加） |
| 字段、类型、报错的硬结论 | `docs/01-format/`、`docs/02-pitfalls/PITFALLS.md` |
| 工作流上的判断（该不该、先后顺序） | `docs/03-workflow/` |
| 某张谱的拆解 | `docs/04-reference/NN-case-*.md` |
| 桥接/模组的行为与坑 | `docs/07-rpen-bridge/` |
| 工具用法 | 对应工具的 `--help` 注释 + `README.md` 结构树 |