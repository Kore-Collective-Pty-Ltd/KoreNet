$ErrorActionPreference = 'Continue'
$log = Join-Path $env:TEMP 'co2_lock_result.txt'
Set-Location 'C:\Code\korenetnew'
$wt = Join-Path $env:TEMP 'kn-omega-co2'
if (Test-Path $wt) { Remove-Item -Recurse -Force $wt -ErrorAction SilentlyContinue }
git worktree prune 2>&1 | Out-Null
git branch -D feat/omega20-carbon-observatory 2>&1 | Out-Null
$add = git -c core.autocrlf=false worktree add --lock -b feat/omega20-carbon-observatory $wt origin/main 2>&1 | Out-String
"ADD=$add" | Set-Content $log
"HEAD=" + (git -C $wt rev-parse --abbrev-ref HEAD 2>&1)               | Add-Content $log
"SLO_APP=" + (Test-Path (Join-Path $wt "services\omega20\slo-intelligence\slo\app.py")) | Add-Content $log
"LOCKED=" + (Test-Path "C:\Code\korenetnew\.git\worktrees\kn-omega-co2\locked") | Add-Content $log
