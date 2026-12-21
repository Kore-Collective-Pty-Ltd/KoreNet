#Requires -Version 7.0
<#
.SYNOPSIS
  Apply API + fleet ingress remediation manifests from the sentinel-remediation branch.
#>
param(
    [string]$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
    [string]$Namespace = 'default'
)

$ErrorActionPreference = 'Stop'
Set-Location $Root

$manifests = @(
    'Infrastructure/k8s/ingress/api-fleet-governance-routes.yaml',
    'Infrastructure/k8s/ingress/fleet-portals-canonical.yaml',
    'deploy/k8s/api/korenet-api-dotnet-externalname-bridge.yaml'
)

foreach ($rel in $manifests) {
    $path = Join-Path $Root $rel
    if (-not (Test-Path $path)) {
        Write-Warning "Skip missing: $rel"
        continue
    }
    Write-Host "Applying $rel..." -ForegroundColor Yellow
    kubectl apply -f $path
}

$ingressPatches = @(
    @{ Kind = 'ingress'; Name = 'korenet-api'; File = 'korenet-sentinel-ingress-http.json' },
    @{ Kind = 'ingress'; Name = 'sentinel-api'; File = 'sentinel-api-ingress-http.json' },
    @{ Kind = 'ingress'; Name = 'sentinel-dashboard'; File = 'sentinel-dashboard-ingress-http.json' },
    @{ Kind = 'ingress'; Name = 'sentinel-web'; File = 'sentinel-web-ingress-http.json' },
    @{ Kind = 'ingress'; Name = 'korenet-sentinel-enforce'; File = 'korenet-sentinel-enforce-ingress-http.json' }
)

foreach ($p in $ingressPatches) {
    $patchFile = Join-Path (Join-Path $Root '_cluster_patches') $p.File
    if (-not (Test-Path $patchFile)) { continue }
    if (-not (kubectl get $($p.Kind) $($p.Name) -n $Namespace 2>$null)) { continue }
    Write-Host "Patching $($p.Kind)/$($p.Name)..." -ForegroundColor Yellow
    kubectl patch $($p.Kind) $($p.Name) -n $Namespace --type=json --patch-file $patchFile 2>$null
}

Write-Host "API ingress remediation complete." -ForegroundColor Green
