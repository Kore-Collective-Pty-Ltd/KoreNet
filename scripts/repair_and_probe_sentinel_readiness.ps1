#Requires -Version 7.0
param(
    [string]$Namespace = 'default',
    [string]$ApiBaseUrl = 'https://api.korenet.cloud',
    [string]$SentinelApiUrl = 'https://sentinel-api.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [switch]$SkipRollout
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root

function Invoke-KubectlPatch {
    param([string]$Kind, [string]$Name, [string]$PatchFile, [string]$Ns = $Namespace)
    if (-not (Test-Path $PatchFile)) { return }
    Write-Host "Patching $Kind/$Name..." -ForegroundColor Yellow
    kubectl patch $Kind $Name -n $Ns --type=json --patch-file $PatchFile 2>$null
}

Write-Host "`n=== Sentinel deploy ===" -ForegroundColor Cyan

kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/korenet-sentinel-omniview-live-monitor-services.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-live-monitor-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-omniview-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-endpoints-bridge.yaml')
& (Join-Path $Root 'deploy/k8s/sentinel/Sync-SentinelEnforceBridge.ps1')
kubectl apply -f (Join-Path $Root 'deploy/k8s/api/korenet-api-dotnet-externalname-bridge.yaml')

foreach ($deploy in @('sentinel-omniview', 'sentinel-live-monitor')) {
    $first = kubectl get deployment $deploy -n $Namespace -o jsonpath='{.spec.template.spec.containers[0].name}' 2>$null
    if ($first -eq 'african-ai-sidecar') {
        $patch = if ($deploy -eq 'sentinel-live-monitor') { 'sentinel-live-monitor-remove-sidecar.json' } else { 'sentinel-omniview-remove-sidecar.json' }
        Invoke-KubectlPatch deployment $deploy (Join-Path $Root "_cluster_patches/$patch")
    }
    $bind = if ($deploy -eq 'sentinel-live-monitor') { 'sentinel-live-monitor-bind-http.json' } else { 'sentinel-omniview-bind-http.json' }
    Invoke-KubectlPatch deployment $deploy (Join-Path $Root "_cluster_patches/$bind")
}

Invoke-KubectlPatch service sentinelcli (Join-Path $Root '_cluster_patches/sentinelcli-service-ports.json')
Invoke-KubectlPatch ingress sentinelcli (Join-Path $Root '_cluster_patches/sentinelcli-ingress-http.json')
Invoke-KubectlPatch ingress sentinel-omniview (Join-Path $Root '_cluster_patches/sentinel-omniview-ingress-http.json')
Invoke-KubectlPatch ingress sentinel-live-monitor (Join-Path $Root '_cluster_patches/sentinel-live-monitor-ingress-http.json')

kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-default-deployment.yaml')
Invoke-KubectlPatch service korenet-sentinel-enforce (Join-Path $Root '_cluster_patches/sentinel-enforce-service-http-port.json')
Invoke-KubectlPatch service korenet-sentinel-enforce (Join-Path $Root '_cluster_patches/sentinel-enforce-service-grpc-port.json')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-web-host-alias-ingress.yaml')

$bearer = $null
if (Get-Command az -ErrorAction SilentlyContinue) {
    $bearer = az keyvault secret show --vault-name koreconfigsa --name SENTINEL-BEARER --query value -o tsv 2>$null
}
$modeBody = @{ mode = 'Autonomous'; requestedBy = 'sentinel-deploy'; reason = 'Fleet readiness arm' } | ConvertTo-Json
$headers = @{ 'Content-Type' = 'application/json'; 'X-Correlation-Id' = "SENTINEL-ARM-$(Get-Date -Format 'yyyyMMddHHmmss')" }
if ($bearer) { $headers['Authorization'] = "Bearer $bearer" }
foreach ($base in @('http://sentinel-api.default.svc.cluster.local', 'http://korenet-sentinel.default.svc.cluster.local')) {
    try {
        $r = Invoke-RestMethod -Method Post -Uri "$base/api/v1/sentinel/mode" -Headers $headers -Body $modeBody -TimeoutSec 20
        Write-Host "Armed Autonomous via $base -> $($r.newMode)" -ForegroundColor Green
        break
    } catch { Write-Host "Mode set via $base skipped" -ForegroundColor DarkGray }
}

if (-not $SkipRollout) {
    foreach ($d in @('sentinel-omniview', 'sentinel-live-monitor', 'sentinelcli', 'korenet-sentinel-enforce', 'korenet-sentinel')) {
        if (kubectl get deployment $d -n $Namespace 2>$null) {
            kubectl rollout restart deployment/$d -n $Namespace | Out-Null
            kubectl rollout status deployment/$d -n $Namespace --timeout=420s
        }
    }
}

Write-Host "`nIn-cluster probes:" -ForegroundColor Cyan
$probe = 'for u in "http://sentinel-live-monitor.default.svc.cluster.local/health/live" "http://sentinel-omniview.default.svc.cluster.local/health/live" "http://korenet-sentinel.default.svc.cluster.local/health" "http://sentinelcli.default.svc.cluster.local/health/live" "http://korenet-sentinel-enforce.default.svc.cluster.local/health"; do code=$(curl -sS -m 8 -o /tmp/b -w "%{http_code}" "$u" || echo 000); echo "$u -> $code"; done'
kubectl run sentinel-probe --rm -i --restart=Never --image=curlimages/curl:latest -n default -- sh -c $probe 2>$null

Write-Host "`nPublic HTTPS probes:" -ForegroundColor Cyan
$publicUrls = @(
    'https://sentinel.korenet.cloud/health',
    'https://sentinel-api.korenet.cloud/health',
    'https://sentinelcli.korenet.cloud/health/live',
    'https://sentinel-live-monitor.korenet.cloud/health/live',
    'https://sentinel-omniview.korenet.cloud/health',
    'https://sentinel-enforce.korenet.cloud/health'
)
$pass = 0
foreach ($url in $publicUrls) {
    try {
        $r = Invoke-WebRequest -Uri $url -TimeoutSec 20 -UseBasicParsing
        if ($r.StatusCode -ge 200 -and $r.StatusCode -lt 400) { $pass++; Write-Host "  [PASS] $url" -ForegroundColor Green }
        else { Write-Host "  [FAIL] $url HTTP $($r.StatusCode)" -ForegroundColor Red }
    } catch {
        Write-Host "  [FAIL] $url $($_.Exception.Message)" -ForegroundColor Red
    }
}
Write-Host "Public health: $pass/$($publicUrls.Count)" -ForegroundColor $(if ($pass -eq $publicUrls.Count) { 'Green' } else { 'Yellow' })

Write-Host "`nDone." -ForegroundColor Green
