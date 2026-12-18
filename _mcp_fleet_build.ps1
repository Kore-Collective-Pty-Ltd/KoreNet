# Sequential ACR build campaign for the read-only MCP fleet images.
# Builds each Tools/mcp-<name>-server -> korenetsacr.azurecr.io/mcp/<name>:<tag> (+ :latest)
# Logs per-server to $env:TEMP\mcpbuild\<name>.log and writes a summary.
$ErrorActionPreference = 'Continue'
$tag = "1.0.0-20260721-mcpfleet"
$logdir = Join-Path $env:TEMP 'mcpbuild'
New-Item -ItemType Directory -Force -Path $logdir | Out-Null
# bank already built; build the remaining 25 read-only fleet servers
$names = @(
  'blockchainmonitor','compliance','corebanking','flashloan','forex','fundstracker',
  'gbcc','governance','koreaudit','korebridge','korehq','korenation','koreops',
  'korerouter','koretradex','kors','ledger','lickdashboard','omniview','onboarding',
  'onekore','pnr','railsync','reconciliation','stablecoin'
)
$summary = @()
foreach ($n in $names) {
  $src = "Tools/mcp-$n-server"
  $log = Join-Path $logdir "$n.log"
  if (-not (Test-Path $src)) { $summary += "SKIP  $n (no source)"; continue }
  Write-Host "=== building mcp/$n ==="
  az acr build --registry korenetsacr --image "mcp/$n`:$tag" --image "mcp/$n`:latest" $src *> $log
  if ($LASTEXITCODE -eq 0) { $summary += "OK    mcp/$n" } else { $summary += "FAIL  mcp/$n (see $log)" }
  # write running summary each iteration so progress is observable
  $summary | Set-Content -Path (Join-Path $logdir '_summary.txt')
}
$summary | Set-Content -Path (Join-Path $logdir '_summary.txt')
Write-Host "=== BUILD CAMPAIGN COMPLETE ==="
$summary | ForEach-Object { Write-Host $_ }
