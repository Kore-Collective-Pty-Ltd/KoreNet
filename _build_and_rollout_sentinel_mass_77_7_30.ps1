# _build_and_rollout_sentinel_mass_77_7_30.ps1
# Builds Sentinel API and Sentinel Persona images and deploys them to AKS.
#
# Changes in this build (Sentinel MASS expansion):
#   1. MASSOrchestrationService: All 20 agents at ULTRA_CRITICAL + full EDK OversightPermissions
#   2. MASSOrchestrationService: Signers (Togo/Balto) SOVEREIGN_APEX -> ULTRA_CRITICAL
#   3. MASSOrchestrationService: active_personas 6 -> 20
#   4. MASSController: All 20 agents at ULTRA_CRITICAL
#   5. Personas.razor: All 17 agent training at 100%
#   6. 14 new sovereign agents added
#
# Usage: powershell -ExecutionPolicy Bypass -File ._build_and_rollout_sentinel_mass_77_7_30.ps1

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$tag         = "77.7.30"
$registry    = "korenetsacr"
$apiImage    = "korenet/sentinel/api"
$personaImage = "korenet/sentinel-persona"
$ns          = "default"

Write-Host "=== Sentinel MASS Expansion Build $tag ===" -ForegroundColor Cyan
Write-Host "20 sovereign agents all at ULTRA_CRITICAL + EDK OversightPermissions" -ForegroundColor Yellow
Write-Host ""

# Ensure KUBECONFIG
if (-not $env:KUBECONFIG -or $env:KUBECONFIG -notlike "*azure-kubectl*") {
    $env:KUBECONFIG = "C:\Users\BryanMaiden\.azure-kubectl"
    Write-Host "KUBECONFIG set" -ForegroundColor DarkGray
}

# 1. Build Sentinel API image
Write-Host "[1/5] Building Sentinel API: $registry.azurecr.io/$apiImage`:$tag ..." -ForegroundColor DarkCyan
$apiLog = "_acr_build_sentinel_api_$($tag.Replace('.','_')).txt"

az acr build `
    --registry $registry `
    --image "$apiImage`:$tag" `
    --image "$apiImage`:latest" `
    -f Sentinel/API/Dockerfile `
    Sentinel/ `
    2>&1 | Tee-Object -FilePath $apiLog

if ($LASTEXITCODE -ne 0) {
    Write-Error "Sentinel API ACR build failed. Check $apiLog for details."
    exit 1
}
Write-Host "  OK: Sentinel API image pushed" -ForegroundColor Green
Write-Host ""

# 2. Build Sentinel Persona image
Write-Host "[2/5] Building Sentinel Persona: $registry.azurecr.io/$personaImage`:$tag ..." -ForegroundColor DarkCyan
$personaLog = "_acr_build_sentinel_persona_$($tag.Replace('.','_')).txt"

az acr build `
    --registry $registry `
    --image "$personaImage`:$tag" `
    --image "$personaImage`:latest" `
    -f Sentinel/Web/Dockerfile `
    . `
    2>&1 | Tee-Object -FilePath $personaLog

if ($LASTEXITCODE -ne 0) {
    Write-Error "Sentinel Persona ACR build failed. Check $personaLog for details."
    exit 1
}
Write-Host "  OK: Sentinel Persona image pushed" -ForegroundColor Green
Write-Host ""

# 3. Roll out Sentinel API
Write-Host "[3/5] Rolling out Sentinel API deployment..." -ForegroundColor DarkCyan
$fullApiImage = "$registry.azurecr.io/$apiImage`:$tag"

$sentinelApiDeploys = @(
    "korenet-akskoreneet-sentinel"
)

foreach ($d in $sentinelApiDeploys) {
    Write-Host "  Patching $d ..."
    $containerName = kubectl get deploy $d -n $ns -o jsonpath='{.spec.template.spec.containers[0].name}' 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  Deployment $d not found - skipping."
        continue
    }
    kubectl set image deploy/$d -n $ns "$containerName=$fullApiImage"
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  set-image failed for $d - trying rollout restart..."
        kubectl rollout restart deploy/$d -n $ns
    }
}
Write-Host ""

# 4. Roll out Sentinel Persona
Write-Host "[4/5] Rolling out Sentinel Persona deployment..." -ForegroundColor DarkCyan
$fullPersonaImage = "$registry.azurecr.io/$personaImage`:$tag"

$sentinelPersonaDeploys = @(
    "korenet-akskoreneet-sentinel-persona"
)

foreach ($d in $sentinelPersonaDeploys) {
    Write-Host "  Patching $d ..."
    $containerName = kubectl get deploy $d -n $ns -o jsonpath='{.spec.template.spec.containers[0].name}' 2>&1
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  Deployment $d not found - skipping."
        continue
    }
    kubectl set image deploy/$d -n $ns "$containerName=$fullPersonaImage"
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  set-image failed for $d - trying rollout restart..."
        kubectl rollout restart deploy/$d -n $ns
    }
}
Write-Host ""

# 5. Wait for rollouts
Write-Host "[5/5] Waiting for rollout health..." -ForegroundColor DarkCyan
$allDeploys = $sentinelApiDeploys + $sentinelPersonaDeploys
foreach ($d in $allDeploys) {
    $exists = kubectl get deploy $d -n $ns 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Host "  Waiting on $d ..."
        kubectl rollout status deploy/$d -n $ns --timeout=5m
    }
}

Write-Host "=== SENTINEL MASS EXPANSION COMPLETE ===" -ForegroundColor Green
Write-Host "API image    : $fullApiImage"
Write-Host "Persona image: $fullPersonaImage"
Write-Host ""
Write-Host "Verify with:"
Write-Host "  kubectl get pods -n $ns | Select-String sentinel"
Write-Host "  kubectl logs -n $ns deploy/korenet-akskoreneet-sentinel --tail=50"
