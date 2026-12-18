$ErrorActionPreference = 'Continue'
$log = 'C:\Code\korenetnew\_cx_setup2.log'
"START $(Get-Date -Format o)" | Set-Content $log
function L($m){ $m | Add-Content $log }

$src  = "$env:TEMP\kn-cx"          # stale prior attempt
$wt   = "$env:TEMP\kn-cx-build"    # fresh unique worktree
$hold = "$env:TEMP\cx-salvage"

L "SRC_EXISTS=$(Test-Path $src)"

# 1. Fast salvage of cx SOURCE dirs only (robocopy, exclude node_modules + build junk)
if (Test-Path $hold) { Remove-Item -Recurse -Force $hold }
New-Item -ItemType Directory -Force $hold | Out-Null
$map = @{
  'services\omega40\cx-intelligence'        = 'services\omega40\cx-intelligence'
  'Tools\mcp-cx-intelligence-server'        = 'Tools\mcp-cx-intelligence-server'
  'deploy\omega40\cx-intelligence'          = 'deploy\omega40\cx-intelligence'
  'docs\omega40\cx-intelligence'            = 'docs\omega40\cx-intelligence'
}
foreach ($rel in $map.Keys) {
  $s = Join-Path $src $rel
  if (Test-Path $s) {
    $d = Join-Path $hold $rel
    robocopy $s $d /E /XD node_modules __pycache__ .pytest_cache dist /XF *.tsbuildinfo /NFL /NDL /NJH /NJS /NP | Out-Null
  }
}
$wfSrc = Join-Path $src '.github\workflows\omega40-cx-cicd.yml'
if (Test-Path $wfSrc) { New-Item -ItemType Directory -Force (Join-Path $hold '.github\workflows') | Out-Null; Copy-Item -Force $wfSrc (Join-Path $hold '.github\workflows\omega40-cx-cicd.yml') }
$salvCount = (Get-ChildItem -Recurse -File $hold).Count
L "SALVAGED_FILES=$salvCount"

# 2. Remove stale worktree + branch
git worktree remove --force $src 2>&1 | Add-Content $log
git worktree remove --force $wt  2>&1 | Add-Content $log
if (Test-Path $wt) { Remove-Item -Recurse -Force $wt -ErrorAction SilentlyContinue }
git worktree prune 2>&1 | Add-Content $log
git branch -D feat/omega40-cx-intelligence 2>&1 | Add-Content $log

# 3. Fresh worktree off origin/main
git fetch origin main --quiet 2>&1 | Add-Content $log
$add = git worktree add -b feat/omega40-cx-intelligence $wt origin/main 2>&1
L "ADD_EXIT=$LASTEXITCODE"
L ("ADD_OUT=" + ($add -join ' // '))
L "WT_EXISTS=$(Test-Path $wt)"
L "WT_HEAD=$(git -C $wt rev-parse --short HEAD 2>&1)"
L "ORIGIN_MAIN=$(git rev-parse --short origin/main 2>&1)"
L "END $(Get-Date -Format o)"
