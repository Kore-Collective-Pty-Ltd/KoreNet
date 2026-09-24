#Requires -Version 7.0
<#
.SYNOPSIS
  Action outstanding fleet ops: KoreSafe, banking ingress, Sentinel/GBCC/KORS repair, visibility batch.
#>
param(
    [switch]$SkipCluster,
    [switch]$SkipVisibility,
    [switch]$SkipEthJobs,
    [switch]$SkipRollout
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root
$CorrelationId = "OUTSTANDING-OPS-$(Get-Date -Format 'yyyyMMddHHmmss')"
Write-Host "=== Action all outstanding ops ($CorrelationId) ===" -ForegroundColor Cyan

# The module k8s.yaml manifests are templates. kubectl records the file verbatim in
# last-applied-configuration, so applying one raw sets the placeholder as the literal
# value - koresafe-sa still carries "${WORKLOAD_IDENTITY_CLIENT_ID}" there from a
# previous run of this script, which breaks workload-identity federation.
function Invoke-ManifestApply {
    param([Parameter(Mandatory)][string]$Path)

    $placeholders = [regex]::Matches((Get-Content -Raw -LiteralPath $Path), '\$\{[A-Za-z_][A-Za-z0-9_]*\}') |
        ForEach-Object { $_.Value } | Sort-Object -Unique
    if ($placeholders) {
        throw ("Refusing to apply {0}: unsubstituted placeholder(s) {1}. " -f $Path, ($placeholders -join ', ')) +
            'Render the manifest with real values first; applying it raw stores the placeholder literally ' +
            'and replaces the live pod template.'
    }

    kubectl apply -f $Path
    if ($LASTEXITCODE -ne 0) { throw "kubectl apply failed for $Path" }
}

if (-not $SkipCluster) {
    if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
        Write-Warning 'kubectl not found; skipping cluster steps'
    } else {
        kubectl cluster-info 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            Write-Warning 'kubectl not authenticated (run az login + kubelogin); skipping cluster steps'
        } else {
            Write-Host "`n[1/6] KoreSafe wallet rollout..." -ForegroundColor Yellow
            if (Test-Path (Join-Path $Root 'KoreSafe.Module/k8s.yaml')) {
                Invoke-ManifestApply (Join-Path $Root 'KoreSafe.Module/k8s.yaml')
                kubectl set image deployment/koresafe koresafe=korenetsacr.azurecr.io/koresafe:7.7.8 -n default 2>$null
                kubectl rollout status deployment/koresafe -n default --timeout=180s 2>$null
            }

            Write-Host "`n[2/6] Banking portal ingress..." -ForegroundColor Yellow
            if (Test-Path (Join-Path $Root 'services/banking-portal/k8s.yaml')) {
                Invoke-ManifestApply (Join-Path $Root 'services/banking-portal/k8s.yaml')
            }

            Write-Host "`n[3/6] FastAPI gateway (live GBCC/Sentinel proxy)..." -ForegroundColor Yellow
            if (Test-Path (Join-Path $Root 'api/fastapi/deployment.yaml')) {
                Invoke-ManifestApply (Join-Path $Root 'api/fastapi/deployment.yaml')
                kubectl set env deployment/korenet-fastapi -n default `
                    KORENET_API_UPSTREAM=http://korenet-korenet-api.korenet.svc.cluster.local:8080 2>$null
                if (-not $SkipRollout) {
                    kubectl rollout restart deployment/korenet-fastapi -n default 2>$null
                    kubectl rollout status deployment/korenet-fastapi -n default --timeout=300s 2>$null
                }
            }

            Write-Host "`n[4/6] Sentinel enforce..." -ForegroundColor Yellow
            if (Test-Path (Join-Path $Root 'deploy/k8s/sentinel/ensure-sentinel-enforce-replicas.ps1')) {
                & (Join-Path $Root 'deploy/k8s/sentinel/ensure-sentinel-enforce-replicas.ps1')
            }

            Write-Host "`n[5/6] GBCC + Sentinel control-plane repair..." -ForegroundColor Yellow
            & (Join-Path $Root 'Scripts/repair_and_probe_gbcc_sentinel_control_plane.ps1') -SkipRollout:$SkipRollout

            Write-Host "`n[6/6] Full fleet sovereign stack deploy..." -ForegroundColor Yellow
            if (Test-Path (Join-Path $Root 'Scripts/Deploy-FullFleetSovereignStack.ps1')) {
                & (Join-Path $Root 'Scripts/Deploy-FullFleetSovereignStack.ps1') -SkipTeamsPublish
            }
        }
    }
}

if (-not $SkipVisibility) {
    Write-Host "`nPortal visibility batch..." -ForegroundColor Yellow
    kubectl cluster-info 2>$null | Out-Null
    if ($LASTEXITCODE -eq 0) {
        & (Join-Path $Root 'Scripts/finalize_portal_visibility_batch.ps1')
    } else {
        Write-Warning 'Skipping visibility batch (kubectl unavailable)'
    }
}

Write-Host "`nDone. CorrelationId: $CorrelationId" -ForegroundColor Green
