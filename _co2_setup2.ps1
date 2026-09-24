$ErrorActionPreference = 'Continue'
$log = Join-Path $env:TEMP 'co2_setup_result.txt'
Set-Location 'C:\Code\korenetnew'
$wt = Join-Path $env:TEMP 'kn-omega-co2'
git worktree remove $wt --force 2>$null | Out-Null
git worktree prune 2>$null | Out-Null
git branch -D feat/omega20-carbon-observatory 2>$null | Out-Null
$add = git -c core.autocrlf=false worktree add -b feat/omega20-carbon-observatory $wt origin/main 2>&1 | Out-String
"ADD_OUTPUT: $add" | Set-Content $log
"WT=$wt" | Add-Content $log
"APP_EXISTS=" + (Test-Path (Join-Path $wt 'services\omega20\slo-intelligence\slo\app.py')) | Add-Content $log
