# 02 · 命令参考

所有操作都是 `window.rpenBridge.call(op, args)`。命令行：

```bash
node tools/rpen_bridge/rpen.mjs <op> '<json>'      # 传参数
node tools/rpen_bridge/rpen.mjs <op> --file x.json # 参数从文件读
node tools/rpen_bridge/rpen.mjs script --file draft.mjs  # JS 源码从文件读
node tools/rpen_bridge/rpen.mjs shot out.png
node tools/rpen_bridge/rpen.mjs eval '<表达式>'    # 直接改页面（逃生口）
```

通用开关：`--port 9222`（或环境变量 `RPEN_DEBUG_PORT`）。

## 落盘（新增，CLI 侧命令，不是模组 op）

| 命令 | 作用 |
|---|---|
| `dump <目录> [--song f] [--illustration f] [--name/--level/--difficulty/--charter/--composer/--illustrator v]` | 把编辑器当前谱面写成磁盘工程：`chart.json` + 自动生成 `info.yml`（`format: rpe`）+ 素材副本；并报告缺哪样素材、下一步该跑什么 |

为什么要它：`save` 只写进编辑器自己的谱面库，**编辑器一关就等于把成果锁在里面**。
`dump` 之后工程在 `charts/`，随时可关编辑器，后续打包用 `python tools/pack_phira.py <目录>`。

注意：`dump` 会用 `get {path:''}` 整份取谱面（这里先 `JSON.stringify` 再回传，避开 CDP 深拷贝对非 JSON 值的限制），
大谱面（几万音符）会慢一点，属正常。

### 自己给自己装模组（不用主人点确认）

模组不是散文件，存在编辑器库里，结构是「内容寻址」的：

```
%APPDATA%\rpe-next-desktop\native-storage.json  →  root（本例 D:\Users\...\Documents\RePhiEdit Next\Library）
Library\mods\<sha256(mod id)>\HEAD.json                 ← { revision, checksum, summary }
Library\mods\<sha256(mod id)>\revisions\<uuid>.json      ← { data:{id,files:[[name,null],...]}, binaries:[{path:["files",0,1],length,hash}] }
Library\blobs\<sha256(文件内容)>                          ← 真正的文件字节，无扩展名
```

规则（已实测）：

1. 每个文件按内容算 sha256，写进 `Library\blobs\<hash>`；
2. revision 里 `path:["files", i, 1]` 的 `i` 是 `data.files` 的序号；
3. `HEAD.checksum` = **revision 文件本身的 sha256**（实测相等）；
4. `HEAD.revision` / `recordRevision` 都指向新 revision 的 uuid；
5. **改完必须重启编辑器**才加载：`Stop-Process -Name RePhiEdit-Next -Force` → 起 exe（端口补丁在，会自动开 9222）。

这条路绕开了「导入文件夹 + 风险确认弹窗」，适合 agent 迭代自己的模组。
装完用 `rpen.mjs ping` 看 `modVersion` 是否变成新版本，再 `status` 确认谱面状态。

### 踩坑（2026-12-26 实测）

1. **`setfile` 必须给绝对路径**。相对路径会被浏览器进程按它自己的工作目录解析，结果是
   弹「操作未完成 / The requested file could not be read」或者静默什么都不发生。
   写成 `D:/nothing/phira制谱项目/.../chart.json`（正斜杠也行）。
2. **`script --file` 里放的是"函数体"，不是完整模块**。模组会把它包成
   `export default async function bridgeScript(chart, api){ <你的文件> }`，所以：
   - **不要写 `export default`**，会报 `SyntaxError: Unexpected token 'export'`；
   - 助手对象叫 **`api`**（不是 `helpers`），用 `api.note(...)` / `api.event(...)` / `api.bt(...)`。
