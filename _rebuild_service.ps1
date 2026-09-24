<#
.SYNOPSIS
  Build a real application image for one de-spoofed KoreNet service.

.DESCRIPTION
  Runs the verified remediation recipe end to end:
    1. report NU1605 package downgrades (they pass a local incremental build but
       fail a clean ACR restore)
    2. local compile gate
    3. stage a minimal ACR build context (repo root is too large to tar)
    4. az acr build

  Deployment is deliberately NOT performed here - the image is verified first,
  then rolled out separately so a rollback snapshot can be taken.

.EXAMPLE
  ./_rebuild_service.ps1 -Csproj 'CardTokenVault.Module\CardTokenVault.Module.csproj' -ImageName 'cardtokenvault'
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Csproj,
    [Parameter(Mandatory)][string]$ImageName,
    [string]$Dockerfile = '',
    [string]$Tag = 'real-c3c2e6419446',
    [string]$Registry = 'korenetsacr',
    [string]$Repo = 'C:\Code\korenetnew'
)

$ErrorActionPreference = 'Stop'
Set-Location $Repo
$env:PATH = 'C:\Program Files\dotnet;' + $env:PATH

if (-not $Dockerfile) {
    $Dockerfile = Join-Path (Split-Path $Csproj -Parent) 'Dockerfile'
}
if (-not (Test-Path (Join-Path $Repo $Dockerfile))) {
    Write-Host "  FAIL: no Dockerfile at $Dockerfile"
    exit 2
}

Write-Host "== $ImageName =="

# 1. Package downgrades - the usual cause of an ACR-only restore failure.
Write-Host '-- downgrade check'
$dg = & python _pkg_downgrades.py $Csproj 2>&1
$dgExit = $LASTEXITCODE
$dg | ForEach-Object { "   $_" }
if ($dgExit -ne 0) {
    Write-Host '  BLOCKED: resolve package downgrades before building'
    exit 3
}

# 2. Local compile gate - fail fast before paying for an ACR run.
Write-Host '-- local build gate'
$build = & dotnet build $Csproj -c Release --nologo -v q 2>&1
if ($LASTEXITCODE -ne 0) {
    $build | Select-String -Pattern 'error' | Select-Object -First 8 | ForEach-Object { "   $_" }
    Write-Host '  BLOCKED: local build failed'
    exit 4
}
Write-Host '   ok'

# 3. Minimal context.
$ctx = "C:\Code\_$ImageName-ctx"
Remove-Item $ctx -Recurse -Force -ErrorAction SilentlyContinue
& python _stage_ctx.py ($Csproj -replace '\\', '/') $ctx ($Dockerfile -replace '\\', '/') |
    Select-Object -Last 4 | ForEach-Object { "   $_" }
Copy-Item (Join-Path $Repo $Dockerfile) (Join-Path $ctx 'Dockerfile') -Force

# 4. Build in ACR.
Write-Host '-- acr build'
Set-Location $ctx
$target = "korenet/${ImageName}:${Tag}"
$out = & az acr build -r $Registry -t $target -f Dockerfile . 2>&1
Set-Location $Repo

if ($LASTEXITCODE -ne 0) {
    $out | Select-Object -Last 6 | ForEach-Object { "   $_" }
    $runId = ($out | Select-String -Pattern 'Run ID: (\w+)' |
        Select-Object -First 1).Matches.Groups[1].Value
    if ($runId) {
        Write-Host "-- errors from run $runId"
        & az acr task logs -r $Registry --run-id $runId 2>&1 |
            Select-String -Pattern 'rror' | Select-Object -Last 8 |
            ForEach-Object { "   $_" }
    }
    Write-Host "  FAILED: $target"
    exit 5
}

Write-Host "  BUILT: $Registry.azurecr.io/$target"
exit 0
