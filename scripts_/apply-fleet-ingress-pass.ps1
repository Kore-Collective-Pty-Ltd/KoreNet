#Requires -Version 7.0
<#
.SYNOPSIS
  Apply canonical ingress manifests (API route splits, portal open ingress, sentinel enforce).
#>
[CmdletBinding()]
param(
    [string]$Namespace = 'default'
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $root

$manifests = @(
    'Infrastructure/k8s/ingress/api-bank-doc-fastapi-routes.yaml',
    'Infrastructure/k8s/ingress/api-sovereign-csharp-routes.yaml',
    'Infrastructure/k8s/ingress/api-visibility-routes.yaml',
    'Infrastructure/k8s/ingress/api-fleet-governance-routes.yaml',
    'Infrastructure/k8s/ingress/api-operator-onboarding-routes.yaml',
    'Infrastructure/k8s/ingress/tenants-portal-api-routes.yaml',
    'Infrastructure/k8s/ingress/customer-portal-ingress-open.yaml',
    'Infrastructure/k8s/ingress/fleet-portals-canonical.yaml',
    'Infrastructure/k8s/ingress/pay-oracle-doctor-aliases.yaml',
    'deploy/k8s/ingress/fastapi-korenet-cloud-backend.yaml',
    'deploy/k8s/sentinel/sentinel-enforce-service.yaml',
    'deploy/k8s/sentinel/sentinel-enforce-ingress.yaml',
    'deploy/k8s/sentinel/sentinel-web-host-alias-ingress.yaml'
)

Write-Host "`n=== Ingress pass ($($manifests.Count) manifests) ===" -ForegroundColor Cyan

$edgePolicy = Join-Path $root 'Infrastructure/k8s/ingress/api-main-ingress-edge-policy.yaml'
if (Test-Path $edgePolicy) {
    Write-Host 'Patching korenet-api edge policy annotations...' -ForegroundColor Yellow
    kubectl annotate ingress korenet-api -n $Namespace --overwrite `
        nginx.ingress.kubernetes.io/enable-modsecurity=false `
        nginx.ingress.kubernetes.io/auth-tls-verify-client=off
    if ($LASTEXITCODE -ne 0) { throw 'korenet-api edge policy annotate failed' }
}

foreach ($rel in $manifests) {
    $path = Join-Path $root ($rel -replace '/', [IO.Path]::DirectorySeparatorChar)
    if (-not (Test-Path $path)) {
        Write-Warning "Skip missing: $rel"
        continue
    }
    Write-Host "Applying $rel..." -ForegroundColor Yellow
    kubectl apply -f $path
    if ($LASTEXITCODE -ne 0) { throw "kubectl apply failed: $rel" }
}

Write-Host "`n=== External health probes (ingress LB) ===" -ForegroundColor Cyan
$lbIp = kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}' 2>$null
@(
    @{ Host = 'api.korenet.cloud'; Path = '/health' },
    @{ Host = 'portal.korenet.cloud'; Path = '/health' },
    @{ Host = 'crm.korenet.cloud'; Path = '/health' },
    @{ Host = 'sentinel-enforce.korenet.cloud'; Path = '/health' },
    @{ Host = 'enforcement.korenet.cloud'; Path = '/health' }
) | ForEach-Object {
    $url = "https://$($_.Host)$($_.Path)"
    try {
        if ($lbIp) {
            $code = curl.exe -sS -m 20 --resolve "$($_.Host):443:${lbIp}" $url -o NUL -w '%{http_code}'
        } else {
            $code = (Invoke-WebRequest -Uri $url -UseBasicParsing -TimeoutSec 25).StatusCode
        }
    } catch {
        $code = $_.Exception.Response.StatusCode.value__
        if (-not $code) { $code = 'ERR' }
    }
    Write-Host "$url -> $code"
}

Write-Host "`nIngress pass complete." -ForegroundColor Green