3. **出错弹窗会挡住后续所有操作**。先用 `cmd ui_inspect` 找到 label 为「关闭」的控件句柄，
   再 `cmd ui_action {"handle":"control_xxx","action":"click"}` 关掉；`ui_action` 的 `key` 动作也要 handle，不能直接发键。
4. **FLAC 能进编辑器**：28MB 的 44.1k/16bit flac 导入后顶栏显示 `00:00/243.80s`，可直接制谱；
   只有 `status` 的 `seconds` 可能滞后为 0，看顶栏时间轴更准。
5. **`api.event(start, end, startBeat, endBeat, easing)` 的第 3、4 个参数是绝对拍，不是时长**。
   写成 `(from, to, startBeat, duration)` 时 `endBeat < startBeat`，事件被丢弃——画面一动不动，但 `script` 照样返回 `ok: true`。
   这个坑害了一整轮：判定线「上抬 60」「推镜 1.45」全部没生效，看截图才发现线还在中间。
   **写完线事件必须 `shots` 看一眼**，别信 `ok`。
6. **`event_shake` 的必填参数**：`line` / `track`（只能是 `moveXEvents|moveYEvents|rotateEvents`）/ `start` / `duration` /
   `amplitude` / `cycles` / `decayEasing`；而且**目标区间内不能有跨边界事件**（会报
   `现有事件跨越生成区间边界，请先拆分该事件`）。有既有事件时，直接在 `script` 里铺高频小事件更省事：
   每 1/8 拍一个 ±amplitude×(1-i/n) 的 `api.event`，末端回 0。
7. **`api.event` 的 beat 参数也要三元组**：数字会被判 `endTime 必须是整数三元组`。写个 `at(beat)` 把小数拍换成
   `[整拍, 分子, 16]` 再用。

## 只读

| op | 参数 | 返回 |
|---|---|---|
| `ping` | — | `{pong, protocol, modVersion}` |
| `status` | — | 是否有谱面、名字、`revision`、行数、音符数、当前秒/拍、是否播放、是否被暂停 |
| `context` | — | `META`、`BPMList`、分组、每条的层数/音符/事件计数、选区 |
| `get` | `{path, fields?}` | JSON Pointer 取值；`fields` 对数组做投影 |
| `query` | `{path, where, sort, offset, limit, fields}` | 结构化查询，保留原索引 |
| `stats` | — | 行数、音符数、各类事件总数 |
| `validate` | — | `{errors, warnings}`（硬类型规则，不等同 R11） |

`query` 的 `where` 是数组，每项 `{field, op, value}`，`op` 取
`eq neq gt gte lt lte in contains exists`；`field` 支持 `a.b.c` 路径。

## 写入（都走一次 commit，都可一步撤销）

| op | 参数 | 说明 |
|---|---|---|
| `patch` | `{ops:[{op,path,value}], label?, dryRun?}` | `set` / `remove` / `insert` / `append`；先克隆再逐条应用，最后整体提交 |
| `script` | `{source, label?, dryRun?, timeoutMs?}` | 在谱面副本上跑 ES module，默认导出 `async (chart, api) => ({chart, result})` |
| `travel` | `{direction:'undo'\|'redo'}` | 原生撤销/重做 |

`script` 的 `api` 提供：

```js
api.bt(bar, num, den)          // [14,1,2]
api.fromNumber(14.5)           // [14,0,1]（取整，谨慎）
api.note(type, beat, x, endBeat)          // 完整 note 对象
api.event(start, end, sBeat, eBeat, easing) // 完整事件对象
api.clone(v), api.stats(), api.log(...)
```

`dryRun: true` 只返回计划与自检结果，不写谱面——**先用它确认再提交**。

## 转发原生命令（v0.2 新增）

| op | 参数 | 说明 |
|---|---|---|
| `cmd` | `{name?, args?, permission?, list?}` | 把调用转发到编辑器**内置命令注册表**（54 条：`trajectory_generate` / `curve_notes` / `text_fit` / `noise_fit` / `event_shake` / `line_manage` …）。不带 `name` 或 `list:true` 时列出全部命令 |

