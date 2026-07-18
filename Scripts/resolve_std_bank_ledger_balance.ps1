<#
=====================================================================================
 resolve_std_bank_ledger_balance.ps1
-------------------------------------------------------------------------------------
 Wire the LIFE-ladder Liquidity (L) rung to a REAL, bank-attested Standard Bank
 ZAR ledger balance — sourced from Azure Key Vault, never invented in code.

 WHY: The LIFE ladder L rung calls Standard Bank KIP onboarding, which sets
 account_attestation_present = (ledger_balance >= 0). Today every script just
 defaults a hardcoded figure (1,000,000 / 100,000,000). That is NOT an
 attestation. This resolver pulls the operator-attested balance from Key Vault,
 validates it as exact decimal, and exports STD_BANK_LEDGER_BALANCE_ZAR for the
 probe / runbook executor. Fail-closed if the secret is absent or invalid.

 AUTHORITATIVE SOURCE (in priority order):
   1. Azure Key Vault secret  (default: koreconfigsa / STD-BANK-LEDGER-BALANCE-ZAR)
   2. nothing else — fail closed (no fabricated value, ever)

 The attested figure must be set by ops from the actual Standard Bank ledger:
   az keyvault secret set --vault-name koreconfigsa `
     --name STD-BANK-LEDGER-BALANCE-ZAR --value "<bank-attested-ZAR-balance>"

 USAGE (dot-source so the env var persists in your session):
   . .\Scripts\resolve_std_bank_ledger_balance.ps1
   python Scripts\probe_life_ladder_phase0.py        # L rung now resolves from KV

 EXECUTOR NOTE: for the real gated go-live, the SAME secret must be injected into
 the executor pod's environment (Key Vault CSI driver / env mapping) as
 STD_BANK_LEDGER_BALANCE_ZAR. This script wires the operator/local path.
=====================================================================================
#>
[CmdletBinding()]
param(
    [string] $Vault = $(if ($env:STD_BANK_BALANCE_VAULT) { $env:STD_BANK_BALANCE_VAULT } elseif ($env:PNR_KEYVAULT) { $env:PNR_KEYVAULT } else { 'koreconfigsa' }),
    [string] $SecretName = $(if ($env:STD_BANK_BALANCE_SECRET_NAME) { $env:STD_BANK_BALANCE_SECRET_NAME } else { 'STD-BANK-LEDGER-BALANCE-ZAR' })
)

$ErrorActionPreference = 'Stop'

function Fail([string]$msg) {
    Write-Host "FAIL-CLOSED: $msg" -ForegroundColor Red
    Write-Host "Provision the bank-attested balance, then re-run:" -ForegroundColor Yellow
    Write-Host "  az keyvault secret set --vault-name $Vault --name $SecretName --value '<bank-attested-ZAR-balance>'" -ForegroundColor DarkYellow
    throw $msg
}

# Ensure an interactive az session (operator identity).
az account show 1>$null 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "az login (interactive, MFA)..." -ForegroundColor Yellow
    az login --only-show-errors | Out-Null
}

Write-Host "== Resolving Standard Bank attested ZAR balance from Key Vault '$Vault' (secret '$SecretName') ==" -ForegroundColor Cyan
$raw = az keyvault secret show --vault-name $Vault --name $SecretName --query value -o tsv 2>$null
if ([string]::IsNullOrWhiteSpace($raw)) {
    Fail "Key Vault '$Vault' has no secret '$SecretName'. No attested balance available."
}

# Exact-decimal validation — never float, never rounded.
$raw = $raw.Trim()
$bal = [decimal]0
if (-not [decimal]::TryParse($raw, [System.Globalization.NumberStyles]::Number, [System.Globalization.CultureInfo]::InvariantCulture, [ref]$bal)) {
    Fail "Attested balance '$raw' is not a valid decimal."
}
if ($bal -lt [decimal]0) {
    Fail "Attested balance $bal is negative — refusing (fail-closed)."
}

# Export for the LIFE probe / KIP onboarding (canonical invariant culture string).
$env:STD_BANK_LEDGER_BALANCE_ZAR = $bal.ToString([System.Globalization.CultureInfo]::InvariantCulture)
Write-Host "STD_BANK_LEDGER_BALANCE_ZAR set from Key Vault attestation: ZAR $($env:STD_BANK_LEDGER_BALANCE_ZAR)" -ForegroundColor Green
Write-Host "  source: $Vault/$SecretName   (authoritative, not fabricated)" -ForegroundColor DarkGray
