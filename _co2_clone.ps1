$ErrorActionPreference = 'Continue'
$log = Join-Path $env:TEMP 'co2_clone_result.txt'
$clone = 'C:\Code\_kn_co2_clone'
$src = 'C:\Code\korenetnew'
$gh = 'https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git'
if (Test-Path $clone) { Remove-Item -Recurse -Force $clone -ErrorAction SilentlyContinue }
$c = git clone --reference $src --no-checkout $gh $clone 2>&1 | Out-String
"CLONE=$c" | Set-Content $log
Set-Location $clone
git sparse-checkout init --no-cone 2>&1 | Out-Null
git sparse-checkout set services/omega20/carbon-observatory Tools/mcp-carbon-observatory-server deploy/omega20/carbon-observatory docs/omega20/carbon-observatory .github/workflows/omega20-co2-cicd.yml 2>&1 | Out-Null
$co = git checkout -b feat/omega20-carbon-observatory origin/main 2>&1 | Out-String
"CHECKOUT=$co" | Add-Content $log
"HEAD=" + (git rev-parse --abbrev-ref HEAD 2>&1) | Add-Content $log
"MAIN_SHA=" + (git rev-parse origin/main 2>&1) | Add-Content $log
"WORKTREE_FILES=" + ((git ls-files 2>&1 | Measure-Object -Line).Lines) | Add-Content $log
