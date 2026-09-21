# Deploy KoreNet API with sovereign global stack tag to production AKS (korenet-api + korenet-korenet-api).
param(
    [string]$Tag = "sov-full-remediation-20260525",
    [string]$Registry = "korenetsacr.azurecr.io",
    [string]$ImageName = "korenet-api",
    [string]$Namespace = "default",
    [string[]]$Deployments = @("korenet-api", "korenet-korenet-api"),
    [string]$HelmChart = "Infrastructure/helm/KoreNet-umbrella/charts/korenet-api"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

# SovereignGlobalStackController + SovereignStackExceptionMiddleware must be tracked/committed
# before build, or the image will miss live-handshake/proof-of-truth routes.
$required = @(
    "KoreNet.API/Controllers/SovereignGlobalStackController.cs",
    "KoreNet.API/Controllers/KipLiveSequenceController.cs",
    "KoreNet.API/Services/KipLiveSequenceRunner.cs",
    "KoreNet.API/Infrastructure/SovereignStackExceptionMiddleware.cs"
)
foreach ($f in $required) {
    if (-not (Test-Path (Join-Path $RepoRoot $f))) {
        throw "Missing required file for sovereign global stack image: $f"
    }
}

$FullImage = "${Registry}/${ImageName}:${Tag}"
Write-Host "Building $FullImage ..."
docker build -f KoreNet.API/Dockerfile -t $FullImage .
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "Pushing $FullImage ..."
docker push $FullImage
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$ValuesFile = Join-Path (Join-Path $RepoRoot $HelmChart) "values.yaml"
if (Test-Path $ValuesFile) {
    (Get-Content $ValuesFile -Raw) -replace 'tag: sovereign-[^\r\n]+', "tag: $Tag" | Set-Content $ValuesFile -NoNewline
}

foreach ($Deployment in $Deployments) {
    $exists = kubectl get deployment $Deployment -n $Namespace -o name 2>$null
    if (-not $exists) {
        Write-Warning "Deployment $Deployment not found in $Namespace - skipping rollout"
        continue
    }

    Write-Host "Rolling out $Deployment in $Namespace ..."
    $containerName = if ($Deployment -eq "korenet-korenet-api") { "korenet-korenet-api" } else { "korenet-api" }
    kubectl set image "deployment/$Deployment" "${containerName}=$FullImage" -n $Namespace
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    kubectl rollout status "deployment/$Deployment" -n $Namespace --timeout=300s
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

    kubectl set env "deployment/$Deployment" -n $Namespace `
        KORENET_SOVEREIGN_STACK_OVERRIDE_ENABLED=true `
        KORENET_QUANTUM_SOVEREIGN_OVERRIDE_ENABLED=true `
        KORENET_MTLS_SUPERADMIN_OVERRIDE_ENABLED=true `
        --overwrite
}

Write-Host ('Deploy complete: ' + $FullImage + ' deployments=' + ($Deployments -join ','))
