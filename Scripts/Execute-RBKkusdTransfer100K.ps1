#Requires -Version 7.0
<#
.SYNOPSIS
  Execute RB-ETH-KKUSD-TRANSFER-100K-001 on Ethereum mainnet (gated live run).

.PARAMETER DryRun
  Preflight only [byte 0x97] parameters.dryRun=true, no on-chain broadcast.

.PARAMETER ConfirmationPhrase
  Must be exactly: CONFIRM RUNBOOK EXECUTION: RB-ETH-KKUSD-TRANSFER-100K-001

.EXAMPLE
  .\Scripts\Execute-RBKkusdTransfer100K.ps1 `
    -ToAddress '0xbF84A2aD67DEC0FfFb2B9B8a7928a30cf4A49A3d' `
    -AmountKkusd 100000 `
    -CorrelationId 'corr-kkusd-100k-20260617' `
    -ConfirmationPhrase 'CONFIRM RUNBOOK EXECUTION: RB-ETH-KKUSD-TRANSFER-100K-001'
#>
[CmdletBinding()]
param(
    [string]$VaultName = 'koreconfigsa',
    [string]$ToAddress = '0xbF84A2aD67DEC0FfFb2B9B8a7928a30cf4A49A3d',
    [decimal]$AmountKkusd = 100000,
    [string]$CorrelationId = "corr-kkusd-$(Get-Date -Format 'yyyyMMdd')",
    [switch]$DryRun,
    [string]$ConfirmationPhrase = ''
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runbookId = 'RB-ETH-KKUSD-TRANSFER-100K-001'
$expectedPhrase = "CONFIRM RUNBOOK EXECUTION: $runbookId"

if (-not $DryRun -and $ConfirmationPhrase -ne $expectedPhrase) {
    throw "Live run requires: $expectedPhrase"
}

Remove-Item Env:PNR_PREFLIGHT_DISABLED -ErrorAction SilentlyContinue

$params = @{
    to_address    = $ToAddress
    amount_kkusd  = $AmountKkusd
    correlationId = $CorrelationId
    dryRun        = [bool]$DryRun
}
$env:KORENET_RUNBOOK_PARAMETERS = ($params | ConvertTo-Json -Compress)
$env:INFURA_API_KEY = (az keyvault secret show --vault-name $VaultName --name INFURA-API-KEY --query value -o tsv).Trim()
$env:ETH_RPC_URL = "https://mainnet.infura.io/v3/$($env:INFURA_API_KEY)"
$env:KORENET_HOT_WALLET_KEY = (az keyvault secret show --vault-name $VaultName --name KORENET-HOT-WALLET-KEY --query value -o tsv).Trim()
$env:ETHEREUM_PRIVATE_KEY = (az keyvault secret show --vault-name $VaultName --name ETHEREUM-PRIVATE-KEY --query value -o tsv).Trim()
$env:LICK_HMAC_KEY = (az keyvault secret show --vault-name $VaultName --name KORE-LICK-HMAC-KEY --query value -o tsv).Trim()
$env:PNR_PREFLIGHT_URL = 'https://pnr.korenet.cloud'
$env:PNR_PREFLIGHT_TOKEN = (az keyvault secret show --vault-name $VaultName --name SENTINEL-BEARER --query value -o tsv).Trim()

python -m pip install -q web3 eth-account
Push-Location $root
try {
    if ($DryRun) {
        python runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py
    }
    else {
        python runbooks/RB-ETH-KKUSD-TRANSFER-100K-001.py $ConfirmationPhrase
    }
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
