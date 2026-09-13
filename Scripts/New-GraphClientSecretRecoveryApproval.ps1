<#
.SYNOPSIS
  Mint one approval envelope for RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001.

.DESCRIPTION
  Wraps mint-golive-arm-approval.ps1 for this one runbook so the two things that
  are easy to get wrong by hand are derived instead of typed:

    - verificationOnly and the human-readable reason are generated together, so the
      signed rationale can never say "dry run" while the envelope authorises a live
      write. parametersSha256 covers the reason string, and it lands verbatim in the
      immutable audit event and the authority-provenance record.
    - the parameters JSON echoed here is the byte-exact object the signature is bound
      to, ready to pass straight to runbooks_execute.

  Two separate flags decide what happens, and both are set here from one switch:
  executionIntentObject.verificationOnly is only an eligibility check - the runbook
  refuses the call unless it is false - while the top-level execute flag is what
  actually selects a live write. Without -Execute the runbook does a server-side
  dry run and changes nothing.

  The envelope is valid for 240 seconds and its nonce is single-use, so mint
  immediately before executing - not in advance.

.EXAMPLE
  pwsh -File Scripts/New-GraphClientSecretRecoveryApproval.ps1
  Mints a DRY-RUN approval: eligible to execute, but writes nothing.

.EXAMPLE
  pwsh -File Scripts/New-GraphClientSecretRecoveryApproval.ps1 -Execute
  Mints a LIVE approval that rotates the credential and writes the secret.
#>
[CmdletBinding()]
param(
    [string] $SigningKeyName = 'rb-approval-bryan-maiden',
    [string] $VaultName      = 'koreconfigsa',
    [string] $OperatorIdentity = 'bryan-maiden',
    [switch] $Execute
)

$ErrorActionPreference = 'Stop'

$runbookId = 'RB-KORENET-GRAPH-CLIENT-SECRET-RECOVERY-001'

$observation = 'korenet/korenet-secrets MicrosoftGraph__ClientSecret holds a rotated-away credential absent from the Entra app credential list'
$intent = if ($Execute) {
    'rotate the Entra credential and write the recovered secret. Executing live; dry run skipped'
} else {
    'server-side dry run only; no credential is rotated and no secret is written'
}

# Ordered so the echoed JSON reads predictably; the minter canonicalises before hashing.
$parameters = [ordered]@{
    executionIntentObject = [ordered]@{
        financialExecution = $false
        movesMoney         = $false
        requestedAction    = 'RECOVER_KORENET_GRAPH_CLIENT_SECRET'
        runbookId          = $runbookId
        verificationOnly   = $false   # eligibility gate; the runbook rejects the call unless false
    }
    operatorIdentity = $OperatorIdentity
    reason           = "$observation; $intent."
}
if ($Execute) { $parameters['execute'] = $true }

$parametersJson = $parameters | ConvertTo-Json -Depth 6 -Compress

$mode = if ($Execute) { 'LIVE WRITE' } else { 'DRY RUN' }
Write-Host "Runbook : $runbookId"      -ForegroundColor Cyan
Write-Host "Mode    : $mode"           -ForegroundColor $(if ($Execute) { 'Yellow' } else { 'Cyan' })
Write-Host "Reason  : $($parameters.reason)" -ForegroundColor Cyan
if ($Execute) {
    Write-Host 'Effect  : removes korenet-graph-recovery-* credentials, mints a new one, writes ns/korenet secret' -ForegroundColor Yellow
}
Write-Host ''

$minter = Join-Path $PSScriptRoot 'mint-golive-arm-approval.ps1'
if (-not (Test-Path -LiteralPath $minter)) {
    throw "Minter not found at $minter"
}

& $minter `
    -SigningKeyName $SigningKeyName `
    -VaultName $VaultName `
    -RunbookId $runbookId `
    -ParametersJson $parametersJson

if ($LASTEXITCODE -ne 0) {
    throw "Minting failed with exit code $LASTEXITCODE; no envelope was produced."
}
