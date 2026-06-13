#Requires -Version 7.0
<#
.SYNOPSIS
  Remediate Sentinel ingress/service drift and probe fleet + public health endpoints.

.DESCRIPTION
  Applies cluster patches for:
  - sentinel-omniview / sentinel-live-monitor CRM sidecar removal
  - sentinelcli service port + ingress HTTP protocol
  - sentinel-enforce deployment in default (orphaned Service/Ingress)
  - sentinelweb.korenet.cloud legacy hostname alias

  Probes public HTTPS health and fleet governance (GovernanceProbeKey from
  KoreNet API config / koreconfigsa Fleet__GovernanceProbeKey wiring:
  sovereign-fleet-readiness).
#>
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
    param(
        [string]$Kind,
        [string]$Name,
        [string]$PatchFile,
        [string]$Ns = $Namespace
    )
    Write-Host "Patching $Kind/$Name from $(Split-Path $PatchFile -Leaf)..." -ForegroundColor Yellow
    kubectl patch $Kind $Name -n $Ns --type=json --patch-file $PatchFile
    if ($LASTEXITCODE -ne 0) { throw "Patch failed for $Kind/$Name ($PatchFile)" }
}

function Test-HttpOk {
    param([string]$Url, [string]$Label)
    try {
        $resp = Invoke-WebRequest -Uri $Url -TimeoutSec 20 -UseBasicParsing
        Write-Host "  [PASS] $Label -> HTTP $($resp.StatusCode)" -ForegroundColor Green
        return $true
    }
    catch {
        $code = $_.Exception.Response.StatusCode.value__
        Write-Host "  [FAIL] $Label -> HTTP $code" -ForegroundColor Red
        return $false
    }
}

Write-Host "`n=== Sentinel remediation ===" -ForegroundColor Cyan

Write-Host "`n--- Sidecar removal (CRM portal mis-injection) ---" -ForegroundColor Cyan
foreach ($deploy in @('sentinel-omniview', 'sentinel-live-monitor')) {
    $first = kubectl get deployment $deploy -n $Namespace -o jsonpath='{.spec.template.spec.containers[0].name}' 2>$null
    if ($first -eq 'african-ai-sidecar') {
        $patchFile = if ($deploy -eq 'sentinel-live-monitor') {
            Join-Path $Root '_cluster_patches/sentinel-live-monitor-remove-sidecar.json'
        } else {
            Join-Path $Root '_cluster_patches/sentinel-omniview-remove-sidecar.json'
        }
        Invoke-KubectlPatch -Kind deployment -Name $deploy -PatchFile $patchFile
    }
    else {
        Write-Host "Skipping $deploy (first container is '$first', not african-ai-sidecar)" -ForegroundColor DarkGray
    }
}

Write-Host "`n--- sentinelcli service + ingress ---" -ForegroundColor Cyan
Invoke-KubectlPatch -Kind service -Name sentinelcli -PatchFile (Join-Path $Root '_cluster_patches/sentinelcli-service-ports.json')
Invoke-KubectlPatch -Kind ingress -Name sentinelcli -PatchFile (Join-Path $Root '_cluster_patches/sentinelcli-ingress-http.json')

Write-Host "`n--- sentinel-enforce default deployment ---" -ForegroundColor Cyan
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-enforce-default-deployment.yaml')
Invoke-KubectlPatch -Kind service -Name korenet-sentinel-enforce -PatchFile (Join-Path $Root '_cluster_patches/sentinel-enforce-service-grpc-port.json')

Write-Host "`n--- sentinelweb legacy hostname alias ---" -ForegroundColor Cyan
kubectl apply -f (Join-Path $Root 'deploy/k8s/sentinel/sentinel-web-host-alias-ingress.yaml')

if (-not $SkipRollout) {
    Write-Host "`n--- Rollouts ---" -ForegroundColor Cyan
    foreach ($deploy in @('sentinel-omniview', 'sentinel-live-monitor', 'sentinelcli', 'korenet-sentinel-enforce')) {
        if (kubectl get deployment $deploy -n $Namespace 2>$null) {
            kubectl rollout restart deployment/$deploy -n $Namespace | Out-Null
            kubectl rollout status deployment/$deploy -n $Namespace --timeout=600s
        }
    }
}

Write-Host "`n--- Public health probes ---" -ForegroundColor Cyan
$checks = @(
    @{ Url = 'https://sentinel.korenet.cloud/health'; Label = 'sentinel core' },
    @{ Url = 'https://sentinel-api.korenet.cloud/health'; Label = 'sentinel-api' },
    @{ Url = 'https://sentinel-krpt.korenet.cloud/health'; Label = 'sentinel-krpt' },
    @{ Url = 'https://sentinel-web.korenet.cloud/health'; Label = 'sentinel-web' },
    @{ Url = 'https://sentinelweb.korenet.cloud/health'; Label = 'sentinelweb alias' },
    @{ Url = 'https://sentinel-enforce.korenet.cloud/health'; Label = 'sentinel-enforce' },
    @{ Url = 'https://sentinel-omniview.korenet.cloud/health'; Label = 'sentinel-omniview' },
    @{ Url = 'https://sentinel-live-monitor.korenet.cloud/health'; Label = 'sentinel-live-monitor' },
    @{ Url = 'https://sentinelcli.korenet.cloud/health/live'; Label = 'sentinelcli' },
    @{ Url = 'https://sentinel-dashboard.korenet.cloud/health'; Label = 'sentinel-dashboard' }
)
$passed = 0
foreach ($c in $checks) {
    if (Test-HttpOk -Url $c.Url -Label $c.Label) { $passed++ }
}
Write-Host "Public checks: $passed/$($checks.Count) passed" -ForegroundColor $(if ($passed -eq $checks.Count) { 'Green' } else { 'Yellow' })

Write-Host "`n--- Fleet governance (Sentinel heartbeat) ---" -ForegroundColor Cyan
$headers = @{
    'X-Correlation-Id'   = "SENTINEL-REMEDIATE-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
    'X-Governance-Probe' = $GovernanceProbeKey
}
try {
    $gov = Invoke-RestMethod -Uri "$ApiBaseUrl/api/v1/fleet/governance/agents" -Headers $headers -TimeoutSec 30
    $sentinel = $gov.agents | Where-Object { $_.agentId -eq 'sentinel' } | Select-Object -First 1
    if ($sentinel) {
        $stale = [bool]$sentinel.stale
        Write-Host "  Sentinel lastHeartbeat=$($sentinel.lastHeartbeat) stale=$stale status=$($sentinel.status)" -ForegroundColor $(if ($stale) { 'Yellow' } else { 'Green' })
    }
    else {
        Write-Host '  [WARN] Sentinel agent not returned from governance query' -ForegroundColor Yellow
    }
}
catch {
    Write-Host "  [WARN] Fleet governance probe failed: $($_.Exception.Message)" -ForegroundColor Yellow
}

Write-Host "`nDone." -ForegroundColor Green
