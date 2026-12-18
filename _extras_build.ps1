# Build the 4 remaining build-needed extra MCP servers (sentinel-monitor has no source).
$ErrorActionPreference = 'Continue'
$tag = "1.0.0-20260721-mcpfleet"
$logdir = Join-Path $env:TEMP 'mcpbuild'
New-Item -ItemType Directory -Force -Path $logdir | Out-Null
$names = @('korepay','korevaults','sentinel','churn-intelligence')
$summary = @()
foreach ($n in $names) {
  $src = "Tools/mcp-$n-server"
  $log = Join-Path $logdir "$n.log"
  if (-not (Test-Path "$src/Dockerfile")) { $summary += "SKIP  $n (no Dockerfile)"; continue }
  Write-Host "=== building mcp/$n ==="
  az acr build --registry korenetsacr --image "mcp/$n`:$tag" --image "mcp/$n`:latest" $src *> $log
  if ($LASTEXITCODE -eq 0) { $summary += "OK    mcp/$n" } else { $summary += "FAIL  mcp/$n (see $log)" }
  $summary | Set-Content -Path (Join-Path $logdir '_extras_summary.txt')
}
$summary | Set-Content -Path (Join-Path $logdir '_extras_summary.txt')
Write-Host "=== EXTRAS BUILD COMPLETE ==="; $summary | ForEach-Object { Write-Host $_ }
