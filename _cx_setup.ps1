$ErrorActionPreference = 'Continue'
$log = 'C:\Code\korenetnew\_cx_setup.log'
"START $(Get-Date -Format o)" | Set-Content $log
$src = "$env:TEMP\kn-cx"          # stale prior attempt (may have cx work)
$wt  = "$env:TEMP\kn-cx-build"    # fresh unique worktree

function L($m){ $m | Add-Content $log }

# 1. Salvage any existing cx dirs from the stale worktree into a temp holding area
$hold = "$env:TEMP\cx-salvage"
if (Test-Path $hold) { Remove-Item -Recurse -Force $hold }
New-Item -ItemType Directory -Force $hold | Out-Null
$salv = 0
foreach ($rel in 'services\omega40\cx-intelligence','Tools\mcp-cx-intelligence-server','deploy\omega40\cx-intelligence','docs\omega40\cx-intelligence') {
  $p = Join-Path $src $rel
  if (Test-Path $p) {
    $dest = Join-Path $hold $rel
    New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    Copy-Item -Recurse -Force $p $dest
    $salv += (Get-ChildItem -Recurse -File $dest | Where-Object { $_.FullName -notmatch 'node_modules' }).Count
  }
}
$wfSrc = Join-Path $src '.github\workflows\omega40-cx-cicd.yml'
if (Test-Path $wfSrc) { New-Item -ItemType Directory -Force (Join-Path $hold '.github\workflows') | Out-Null; Copy-Item -Force $wfSrc (Join-Path $hold '.github\workflows\omega40-cx-cicd.yml'); $salv++ }
L "SALVAGED_FILES=$salv"

# 2. Remove stale worktree + branch
git worktree remove --force $src 2>&1 | Add-Content $log
git worktree remove --force $wt 2>&1 | Add-Content $log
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
