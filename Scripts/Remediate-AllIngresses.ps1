#Requires -Version 7.0
<#
.SYNOPSIS
    Orchestrate ingress remediation: stale cleanup, port fixes, zero-trust patch, assessment.
#>
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

& (Join-Path $PSScriptRoot 'Remove-StaleNonDefaultIngresses.ps1')
& (Join-Path $Root 'k8s/Patch-AllIngressesZeroTrust.ps1')
python (Join-Path $PSScriptRoot 'fix_auth_url_service.py')
python (Join-Path $PSScriptRoot 'scale_zero_endpoint_backends.py')

$assess = Join-Path $Root '.tmp/assess_ingresses.py'
if (Test-Path $assess) {
    python $assess | Tee-Object -FilePath (Join-Path $Root "artifacts/ingress_remediation/ingress-report-$(Get-Date -Format yyyyMMddHHmmss).json")
}

Write-Host 'Ingress remediation complete.' -ForegroundColor Green
