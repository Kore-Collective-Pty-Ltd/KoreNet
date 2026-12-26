Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$k   = 'C:\Users\BryanMaiden\.kube\kubectl.exe'
$az  = 'C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd'
$reg = "korenetsacr"
$ns  = "default"

function KubeDeploy([string]$deploy, [string]$image) {
    Write-Host "  [$deploy] -> $image" -ForegroundColor Yellow
    $exists = & $k get deployment $deploy -n $ns --ignore-not-found -o name 2>&1
    if (-not $exists) { Write-Host "  [$deploy] not found - skipping" -ForegroundColor DarkGray; return }
    $cname = & $k get deploy $deploy -n $ns -o "jsonpath={.spec.template.spec.containers[0].name}" 2>&1
    & $k set image deploy/$deploy -n $ns "${cname}=${image}" 2>&1 | Write-Host
}

# ============================================================
# 1. Roll out korenet-api to 77.7.29
# ============================================================
Write-Host "`n=== [1/5] korenet-api -> korenetsacr.azurecr.io/korenet-api:77.7.29 ===" -ForegroundColor Cyan
$apiImg = "$reg.azurecr.io/korenet-api:77.7.29"
KubeDeploy "korenet-api" $apiImg
KubeDeploy "kore-orch"   $apiImg
KubeDeploy "fabric-data" $apiImg

Write-Host ""

# ============================================================
# 2. Apply benjii manifest
# ============================================================
Write-Host "=== [2/5] Applying benjii manifest ===" -ForegroundColor Cyan
& $k apply -f C:\Code\KoreNet\KoreNet\_manifests\benjii.yaml -n $ns 2>&1 | Write-Host
Write-Host ""

# ============================================================
# 3. Build Sentinel Persona 77.7.30 (if not in ACR)
# ============================================================
Write-Host "=== [3/5] Checking/Building korenet/sentinel-persona:77.7.30 ===" -ForegroundColor Cyan
$personaTags = & $az acr repository show-tags --name $reg --repository "korenet/sentinel-persona" --output tsv 2>&1
if ($personaTags -notcontains "77.7.30") {
    Write-Host "  Building korenet/sentinel-persona:77.7.30 via ACR..." -ForegroundColor DarkCyan
    & $az acr build --registry $reg --image "korenet/sentinel-persona:77.7.30" --image "korenet/sentinel-persona:latest" -f Sentinel/Web/Dockerfile . 2>&1 | Tee-Object -FilePath C:\Code\KoreNet\KoreNet\_acr_build_sentinel_persona_77_7_30.txt
    if ($LASTEXITCODE -ne 0) { Write-Warning "Sentinel Persona build failed - check log"; }
    else { Write-Host "  Build OK" -ForegroundColor Green }
} else {
    Write-Host "  korenet/sentinel-persona:77.7.30 already in ACR - skipping build" -ForegroundColor Green
}
Write-Host ""

# ============================================================
# 4. Roll out Sentinel API and Persona
# ============================================================
Write-Host "=== [4/5] Rolling out Sentinel API -> korenet/sentinel/api:77.7.30 ===" -ForegroundColor Cyan
$sentinelApiImg     = "$reg.azurecr.io/korenet/sentinel/api:77.7.30"
$sentinelPersonaImg = "$reg.azurecr.io/korenet/sentinel-persona:77.7.30"

# Sentinel API deployments
foreach ($d in @("sentinel-api", "korenet-akskoreneet-sentinel", "korenet-sentinel", "sentinelcli")) {
    KubeDeploy $d $sentinelApiImg
}

Write-Host ""
Write-Host "=== Sentinel Persona ===" -ForegroundColor Cyan
foreach ($d in @("sentinel-persona", "korenet-sentinel-persona", "korenet-akskoreneet-sentinel-persona", "sentinel-persona-sentinel-persona")) {
    KubeDeploy $d $sentinelPersonaImg
}

Write-Host ""

# ============================================================
# 5. Wait for rollouts
# ============================================================
Write-Host "=== [5/5] Waiting for rollouts ===" -ForegroundColor Cyan
foreach ($d in @("korenet-api", "sentinel-api")) {
    $exists = & $k get deployment $d -n $ns --ignore-not-found -o name 2>&1
    if ($exists) {
        Write-Host "  Waiting $d..." -ForegroundColor DarkGray
        & $k rollout status deploy/$d -n $ns --timeout=300s 2>&1 | Write-Host
    }
}

Write-Host ""
Write-Host "=== Deployment complete ===" -ForegroundColor Green
& $k get deployments -n $ns 2>&1 | Select-String "korenet-api|sentinel-api|sentinel-persona" | Write-Host
