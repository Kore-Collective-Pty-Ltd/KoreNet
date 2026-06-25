#Requires -Version 7.0
param(
    [string]$Namespace = 'default',
    [string]$ApiBaseUrl = 'https://api.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [switch]$SkipRollout
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root

function Invoke-KubectlPatch {
    param([string]$Kind, [string]$Name, [string]$PatchFile, [string]$Ns = $Namespace)
    if (-not (Test-Path $PatchFile)) { return }
    if (-not (kubectl get $Kind $Name -n $Ns 2>$null)) { return }
    Write-Host "Patching $Kind/$Name..." -ForegroundColor Yellow
    kubectl patch $Kind $Name -n $Ns --type=json --patch-file $PatchFile 2>$null
}

Write-Host "`n=== Sentinel + fleet governance repair ===" -ForegroundColor Cyan

kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/korenet-sentinel-omniview-live-monitor-services.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-live-monitor-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-omniview-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/api/korenet-api-dotnet-externalname-bridge.yaml')

kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/korenet-sentinel-omniview-live-monitor-services.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-live-monitor-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-omniview-externalname-bridge.yaml')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-endpoints-bridge.yaml')
& (Join-Path $Root 'deploy/k8s/sentinel/Sync-SentinelEnforceBridge.ps1')
kubectl apply -f (Join-Path $Root 'deploy/k8s/api/korenet-api-dotnet-externalname-bridge.yaml')

foreach ($deploy in @('sentinel-omniview', 'sentinel-live-monitor', 'korenet-sentinel-enforce')) {
    if (kubectl get deployment $deploy -n $Namespace 2>$null) {
        kubectl scale deployment/$deploy -n $Namespace --replicas=0 | Out-Null
    }
}

