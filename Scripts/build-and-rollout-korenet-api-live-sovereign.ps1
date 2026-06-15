# Build and rollout KoreNet.API live sovereign stack endpoints to AKS.
param(
    [string]$Tag = "live-sovereign-$(Get-Date -Format 'yyyyMMdd-HHmmss')",
    [string]$Registry = "korenetsacr.azurecr.io",
    [string]$ImageName = "korenet-api",
    [string]$Namespace = "korenet",
    [string[]]$Deployments = @("korenet-akskoreneet-korenet-api")
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

$required = @(
    "KoreNet.API/Helpers/ProductionEndpointHelper.cs",
    "KoreNet.API/Services/ProductionEndpointResolver.cs",
    "KoreNet.API/Services/GovernanceDaoQueryService.cs",
    "KoreNet.API/Controllers/SovereignGovernanceStatusController.cs"
)
foreach ($f in $required) {
    if (-not (Test-Path (Join-Path $RepoRoot $f))) {
        throw "Missing required file for live sovereign image: $f"
    }
}

$FullImage = "${Registry}/${ImageName}:${Tag}"
$RegistryName = ($Registry -replace '\.azurecr\.io$','')

Write-Host "Authenticating to ACR ($RegistryName) ..."
az acr login --name $RegistryName | Out-Null
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Building $FullImage ..."
docker build -f KoreNet.API/Dockerfile -t $FullImage .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Pushing $FullImage ..."
docker push $FullImage
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

foreach ($Deployment in $Deployments) {
    $exists = kubectl get deployment $Deployment -n $Namespace -o name 2>$null
    if (-not $exists) {
        Write-Warning "Deployment $Deployment not found in $Namespace - skipping rollout"
        continue
    }

    Write-Host "Rolling out $Deployment in $Namespace ..."
    kubectl set image "deployment/$Deployment" "korenet-api=$FullImage" -n $Namespace
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    kubectl rollout status "deployment/$Deployment" -n $Namespace --timeout=420s
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host "Deploy complete: $FullImage deployments=$($Deployments -join ',')"
