$ErrorActionPreference = 'Continue'
$log = Join-Path $env:TEMP 'co2_recreate_result.txt'
Set-Location 'C:\Code\korenetnew'
$wt = Join-Path $env:TEMP 'kn-omega-co2'
if (Test-Path $wt) { Remove-Item -Recurse -Force $wt -ErrorAction SilentlyContinue }
git worktree prune 2>&1 | Out-Null
git branch -D feat/omega20-carbon-observatory 2>&1 | Out-Null
$add = git -c core.autocrlf=false worktree add -b feat/omega20-carbon-observatory $wt origin/main 2>&1 | Out-String
"ADD=$add" | Set-Content $log
Set-Location $wt
"HEAD=" + (git rev-parse --abbrev-ref HEAD 2>&1)               | Add-Content $log
"SLO_APP=" + (Test-Path "services\omega20\slo-intelligence\slo\app.py") | Add-Content $log
"STATUS_LINES=" + ((git status --porcelain 2>&1 | Measure-Object -Line).Lines) | Add-Content $log