foreach ($deploy in @('sentinel-omniview', 'sentinel-live-monitor')) {
    $first = kubectl get deployment $deploy -n $Namespace -o jsonpath='{.spec.template.spec.containers[0].name}' 2>$null
    if ($first -eq 'african-ai-sidecar') {
        $patch = if ($deploy -eq 'sentinel-live-monitor') { 'sentinel-live-monitor-remove-sidecar.json' } else { 'sentinel-omniview-remove-sidecar.json' }
        Invoke-KubectlPatch deployment $deploy (Join-Path $Root "_cluster_patches/$patch")
foreach ($deploy in @('sentinel-omniview', 'sentinel-live-monitor', 'korenet-sentinel-enforce')) {
    if (kubectl get deployment $deploy -n $Namespace 2>$null) {
        kubectl scale deployment/$deploy -n $Namespace --replicas=0 | Out-Null
    }
}

Invoke-KubectlPatch service sentinelcli (Join-Path $Root '_cluster_patches/sentinelcli-service-ports.json')
foreach ($ingressPatch in @(
    @{ Name = 'sentinelcli'; File = 'sentinelcli-ingress-http.json' },
    @{ Name = 'sentinel-omniview'; File = 'sentinel-omniview-ingress-http.json' },
    @{ Name = 'sentinel-live-monitor'; File = 'sentinel-live-monitor-ingress-http.json' },
    @{ Name = 'korenet-sentinel'; File = 'korenet-sentinel-ingress-http.json' },
    @{ Name = 'sentinel-api'; File = 'sentinel-api-ingress-http.json' },
    @{ Name = 'sentinel-dashboard'; File = 'sentinel-dashboard-ingress-http.json' },
    @{ Name = 'sentinel-web'; File = 'sentinel-web-ingress-http.json' },
    @{ Name = 'korenet-sentinel-enforce'; File = 'korenet-sentinel-enforce-ingress-http.json' }
)) {
    Invoke-KubectlPatch ingress $ingressPatch.Name (Join-Path $Root "_cluster_patches/$($ingressPatch.File)")
}

$sentinelIngresses = @(
    'korenet-sentinel', 'korenet-sentinel-enforce', 'korenet-sentinel-grpc',
    'korenet-sentinel-ledger-finality', 'korenet-sentinel-persona', 'koresentinel',
    'sentinel-api', 'sentinel-dashboard', 'sentinel-forceclear-engine',
    'sentinel-forceclear-service', 'sentinel-inbound-worker', 'sentinel-krpt-api',
    'sentinel-live-monitor', 'sentinel-omniview', 'sentinel-web',
    'sentinel-web-legacy-alias', 'sentinelcli'
)
foreach ($ingressName in $sentinelIngresses) {
    if (-not (kubectl get ingress $ingressName -n $Namespace 2>$null)) { continue }
    kubectl annotate ingress $ingressName -n $Namespace --overwrite `
        nginx.ingress.kubernetes.io/enable-modsecurity=false `
        nginx.ingress.kubernetes.io/auth-url- `
        nginx.ingress.kubernetes.io/auth-snippet- `
        nginx.ingress.kubernetes.io/auth-response-headers- 2>$null | Out-Null
}

$sentinelIngresses = @(
    'korenet-sentinel', 'korenet-sentinel-enforce', 'korenet-sentinel-grpc',
    'korenet-sentinel-ledger-finality', 'korenet-sentinel-persona', 'koresentinel',
    'sentinel-api', 'sentinel-dashboard', 'sentinel-forceclear-engine',
    'sentinel-forceclear-service', 'sentinel-inbound-worker', 'sentinel-krpt-api',
    'sentinel-live-monitor', 'sentinel-omniview', 'sentinel-web',
    'sentinel-web-legacy-alias', 'sentinelcli'
)
foreach ($ingressName in $sentinelIngresses) {
    if (-not (kubectl get ingress $ingressName -n $Namespace 2>$null)) { continue }
    kubectl annotate ingress $ingressName -n $Namespace --overwrite `
        nginx.ingress.kubernetes.io/enable-modsecurity=false `
        nginx.ingress.kubernetes.io/auth-url- `
        nginx.ingress.kubernetes.io/auth-snippet- `
        nginx.ingress.kubernetes.io/auth-response-headers- 2>$null | Out-Null
}

# Bridge mode: manual Endpoints to korenet release (no local enforce pod).
Invoke-KubectlPatch service korenet-sentinel-enforce (Join-Path $Root '_cluster_patches/sentinel-enforce-service-http-port.json')
Invoke-KubectlPatch service korenet-sentinel-enforce (Join-Path $Root '_cluster_patches/sentinel-enforce-service-grpc-port.json')
& (Join-Path $Root 'deploy/k8s/sentinel/Sync-SentinelEnforceBridge.ps1')
if (kubectl get deployment korenet-sentinel-enforce -n $Namespace 2>$null) {
    kubectl scale deployment/korenet-sentinel-enforce -n $Namespace --replicas=0 | Out-Null
}
Start-Sleep -Seconds 5
& (Join-Path $Root 'deploy/k8s/sentinel/Sync-SentinelEnforceBridge.ps1')
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-web-host-alias-ingress.yaml')
kubectl apply -f (Join-Path $Root 'Infrastructure/k8s/ingress/api-sovereign-csharp-routes.yaml')
kubectl apply -f (Join-Path $Root 'Infrastructure/k8s/ingress/api-fleet-governance-routes.yaml')

Start-Sleep -Seconds 15

if (-not $SkipRollout) {
    foreach ($d in @('sentinelcli', 'korenet-sentinel')) {
        if (kubectl get deployment $d -n $Namespace 2>$null) {
            kubectl rollout restart deployment/$d -n $Namespace | Out-Null
            kubectl rollout status deployment/$d -n $Namespace --timeout=420s
        }
    }
}

Write-Host "`nIn-cluster probes:" -ForegroundColor Cyan
$clusterProbe = 'for u in http://sentinel-live-monitor.default.svc.cluster.local/health/live http://sentinel-omniview.default.svc.cluster.local/health/live http://korenet-sentinel.default.svc.cluster.local/health http://sentinelcli.default.svc.cluster.local/health/live http://korenet-sentinel-enforce.default.svc.cluster.local/health http://korenet-korenet-api.default.svc.cluster.local:8080/api/v1/fleet/governance/agents; do code=$(curl -sS -m 8 -o /tmp/b -w "%{http_code}" -H "X-Governance-Probe: sovereign-fleet-readiness" "$u" || echo 000); echo "$u -> $code"; done'
kubectl run sentinel-probe --rm -i --restart=Never --image=curlimages/curl:latest -n default -- sh -c $clusterProbe 2>$null

Write-Host "`nPublic HTTPS probes:" -ForegroundColor Cyan
$publicUrls = @(
    'https://sentinel.korenet.cloud/health',
    'https://sentinel-api.korenet.cloud/health',
    'https://sentinelcli.korenet.cloud/health/live',
    'https://sentinel-live-monitor.korenet.cloud/health/live',
    'https://sentinel-omniview.korenet.cloud/health',
    'https://sentinel-enforce.korenet.cloud/health',
    'https://sentinel-krpt.korenet.cloud/health',
    'https://sentinel-dashboard.korenet.cloud/health',
    'https://sentinel-web.korenet.cloud/',
    'https://sentinelweb.korenet.cloud/'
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

Write-Host "`nPublic HTTPS probes:" -ForegroundColor Cyan
$publicUrls = @(
    'https://sentinel.korenet.cloud/health',
    'https://sentinel-api.korenet.cloud/health',
    'https://sentinelcli.korenet.cloud/health/live',
    'https://sentinel-live-monitor.korenet.cloud/health/live',
    'https://sentinel-omniview.korenet.cloud/health',
    'https://sentinel-enforce.korenet.cloud/health',
    'https://sentinel-krpt.korenet.cloud/health',
    'https://sentinel-dashboard.korenet.cloud/health',
    'https://sentinel-web.korenet.cloud/',
    'https://sentinelweb.korenet.cloud/'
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