```bash
node tools/rpen_bridge/rpen.mjs cmd '{}'                       # 清单
node tools/rpen_bridge/rpen.mjs cmd '{"name":"line_manage","args":{"action":"ensure","count":4}}'
```

- **`revision` 自动补**：需要它的命令，桥接会先 `editor_context` 取当前修订号再填。你显式传就以你的为准。
- `permission` 默认 `'full'`，即跳过原项目的人工审批——风险与兜底见
  [`03-native-commands.md`](03-native-commands.md) §6。
- 生成器**默认不覆盖**已有事件，冲突会直接报错并要求 `replace:true`。

配方与全部命令清单：[`03-native-commands.md`](03-native-commands.md)。

## 播放与画面

| op | 参数 |
|---|---|
| `seek` | `{seconds}` 或 `{beat}`，`pause` 默认 true |
| `play` / `pause` | — |
| `preview` | `{visible:true}` 进入预览（游戏画面），`false` 回到编辑视图 |
| `line` | `{index}` 切换当前判定线 |
| `notify` | `{text, level}` 在编辑器右下角弹提示 |
| `save` | — 走编辑器原生保存（写入谱面库） |

截图不是 op，是管道能力：`rpen.mjs shot` → CDP `Page.captureScreenshot`。
**截图前先 `preview` + `seek`**，否则拍到的是编辑网格。

### 批量定点截图（v0.2 新增，验收用）

```bash
node tools/rpen_bridge/rpen.mjs shots frames/sec1 --beats 8,12,16 --preview
node tools/rpen_bridge/rpen.mjs shots frames/chorus --seconds 71.5,74,77
```

每个点一张 png，命名 `beat-8.png` / `sec-71.5.png`。`--preview` 先切进游戏画面再拍。
`seek` 超时会照拍并把 `warning` 记在返回里（**超时≠没执行**，看画面自行判断）。

**为什么需要它**：曲线轨迹、摆动、甩线这些在**单个冻结帧上看不出弧度**，只看到一次位移。
一段至少三个点（段首 / 最密 / 段尾），并排看才判断得出"这段动得对不对"。

### 从磁盘打开谱面（不用点界面）

```bash
node tools/rpen_bridge/rpen.mjs setfile "#file-input" "D:/charts/雨滴-IN13/chart.json"
```

`#file-input` 就是首页「打开 JSON / PEZ」的隐藏文件框，可以一次给多个文件
（谱面 + 音乐 + 曲绘）。**A 线生成的 `chart.json` 用它直接进编辑器**，交接不用手动点。

## 打断

| 方式 | 效果 |
|---|---|
| `pauseBridge {value:true}` | 所有写操作立即报错，只读仍可用 |
| 角标上的「暂停」按钮 | 同上，纯人操作 |
| 编辑器里 `Ctrl+Z` | 撤销桥接的上一次提交，不影响后续 |
| 用户手动编辑 | `revision` 变化；下一次写前必须重读 |

## 超时的语义

**超时 ≠ 没执行。** 编辑器窗口被切到后台、最小化，或刚完成一次重渲染时，
`Runtime.evaluate` 可能几十秒才返回，但页面里的命令其实已经跑完了（角标会显示 `op ✓`）。

所以拿到超时后**不要重发写操作**，先 `status` / `get` 核对当前值，再决定要不要补：
补一次就是两次提交，撤销要多按一次。

## 返回里的 `revision`

`revision` 是谱面对象的身份号（同一个谱面对象 = 同一个号，任何提交都会变）。
它**不是**版本号也不是保存序号，只用来判断「我手里这份数据是不是过期的」：

```bash
node tools/rpen_bridge/rpen.mjs context   # 记下 revision
# ... 用户可能动过 ...
node tools/rpen_bridge/rpen.mjs status    # revision 变了 → 重新 get 当前数据
```
