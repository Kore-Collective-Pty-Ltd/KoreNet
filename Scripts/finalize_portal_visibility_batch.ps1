#Requires -Version 7.0
<#
.SYNOPSIS
  Wire portal visibility config + API bridge env for customer-facing portals (no stub paths).
#>
param(
    [string]$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
    [string]$Namespace = 'default',
    [string]$PortalNamespace = 'korenet-portal',
    [string]$ApiBaseUrl = 'https://api.korenet.cloud'
)

$ErrorActionPreference = 'Stop'
Set-Location $Root

$visPath = Join-Path $Root 'korenet_portal/visibility_settlements.json'
if (-not (Test-Path $visPath)) {
    throw "Missing visibility config: $visPath"
}

Write-Host "Refreshing portal-visibility-settlements configmap..." -ForegroundColor Cyan
kubectl create namespace $PortalNamespace --dry-run=client -o yaml | kubectl apply -f - 2>$null
kubectl delete configmap portal-visibility-settlements -n $PortalNamespace --ignore-not-found 2>$null
kubectl create configmap portal-visibility-settlements `
    --from-file=visibility_settlements.json=$visPath `
    -n $PortalNamespace

$portalPatches = @(
    @{ Dep = 'customer-portal'; Patch = 'customer-portal-visibility-env.json' },
    @{ Dep = 'bank-dashboard'; Patch = 'bank-dashboard-m365-env.json' },
    @{ Dep = 'ledger-dashboard'; Patch = 'ledger-dashboard-ingress-frame.json' },
    @{ Dep = 'banking'; Patch = 'banking-ingress-frame.json' },
    @{ Dep = 'settlements-dashboard'; Patch = 'settlements-dashboard-ingress-frame.json' },
    @{ Dep = 'treasury-dashboard'; Patch = 'treasury-dashboard-ingress-frame.json' }
)

foreach ($item in $portalPatches) {
    $patchFile = Join-Path (Join-Path $Root '_cluster_patches') $item.Patch
    if (-not (Test-Path $patchFile)) { continue }
    if (-not (kubectl get deployment $($item.Dep) -n $Namespace 2>$null)) { continue }
    Write-Host "Patching $($item.Dep) visibility wiring..." -ForegroundColor Yellow
    kubectl patch deployment $($item.Dep) -n $Namespace --type=json --patch-file $patchFile 2>$null
}

Write-Host "Arming global visibility blanket via API..." -ForegroundColor Cyan
$correlationId = "VIS-BATCH-$(Get-Date -Format 'yyyyMMddHHmmss')"
$headers = @{
    'Content-Type'       = 'application/json'
    'X-Correlation-Id'   = $correlationId
    'X-Governance-Probe' = 'sovereign-fleet-readiness'
}
foreach ($path in @('/api/v1/visibility/global-lift-blanket', '/api/v1/visibility/promote-portal')) {
    $body = @{ koreId = ''; uetr = ''; requestedBy = 'finalize-portal-visibility-batch'; correlationId = $correlationId } | ConvertTo-Json
    try {
        $null = Invoke-RestMethod -Method Post -Uri "$ApiBaseUrl$path" -Headers $headers -Body $body -TimeoutSec 30
        Write-Host "  $path -> OK" -ForegroundColor Green
    } catch {
        Write-Warning "  $path skipped: $($_.Exception.Message)"
    }
}

Write-Host "Portal visibility batch complete." -ForegroundColor Green
