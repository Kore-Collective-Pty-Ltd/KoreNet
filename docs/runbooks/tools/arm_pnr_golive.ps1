<#
=====================================================================================
 arm_pnr_golive.ps1  —  SOVEREIGN GO-LIVE ARMING (operator-run, fail-closed)
-------------------------------------------------------------------------------------
 This script is run BY THE SOVEREIGN SIGNER, with THEIR OWN credentials. It is NOT
 run by any AI agent. The agent that generated this file did not and cannot arm.

 It calls:  POST {PNR_BASE_URL}/api/v1/pnr/go-live/arm   (controller [PnrSentinelAuth])
 which emits pnr.go_live.armed and UNLOCKS EXECUTION CORRIDORS (live-fire).

 EVERY secret and the signer's signature come from ENVIRONMENT VARIABLES — nothing
 sensitive is ever hardcoded or printed. The actual arm POST only fires when you pass
 -Confirm, AFTER the built-in quorum + preflight gates pass. Fail-closed by design.

 Reversal: POST {PNR_BASE_URL}/api/v1/pnr/go-live/revoke  (disarm / kill-switch).
=====================================================================================
 REQUIRED ENVIRONMENT (set by the operator; secrets come from Key Vault, never echoed):
   $env:PNR_BASE_URL                = "https://pnr.korenet.cloud"      # or in-cluster svc
   $env:SIGNER_NAME                 = "bryan-maiden"
   $env:SIGNER_ROLE                 = "sovereign-signer"
   $env:SIGNER_SIGNATURE            = "<your Ed25519 GO-LIVE signature>"# YOUR signature
   $env:SIGNED_DATE                 = "2026-06-30T00:00:00Z"
   $env:ATTESTATION_PROMPT_HASH     = "<optional attestation hash>"     # optional
   $env:CONFIRM_SHADOW_ATTESTATION  = "true"                            # true/false
 CREDENTIAL (sourced from Key Vault 'koreconfigsa' via interactive az login):
   $env:PNR_KEYVAULT                = "koreconfigsa"                    # default
   $env:PNR_BEARER_SECRET_NAME      = "<kv secret name for the Sentinel bearer>"
       # discover it (names only):
       #   az keyvault secret list --vault-name koreconfigsa --query "[?contains(name,'sentinel')||contains(name,'pnr')||contains(name,'bearer')].name" -o tsv
   # (If you already exported $env:PNR_BEARER yourself, the KV bootstrap is skipped.)
 OPTIONAL:
   $env:QUORUM_REQUEST_PATH         = path to the collated QUORUM_REQUEST json
=====================================================================================
#>
[CmdletBinding()]
param(
    [switch]$Confirm  # the arm POST fires ONLY when -Confirm is passed
)
$ErrorActionPreference = 'Stop'

function Need($name) {
    $v = [Environment]::GetEnvironmentVariable($name)
    if ([string]::IsNullOrWhiteSpace($v)) { throw "FAIL-CLOSED: required env var '$name' is not set." }
    return $v
}

# --- credential bootstrap: interactive az login + Key Vault (koreconfigsa) ---
# Interactive operator sign-in (browser/MFA). This is NOT az login -u/-p and NOT a CI flow.
if ([string]::IsNullOrWhiteSpace($env:PNR_BEARER)) {
    $vault  = if ($env:PNR_KEYVAULT) { $env:PNR_KEYVAULT } else { 'koreconfigsa' }
    $secret = $env:PNR_BEARER_SECRET_NAME
    if ([string]::IsNullOrWhiteSpace($secret)) {
        throw "FAIL-CLOSED: set `$env:PNR_BEARER_SECRET_NAME (the Key Vault secret holding the Sentinel bearer).`n  Discover it:  az keyvault secret list --vault-name $vault --query ""[?contains(name,'sentinel')||contains(name,'pnr')||contains(name,'bearer')].name"" -o tsv"
    }
    Write-Host "== Resolving PNR_BEARER from Key Vault '$vault' (secret '$secret') ==" -ForegroundColor Cyan
    az account show 1>$null 2>$null
    if ($LASTEXITCODE -ne 0) { Write-Host "   az login (interactive, MFA)..." -ForegroundColor Yellow; az login --only-show-errors | Out-Null }
    $env:PNR_BEARER = az keyvault secret show --vault-name $vault --name $secret --query value -o tsv 2>$null
    if ([string]::IsNullOrWhiteSpace($env:PNR_BEARER)) { throw "FAIL-CLOSED: Key Vault returned no value for '$secret' in '$vault'. Check the secret name / your access." }
    Write-Host "   PNR_BEARER loaded from Key Vault (len=$($env:PNR_BEARER.Length))." -ForegroundColor Green
}

