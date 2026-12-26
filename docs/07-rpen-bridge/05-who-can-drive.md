# 05 · 谁能接管这台编辑器（不止我这一个客户端）

> 直接回答：**只要那台电脑上跑着的程序能发 HTTP 和 WebSocket，就能接管**。
> 豆包不是特权客户端，我用的通道对所有本地进程一样开放。

---

## 1. 通道是什么

```
编辑器（Electron）
   └── 调试端口 127.0.0.1:9222        ← Chromium 自带的 CDP
         ├── GET  /json/list          ← 问：有哪些页面可调？拿 webSocketDebuggerUrl
         └── WS   ws://…              ← 发 Runtime.evaluate / Page.captureScreenshot
                └── 页面里的 window.rpenBridge（模组提供的能力层）
```

三层各管一件事：**端口**是门，**CDP** 是话筒，**`window.rpenBridge`** 才是能听懂制谱语言的人。
所以：

- 端口开着 + 模组启用 → 任何本地进程都能进来改谱；
- 端口开着 + 模组没启用 → 只能 `Runtime.evaluate` 摸到编辑器原生对象，能改，但没有我写的那些
  自检、`revision`、`travel`、`shot` 语义；
- 端口没开 → 谁都进不来（这时只能用启动参数 `--remote-debugging-port=9222`）。

---

## 2. 哪些客户端真的能用

| 客户端 | 能不能 | 怎么用 |
|---|---|---|
| 有终端 / 能跑代码的 agent（Trae、Cursor、Cline、Claude Code、Copilot CLI…） | ✅ | 让它跑 `node tools/rpen_bridge/rpen.mjs status`，后面就一样了 |
| 只想调接口的脚本（Python / PowerShell / Go…） | ✅ | 自己连 CDP，或直接 shell 调 `rpen.mjs` |
| 只能看网页、不能执行本地命令的助手 | ❌ | 拿不到 `127.0.0.1:9222` |
| 浏览器里打开的网页 / 书签脚本 | ❌ | CDP 不带 CORS 头，页面拿不到 |
| 手机上的 app | ❌ | 端口只监听本机回环 |

一句话：**能不能跑本地命令，决定能不能接管。**

---

## 3. 最小可用示例（证明它不是我的专属通道）

```powershell
# 1) 问端口：有哪些可调页面
Invoke-RestMethod http://127.0.0.1:9222/json/list | Select-Object title, url, webSocketDebuggerUrl

# 2) 用现成客户端（最省事）
node tools/rpen_bridge/rpen.mjs status
node tools/rpen_bridge/rpen.mjs shot frames/proof.png
```

```python
# 3) 自己写 20 行也行（websocket-client / aiohttp 均可）
import json, urllib.request
from websocket import create_connection          # pip install websocket-client

page = json.load(urllib.request.urlopen("http://127.0.0.1:9222/json/list"))[0]
ws = create_connection(page["webSocketDebuggerUrl"])
ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate", "params": {
    "expression": "window.rpenBridge.call('status', {})",
    "awaitPromise": True, "returnByValue": True}}))
print(json.loads(ws.recv())["result"]["result"]["value"])
```

---

## 4. 多个 agent 同时接管会怎样

不会打架到崩，但会互相踩：

- **写操作是"整份谱面提交"**，两个人同时改 = 后提交的把先提交的盖掉。
  所以每次写入前先看 `revision`，变了就重新 `get`。
- **角标的「暂停」是全局的**：一个人点了暂停，所有人的写命令都被拒。
- **撤销栈共享**：别人按了 `Ctrl+Z`，你刚写的那步就没了。

规矩（跟人协作时也一样）：

1. **一次只有一个写者。** 谁在改，其他人只读。
2. 交接前 `status` 一次，把 `revision` 说清楚。
3. 大改动拆成 4–8 小节一轮，每轮都能一步退回。

---

## 5. 安全边界（这台机器的现状）

- 端口**常开**（`desktop/main.cjs` 里插了一行），意味着**本机任何进程**都能控制你的编辑器：
  包括你不认识的程序。够信任这台机器才这么用。
- 想收紧：删掉那行补丁，改成手动 `RePhiEdit-Next.exe --remote-debugging-port=9222` 启动，
  用完关掉；或保留现在这样，但**别在这台机器上跑来路不明的程序**。
- `mods/rpen-bridge` 本身也拥有整页权限（所有模组都是）。它只做三件事：
  读写谱面、控制播放/视口、截图；不联网、不读你的密钥、不碰谱面库以外的文件。
- 不再需要时：模组管理器里删掉 `rpen-bridge`，`window.rpenBridge` 立刻消失，端口就只剩调试用途。

---

## 6. 为什么值得做成"通用通道"而不是"豆包专用"

- **可替换**：哪天换一个 agent，技能照旧能用，不用重写。
- **可复现**：一条命令就能重放某次改动，人能看懂，别的模型也能看懂。
- **可分工**：你手动改一段、我批量改一段，都在同一份历史上。

代价只有一个：**它就不是"只给某个客户端"的私有接口了**，所以安全这件事得你自己把关（§5）。