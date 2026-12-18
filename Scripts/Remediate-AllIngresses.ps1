#Requires -Version 7.0
<#
.SYNOPSIS
    Orchestrate ingress remediation: stale cleanup, port fixes, zero-trust patch, assessment.

.NOTES
    Owner directive (SCRIPTS remediation): the stale-ingress cleanup child
    requires -InstructionId (config/scale-control/instructions/<id>.json,
    action: reclaim, kind: ingress). This orchestrator forwards it.
    The previously referenced Scripts/scale_zero_endpoint_backends.py and
    Scripts/fix_auth_url_service.py are absent from the repo; the dead
    invocations are removed rather than silently tolerated.
#>
param(
    [string]$InstructionId = ''
)
$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path

& (Join-Path $PSScriptRoot 'Remove-StaleNonDefaultIngresses.ps1') -InstructionId $InstructionId
& (Join-Path $Root 'k8s/Patch-AllIngressesZeroTrust.ps1')

$assess = Join-Path $Root '.tmp/assess_ingresses.py'
if (Test-Path $assess) {
    python $assess | Tee-Object -FilePath (Join-Path $Root "artifacts/ingress_remediation/ingress-report-$(Get-Date -Format yyyyMMddHHmmss).json")
}

Write-Host 'Ingress remediation complete.' -ForegroundColor Green
