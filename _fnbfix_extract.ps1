$ErrorActionPreference = 'Stop'
Set-Location 'C:\Code\korenetnew'
$stage = Join-Path $env:TEMP 'fnbfix'
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Path $stage | Out-Null

$paths = @(
    'KoreNet.API/Services/IFNBTreasuryFlowOrchestrator.cs',
    'KoreNet.API/Services/FnbApiCredentialResolver.cs',
    'KoreNet.API/Controllers/FNBTreasuryController.cs'
)

foreach ($p in $paths) {
    $blob = (git rev-parse "origin/main:$p").Trim()
    $dest = Join-Path $stage ([System.IO.Path]::GetFileName($p))
    cmd /c "git cat-file blob $blob > `"$dest`""
    $actual = (git hash-object $dest).Trim()
    $ok = ($actual -eq $blob)
    $bytes = (Get-Item $dest).Length
    $raw = [System.IO.File]::ReadAllBytes($dest)
    $cr = ($raw | Where-Object { $_ -eq 13 }).Count
    $lf = ($raw | Where-Object { $_ -eq 10 }).Count
    Write-Output ("{0,-34} exact={1} bytes={2} CR={3} LF={4}" -f [System.IO.Path]::GetFileName($p), $ok, $bytes, $cr, $lf)
}
Write-Output "STAGE=$stage"