# --- required inputs (secrets never printed) ---
$base   = (Need 'PNR_BASE_URL').TrimEnd('/')
$bearer = Need 'PNR_BEARER'                # SECRET (from Key Vault)
$body = @{
    SignedByName             = (Need 'SIGNER_NAME')
    SignedByRole             = (Need 'SIGNER_ROLE')
    Signature                = (Need 'SIGNER_SIGNATURE')   # YOUR signature, from env
    SignedDate               = (Need 'SIGNED_DATE')
    AttestationPromptHash    = $env:ATTESTATION_PROMPT_HASH
    ConfirmShadowAttestation = ($env:CONFIRM_SHADOW_ATTESTATION -eq 'true')
}

Write-Host "== GATE 1/3: quorum must be cryptographically satisfied ==" -ForegroundColor Cyan
$qreq = if ($env:QUORUM_REQUEST_PATH) { $env:QUORUM_REQUEST_PATH } `
        else { Join-Path $HOME 'OneDrive - Urban Hub\signer\QUORUM_REQUEST_RB-MASTER-SOVEREIGN-ARMED-V1.json' }
python docs/runbooks/tools/verify_quorum.py "$qreq"
if ($LASTEXITCODE -ne 0) { throw "FAIL-CLOSED: quorum NOT satisfied (verify_quorum exit $LASTEXITCODE). Aborting." }

Write-Host "`n== GATE 2/3: PNR preflight status (read-only) ==" -ForegroundColor Cyan
$hdr = @{ Authorization = "Bearer $bearer" }
$status = Invoke-RestMethod -Method GET -Uri "$base/api/v1/pnr/go-live/status" -Headers $hdr
$status | ConvertTo-Json -Depth 6
# PnrGoLiveState is returned as an integer enum; 1 == Armed. Treat 1 or 'Armed' as armed.
$isArmed = ($status.state -eq 1) -or ("$($status.state)" -ieq 'Armed')
if ($isArmed -and -not $status.killSwitchArmed) {
    Write-Host "ALREADY ARMED (armedBy=$($status.armedBy), at $($status.armedAtUtc); killSwitchArmed=$($status.killSwitchArmed))." -ForegroundColor Green
    Write-Host "Gate satisfied — NO re-arm needed or attempted." -ForegroundColor Green
    return
}
if ($isArmed -and $status.killSwitchArmed) {
    throw "FAIL-CLOSED: state is Armed but killSwitchArmed=true. Disarm the kill-switch (revoke) before proceeding; NOT re-arming."
}

Write-Host "`n== GATE 3/3: explicit confirmation ==" -ForegroundColor Cyan
if (-not $Confirm) {
    Write-Host "DRY RUN. Quorum + preflight shown above. NO arm was sent." -ForegroundColor Yellow
    Write-Host "To ARM (live-fire), re-run with:  .\arm_pnr_golive.ps1 -Confirm" -ForegroundColor Yellow
    return
}

Write-Host "`n== ARMING (sovereign GO-LIVE) ==" -ForegroundColor Red
$resp = Invoke-RestMethod -Method POST -Uri "$base/api/v1/pnr/go-live/arm" `
        -Headers $hdr -ContentType 'application/json' -Body ($body | ConvertTo-Json)
$resp | ConvertTo-Json -Depth 6

Write-Host "`n== POST-ARM status ==" -ForegroundColor Cyan
Invoke-RestMethod -Method GET -Uri "$base/api/v1/pnr/go-live/status" -Headers $hdr | ConvertTo-Json -Depth 6
Write-Host "`nKill-switch / disarm if needed:  POST $base/api/v1/pnr/go-live/revoke  {RevokedBy, Reason}" -ForegroundColor Yellow
