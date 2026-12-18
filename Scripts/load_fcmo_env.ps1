<#
.SYNOPSIS
    Load all FCMO sovereign go-live env vars from Azure Key Vault koreconfigsa.

.DESCRIPTION
    PowerShell equivalent of Scripts/fcmo_env.sh.
    Python equivalent: Scripts/load_fcmo_env.py
    Dot-source this script to load env vars into the current shell:

        . .\Scripts\load_fcmo_env.ps1
        .venv\Scripts\python.exe Scripts\run_fcmo_full.py

    Requires: az CLI authenticated to the KoreNet subscription.
    All secrets come from Azure Key Vault — never hardcoded.
#>

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$VAULT = "koreconfigsa"

Write-Host "Loading FCMO env vars from Key Vault: $VAULT ..."

function Get-KvSecret {
    param([string]$Name)
    $val = az keyvault secret show --vault-name $VAULT --name $Name --query value -o tsv 2>&1
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to read Key Vault secret '$Name': $val"
    }
    return $val.Trim()
}

# LICK + arming credentials
$env:LICK_HMAC_KEY             = Get-KvSecret "LICK-HMAC-KEY"
$env:ARMING_BEARER_TOKEN       = Get-KvSecret "ARMING-BEARER-TOKEN"

# KoreBTC (port-forwarded to localhost)
$env:KOREBTC_BITCOIND_RPC_USER     = Get-KvSecret "KOREBTC-RPC-USER"
$env:KOREBTC_BITCOIND_RPC_PASSWORD = Get-KvSecret "KOREBTC-RPC-PASSWORD"
$env:KOREBTC_BITCOIND_RPC_URL      = "http://127.0.0.1:38332"

# KoreBTC federation multisig
$env:KOREBTC_FEDERATION_PUBKEYS   = Get-KvSecret "KOREBTC-FEDERATION-PUBKEYS"
$env:KOREBTC_FEDERATION_THRESHOLD = "2"

# KoreChain Besu (port-forwarded to localhost)
$env:KORECHAIN_DEPLOYER_KEY = Get-KvSecret "KORECHAIN-DEPLOYER-KEY"
$env:KORECHAIN_SIGNER_KEY   = Get-KvSecret "KORECHAIN-SIGNER-KEY"
$env:KORECHAIN_RPC_URL      = "http://127.0.0.1:18545"
$env:KORECHAIN_CHAIN_ID     = "7777"

# Arming control plane (port-forwarded to localhost)
$env:ARMING_ENDPOINT            = "http://127.0.0.1:18080"
$env:SENTINEL_ARM_ENDPOINT      = "http://127.0.0.1:18080/sentinel/arm"
$env:SENTINEL_STATE_ENDPOINT    = "http://127.0.0.1:18080/sentinel/state"
$env:GBCC_ARM_ENDPOINT          = "http://127.0.0.1:18080/gbcc/arm"
$env:GBCC_STATE_ENDPOINT        = "http://127.0.0.1:18080/gbcc/state"
$env:GOVERNANCE_STATE_ENDPOINT  = "http://127.0.0.1:18080/governance/state"

# Service Bus + Event Hub (koreconfigsa)
function Get-KvSecretOptional {
    param([string[]]$Names)
    foreach ($n in $Names) {
        $val = az keyvault secret show --vault-name $VAULT --name $n --query value -o tsv 2>$null
        if ($LASTEXITCODE -eq 0 -and $val) { return $val.Trim() }
    }
    return $null
}

$sbConn = Get-KvSecretOptional @(
    "ServiceBus-ConnectionString",
    "SERVICEBUS-CONNECTION-STRING",
    "SERVICE-BUS-CONNECTION-STRING",
    "sb-connection-string"
)
if ($sbConn) {
    $env:SERVICE_BUS_CONNECTION_STRING      = $sbConn
    $env:SERVICEBUS_CONNECTION_STRING        = $sbConn
    $env:AZURE_SERVICEBUS_CONNECTION_STRING  = $sbConn
    $env:BOND_SERVICEBUS_CONNECTION_STRING   = $sbConn
    $env:OPS_SERVICEBUS_CONNECTION_STRING    = $sbConn
}
$env:SERVICE_BUS_NAMESPACE_FQDN = "korenet-servicebus-premium.servicebus.windows.net"
$env:SERVICE_BUS_NAMESPACE      = "korenet-servicebus-premium"
$env:AZURE_SERVICEBUS_NAMESPACE = "korenet-servicebus-premium.servicebus.windows.net"

$ehConn = Get-KvSecretOptional @(
    "EVENTHUB-CONNECTION-STRING",
    "KORENET-EVENTHUB-CONNECTION-STRING"
)
if ($ehConn) {
    $env:KORENET_EVENTHUB_CONNECTION_STRING = $ehConn
    $env:EVENTHUB_CONNECTION_STRING         = $ehConn
}
if (-not $env:KORENET_EVENTHUB_NAME) {
    $env:KORENET_EVENTHUB_NAME = "korenet-infrastructure-errors"
}

# FCMO execution flags
$env:GENESIS_MODE            = "FULL"
$env:SOVEREIGN_DEPLOY_SKIP   = "true"

# Evidence output directories
$env:ECOSYSTEM_DEPLOY_REGISTRY     = "KoreNet.Blockchain/deployments/ecosystem-korechain.json"
$env:SOVEREIGN_EVIDENCE_DIR        = "deployments/sovereign_evidence"
$env:SOVEREIGN_EVIDENCE_RUNS_DIR   = "deployments/sovereign_evidence/full_chain_runs"

Write-Host "FCMO env loaded OK from Key Vault $VAULT"
Write-Host "  GENESIS_MODE=$($env:GENESIS_MODE)"
Write-Host "  SOVEREIGN_DEPLOY_SKIP=$($env:SOVEREIGN_DEPLOY_SKIP)"
Write-Host "  ARMING_ENDPOINT=$($env:ARMING_ENDPOINT)"
Write-Host "  SERVICE_BUS_CONNECTION_STRING=$(if ($env:SERVICE_BUS_CONNECTION_STRING) { 'set' } else { 'MISSING' })"
Write-Host "  SERVICE_BUS_NAMESPACE_FQDN=$($env:SERVICE_BUS_NAMESPACE_FQDN)"
Write-Host "  LICK_HMAC_KEY=<redacted>"
