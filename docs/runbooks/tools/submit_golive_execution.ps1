<#
.SYNOPSIS
  OPERATOR-RUN sample script: submit the GO-LIVE confirmation for
  RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE to the gated runbook executor.

  This is run by a HUMAN OPERATOR under their own identity. It is NOT run by
  any AI agent. It is FAIL-CLOSED: it refuses to submit unless quorum is
  cryptographically MET and PNR is Armed with the kill-switch clear, and unless
  the operator explicitly passes -Confirm AND re-types the exact phrase.

  It does NOT flip executeMode. executeMode is a server-side toggle on the
  hosted executor (mcp-runbook-executor) that ops sets out-of-band in the
  controlled execution context. If executeMode is false server-side, the
  executor stays in shadow/dry mode regardless of this submission - which is
  the intended safety property.

.NOTES
  Secrets: the executor bearer is pulled from Key Vault under YOUR az login.
  Nothing is echoed. No private keys, no signatures are handled here.
#>
[CmdletBinding()]
param(
  [string] $ExecutorUrl   = "https://mcp-runbook-executor.korenet.cloud",
  [string] $RunbookId     = "RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE",
  [string] $CorrelationId = "SOV-MASTER-FULLSTACK-GOLIVE-20260630-001",
  [string] $QuorumRequest = "$HOME\OneDrive - Urban Hub\signer\QUORUM_REQUEST_RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE.json",
  [string] $RepoRoot      = "C:\Code\korenetnew",
  [string] $Vault         = "koreconfigsa",
  [string] $PnrUrl        = "https://pnr.korenet.cloud",   # PNR /go-live/status lives here, NOT on the executor
  [switch] $Confirm
)

$ErrorActionPreference = "Stop"
$phrase = "CONFIRM RUNBOOK EXECUTION: $RunbookId"

function Fail([string]$msg) { Write-Host "FAIL-CLOSED: $msg" -ForegroundColor Red; exit 1 }

Write-Host "== GO-LIVE submission preflight ==" -ForegroundColor Cyan
Write-Host "   runbookId     = $RunbookId"
Write-Host "   correlationId = $CorrelationId"
Write-Host "   executor      = $ExecutorUrl"

# ---- GATE 1: quorum cryptographically MET (read-only) ----
Write-Host "`n[Gate 1] Verifying quorum (read-only Ed25519)..." -ForegroundColor Cyan
$sigDir = Split-Path -Parent $QuorumRequest
$verify = & python "$RepoRoot\docs\runbooks\tools\verify_quorum.py" $QuorumRequest $sigDir 2>&1
$verify | Write-Host
$verifyText = ($verify | Out-String)   # join lines so -match is a boolean, not an array filter
if ($verifyText -notmatch "QUORUM OBTAINED\s*=\s*True") { Fail "Quorum NOT met. Aborting." }

# ---- GATE 2: PNR Armed + kill-switch clear ----
Write-Host "`n[Gate 2] Checking PNR GO-LIVE status..." -ForegroundColor Cyan
if (-not $env:PNR_BEARER_SECRET_NAME) { Fail "PNR_BEARER_SECRET_NAME env not set (KV secret name for the Sentinel bearer)." }
$pnrBearer = az keyvault secret show --vault-name $Vault --name $env:PNR_BEARER_SECRET_NAME --query value -o tsv
if (-not $pnrBearer) { Fail "Could not load PNR bearer from Key Vault '$Vault'." }
$status = Invoke-RestMethod -Method GET -Uri "$PnrUrl/api/v1/pnr/go-live/status" `
          -Headers @{ Authorization = "Bearer $pnrBearer" }
$isArmed = ($status.state -eq 1) -or ("$($status.state)" -ieq 'Armed')
if (-not $isArmed)              { Fail "PNR is NOT Armed (state=$($status.state))." }
if ($status.killSwitchArmed)   { Fail "PNR kill-switch is ARMED. Revoke it first; not submitting." }
Write-Host "   PNR Armed, killSwitchArmed=false. OK."

# ---- GATE 3: explicit human confirmation ----
if (-not $Confirm) {
  Write-Host "`nDRY-RUN: all read-only gates green. Re-run with -Confirm to submit." -ForegroundColor Yellow
  exit 0
}
$typed = Read-Host "`nType the EXACT confirmation phrase to proceed"
if ($typed -cne $phrase) { Fail "Confirmation phrase mismatch. Nothing submitted." }

# ---- SUBMIT: MCP tools/call -> runbooks_execute (executor enforces its OWN gates) ----
Write-Host "`n[Submit] Calling runbooks_execute on the gated executor..." -ForegroundColor Cyan
$execBearer = az keyvault secret show --vault-name $Vault --name $env:EXECUTOR_BEARER_SECRET_NAME --query value -o tsv
if (-not $execBearer) { Fail "Could not load executor bearer from Key Vault '$Vault'." }

$rpc = @{
  jsonrpc = "2.0"; id = 1; method = "tools/call"
  params = @{
    name = "runbooks_execute"
    arguments = @{
      runbookId          = $RunbookId
      correlationId      = $CorrelationId
      confirmationPhrase = $phrase
      parameters         = @{ quorumRequestId = "QUORUM-$RunbookId" }
    }
  }
} | ConvertTo-Json -Depth 8

$resp = Invoke-RestMethod -Method POST -Uri "$ExecutorUrl/mcp" `
        -Headers @{ Authorization = "Bearer $execBearer"; "Content-Type" = "application/json" } `
        -Body $rpc
$resp | ConvertTo-Json -Depth 12 | Write-Host

Write-Host "`nSubmitted. The executor runs its OWN PNR preflight + quorum re-verify + fail-closed checks." -ForegroundColor Green
Write-Host "If executeMode is false server-side, it stays in shadow mode (by design)." -ForegroundColor Green
Write-Host "Kill-switch remains one revoke away: POST $ExecutorUrl/api/v1/pnr/go-live/revoke" -ForegroundColor Green
