$ErrorActionPreference = 'Continue'
Set-Location 'C:\Code\korenetnew'
$wt = Join-Path $env:TEMP 'kn-omega-co2'
git worktree remove $wt --force 2>$null | Out-Null
git worktree prune 2>$null | Out-Null
git branch -D feat/omega20-carbon-observatory 2>$null | Out-Null
git -c core.autocrlf=false worktree add -b feat/omega20-carbon-observatory $wt origin/main 2>&1 | Select-Object -Last 3
Write-Host "WT=$wt"
Write-Host ("APP_EXISTS=" + (Test-Path (Join-Path $wt 'services\omega20\slo-intelligence\slo\app.py')))
