param(
    [string]$SourceRoot,
    [string]$ContextPath
)

$ErrorActionPreference = "Stop"

if ([string]::IsNullOrWhiteSpace($SourceRoot)) {
    $SourceRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
}
if ([string]::IsNullOrWhiteSpace($ContextPath)) {
    $ContextPath = Join-Path $SourceRoot ".acr\afra-module"
}

if (Test-Path $ContextPath) {
    Remove-Item $ContextPath -Recurse -Force
}
New-Item -ItemType Directory -Path $ContextPath -Force | Out-Null

$directories = @(
    "AFRA.Module",
    "Common.Fabric",
    "ControlPlaneEvents",
    "FleetToolsClient",
    "KoreNet.Common",
    "SovereignEnvelope"
)

foreach ($directory in $directories) {
    $source = Join-Path $SourceRoot $directory
    if (-not (Test-Path $source)) {
        throw "Required AFRA build source is missing: $source"
    }

    $destination = Join-Path $ContextPath $directory
    & robocopy $source $destination /E /XD bin obj __pycache__ logs /XF *.lscache /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -gt 7) {
        throw "Failed to stage $directory (robocopy exit code $LASTEXITCODE)"
    }
}

$files = @(
    "Fabric.Data\Protos\korefabric.proto",
    "assets\korenation_crest.png"
)

foreach ($file in $files) {
    $source = Join-Path $SourceRoot $file
    if (-not (Test-Path $source)) {
        throw "Required AFRA build file is missing: $source"
    }

    $destination = Join-Path $ContextPath $file
    $destinationDirectory = Split-Path $destination -Parent
    New-Item -ItemType Directory -Path $destinationDirectory -Force | Out-Null
    Copy-Item $source $destination -Force
}

@"
**/bin
**/obj
**/__pycache__
**/logs
*.lscache
"@ | Set-Content (Join-Path $ContextPath ".dockerignore") -Encoding utf8NoBOM

$filesInContext = @(Get-ChildItem $ContextPath -Recurse -File)
$sizeMb = [math]::Round(($filesInContext | Measure-Object Length -Sum).Sum / 1MB, 1)

Write-Host "AFRA build context ready: $ContextPath"
Write-Host "files=$($filesInContext.Count) sizeMB=$sizeMb"
$global:LASTEXITCODE = 0
Write-Output $ContextPath