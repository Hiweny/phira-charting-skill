# 给 Re:PhiEdit Next 打上 CDP 端口补丁（升级后重跑一次即可）。
#
# 用法：
#   pwsh tools/rpen_bridge/patch-upstream.ps1 -AppRoot "D:\...\RePhiEdit Next-win32-x64\resources\app"
#
# 做的事：在 desktop/main.cjs 里 "const origin = 'rpe://app';" 之后插入一行
#   if (!app.commandLine.hasSwitch('remote-debugging-port')) app.commandLine.appendSwitch('remote-debugging-port', '9222');
# 已存在则跳过；改动前先备份为 main.cjs.rpen-bridge-backup。

param(
  [Parameter(Mandatory = $true)][string]$AppRoot,
  [int]$Port = 9222
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($AppRoot)) { throw '必须提供 -AppRoot' }

$root = [System.IO.Path]::GetFullPath($AppRoot)
if (-not (Test-Path -LiteralPath $root -PathType Container)) { throw "目录不存在: $root" }

$main = Join-Path $root 'desktop\main.cjs'
if (-not (Test-Path -LiteralPath $main -PathType Leaf)) { throw "找不到 desktop/main.cjs，-AppRoot 应指向 resources\app" }

$text = Get-Content -LiteralPath $main -Raw -Encoding UTF8
if ($text -match 'rpen-bridge') {
  Write-Output "已经打过补丁，跳过：$main"
  return
}

$anchor = "const origin = 'rpe://app';"
if (-not $text.Contains($anchor)) { throw "找不到锚点行，可能是新版本改了结构，请手动插入补丁" }

$patch = @"
$anchor
// [rpen-bridge] 本地 Agent 桥：默认打开本机 CDP 调试端口，供 tools/rpen_bridge 连接。
// 只监听 127.0.0.1；不想要时删除本行即可（app 更新会覆盖本文件，需要重新打补丁）。
if (!app.commandLine.hasSwitch('remote-debugging-port')) app.commandLine.appendSwitch('remote-debugging-port', '$Port');
"@

Copy-Item -LiteralPath $main -Destination "$main.rpen-bridge-backup" -Force
$updated = $text.Replace($anchor, $patch)
Set-Content -LiteralPath $main -Value $updated -Encoding UTF8 -NoNewline
Write-Output "已打补丁（端口 $Port），备份：$main.rpen-bridge-backup"