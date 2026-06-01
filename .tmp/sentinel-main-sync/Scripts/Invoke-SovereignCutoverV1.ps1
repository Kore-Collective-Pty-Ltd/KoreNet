#Requires -Version 7.0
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
if ($env:STD_BANK_LEDGER_BALANCE_ZAR) { } else { $env:STD_BANK_LEDGER_BALANCE_ZAR = "100000000" }

$args = @(
    "Scripts/sovereign_cutover_v1_runbook.py",
    "--correlation-id", $CorrelationId
)
if ($Phase0Only) { $args += "--phase0-only" }
if ($ExecutePhase2) { $args += "--execute-phase2" }
if ($CeoApproval) { $args += "--ceo-approval" }
if ($CfoApproval) { $args += "--cfo-approval" }
if ($GenesisBlockHash) { $args += "--genesis-block-hash", $GenesisBlockHash }
if ($ConfirmationPhrase) { $args += "--confirmation-phrase", $ConfirmationPhrase }
if ($OutputJson) { $args += "--output-json", $OutputJson }

python @args
exit $LASTEXITCODE
