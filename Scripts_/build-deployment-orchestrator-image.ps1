param(
    [string]$RegistryName = "korenetsacr",
    [string]$ImageName = "deploymentorchestrator",
    [string]$Tag = "7.7.7",
    [switch]$NoPush,
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Write-Info {
    param([string]$Message)

    Write-Host "[INFO] $Message" -ForegroundColor Yellow
}

function Write-Ok {
    param([string]$Message)

    Write-Host "[OK]   $Message" -ForegroundColor Green
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$dockerfile = Join-Path $repoRoot "DeploymentOrchestrator.Module/Dockerfile"

if (-not (Test-Path -LiteralPath $dockerfile)) {
    throw "Dockerfile not found at $dockerfile"
}

$imageRef = "$ImageName`:$Tag"
$acrArgs = @(
    "acr", "build",
    "--registry", $RegistryName,
    "--image", $imageRef,
    "--file", $dockerfile,
    "--platform", "linux/amd64"
)

if ($NoPush) {
    $acrArgs += "--no-push"
}

$acrArgs += $repoRoot

Write-Info "Building $imageRef in ACR $RegistryName from $dockerfile"

if ($DryRun) {
    Write-Host ("az " + ($acrArgs -join " "))
    return
}

$account = az account show 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Azure CLI is not authenticated. Run 'az login' first."
}

az @acrArgs
if ($LASTEXITCODE -ne 0) {
    throw "ACR build failed for $imageRef"
}

Write-Ok "ACR build completed for $imageRef"