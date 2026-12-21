#Requires -Version 7.0
[Diagnostics.CodeAnalysis.SuppressMessageAttribute(
    'PSAvoidAssignmentToAutomaticVariable',
    '',
    Justification = 'False positive from static analysis; script does not assign to automatic variable $args.'
)]
<#
.SYNOPSIS
  Sovereign Cloud cutover runbook sovereign-cutover-v1 (fail-closed).

.EXAMPLE
  # Phase 0 LIFE probe only
  .\Scripts\Invoke-SovereignCutoverV1.ps1 -Phase0Only

.EXAMPLE
  # Seal after LIFE GREEN (requires exact phrase + quorum)
  .\Scripts\Invoke-SovereignCutoverV1.ps1 `
    -ConfirmationPhrase 'CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1' `
    -CeoApproval -CfoApproval `
    -GenesisBlockHash '<genesis-hash>'
#>
param(
    [string]$CorrelationId = "SOV-CUTOVER-$(Get-Date -Format 'yyyyMMddHHmmss')",
    [string]$ConfirmationPhrase = "",
    [switch]$Phase0Only,
    [switch]$ExecutePhase2,
    [switch]$ExecutePhase3,
    [switch]$Phase3Only,
    [switch]$ApplyClusterPatches,
    [switch]$CeoApproval,
    [switch]$CfoApproval,
    [string]$GenesisBlockHash = "",
    [string]$OutputJson = ""
)

$ErrorActionPreference = "Stop"
$Repo = Split-Path -Parent $PSScriptRoot
Set-Location $Repo

$env:KORENET_SOVEREIGN_EVIDENCE_DIR = Join-Path $Repo "deployments\sovereign_evidence"
$env:REPO_ROOT = $Repo
$env:KORENET_API_BASE = if ($env:KORENET_API_BASE) { $env:KORENET_API_BASE } else { "https://api.korenet.cloud" }
if (-not $env:FLEET_GOVERNANCE_DRY_RUN_URL_EXTERNAL) {
  # api.korenet.cloud /api/v1 is currently routed to FastAPI ingress.
  # Use bank-api host so LIFE Finality governance probe resolves to the .NET controller.
  $env:FLEET_GOVERNANCE_DRY_RUN_URL_EXTERNAL = "https://bank-api.korenet.cloud/api/v1/fleet/governance/status-check/dry-run"
}
if ($env:STD_BANK_LEDGER_BALANCE_ZAR) { } else { $env:STD_BANK_LEDGER_BALANCE_ZAR = "100000000" }

$pythonCli = @(
    "Scripts/sovereign_cutover_v1_runbook.py",
    "--correlation-id", $CorrelationId
)
if ($Phase0Only) { $pythonCli += "--phase0-only" }
if ($ExecutePhase2) { $pythonCli += "--execute-phase2" }
if ($ExecutePhase3) { $pythonCli += "--execute-phase3" }
if ($Phase3Only) { $pythonCli += "--phase3-only" }
if ($ApplyClusterPatches) { $env:SOVEREIGN_CUTOVER_APPLY_CLUSTER_PATCHES = "1" }
if ($CeoApproval) { $pythonCli += "--ceo-approval" }
if ($CfoApproval) { $pythonCli += "--cfo-approval" }
if ($GenesisBlockHash) { $pythonCli += "--genesis-block-hash", $GenesisBlockHash }
if ($ConfirmationPhrase) { $pythonCli += "--confirmation-phrase", $ConfirmationPhrase }
if ($OutputJson) { $pythonCli += "--output-json", $OutputJson }

python @pythonCli
exit $LASTEXITCODE
