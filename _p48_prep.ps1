$ErrorActionPreference = 'SilentlyContinue'
$wt = Join-Path $env:TEMP 'kn-product48'
$marker = 'C:\Code\korenetnew\_P48_RESULT.txt'
Remove-Item $marker -Force -ErrorAction SilentlyContinue
Set-Location 'C:\Code\korenetnew'
git fetch origin main --quiet
if (Test-Path (Join-Path $wt '.git')) {
    git -C $wt reset --hard origin/main | Out-Null
    git -C $wt clean -fd | Out-Null
} else {
    git branch -D feat/omega40-product-analytics-intelligence | Out-Null
    git worktree prune | Out-Null
    for ($i=0; $i -lt 4; $i++) {
        git worktree add -b feat/omega40-product-analytics-intelligence $wt origin/main | Out-Null
        if (Test-Path (Join-Path $wt '.git')) { break }
        Remove-Item 'C:\Code\korenetnew\.git\index.lock' -Force -ErrorAction SilentlyContinue
        Start-Sleep 2
    }
}
$head = (git -C $wt rev-parse --short HEAD)
$om   = (git -C $wt rev-parse --short origin/main)
$br   = (git -C $wt rev-parse --abbrev-ref HEAD)
$dirty = (git -C $wt status --porcelain | Measure-Object).Count
$hasTemplate = Test-Path (Join-Path $wt 'services\omega40\corridor-intelligence\corridor')
$hasProduct  = Test-Path (Join-Path $wt 'services\omega40\product-analytics-intelligence')
"head=$head origin_main=$om match=$($head -eq $om) branch=$br dirty=$dirty template=$hasTemplate product_exists=$hasProduct" | Set-Content $marker
