$ErrorActionPreference = 'Stop'
Set-Location 'C:\Code\korenetnew'
$orig = Join-Path $env:TEMP 'fnbfix-orig'
if (Test-Path $orig) { Remove-Item $orig -Recurse -Force }
New-Item -ItemType Directory -Path $orig | Out-Null

$paths = @(
    'KoreNet.API/Services/IFNBTreasuryFlowOrchestrator.cs',
    'KoreNet.API/Services/FnbApiCredentialResolver.cs',
    'KoreNet.API/Controllers/FNBTreasuryController.cs'
)
foreach ($p in $paths) {
    $blob = (git rev-parse "origin/main:$p").Trim()
    $dest = Join-Path $orig ([System.IO.Path]::GetFileName($p))
    cmd /c "git cat-file blob $blob > `"$dest`""
}
git --no-pager diff --no-index --stat "$orig" (Join-Path $env:TEMP 'fnbfix')
Write-Output '================ FULL DIFF ================'
git --no-pager diff --no-index "$orig" (Join-Path $env:TEMP 'fnbfix')
