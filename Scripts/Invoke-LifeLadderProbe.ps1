#Requires -Version 7.0
<#
.SYNOPSIS
  Run LIFE ladder Phase 0 probe (Liquidity / Identity / Finality / Evidence).
#>
[CmdletBinding()]
param(
    [string]$CorrelationId = "LIFE-$(Get-Date -Format 'yyyyMMdd-HHmmss')",
    [string]$ApiBaseUrl = 'https://api.korenet.cloud',
    [string]$GovernanceProbeKey = 'sovereign-fleet-readiness',
    [switch]$AllowAmber,
    [string]$OutputJson = ''
)

$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Set-Location $Root

$env:REPO_ROOT = $Root
$env:KORENET_API_BASE = $ApiBaseUrl
$env:Fleet__GovernanceProbeKey = $GovernanceProbeKey
$env:GOVERNANCE_PROBE_KEY = $GovernanceProbeKey
$env:KORENET_SOVEREIGN_EVIDENCE_DIR = Join-Path $Root 'deployments/sovereign_evidence'
if (-not $env:STD_BANK_LEDGER_BALANCE_ZAR) {
    $env:STD_BANK_LEDGER_BALANCE_ZAR = '100000000'
}

$probeArgs = @(
    (Join-Path $Root 'Scripts/probe_life_ladder_phase0.py'),
    '--correlation-id', $CorrelationId
)
if ($AllowAmber) { $probeArgs += '--allow-amber' }
if ($OutputJson) { $probeArgs += @('--output-json', $OutputJson) }

python @probeArgs
exit $LASTEXITCODE
