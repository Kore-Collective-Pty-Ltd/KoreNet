#!/usr/bin/env pwsh
<#!
.SYNOPSIS
    CI-safe Sentinel/Log Analytics Key Vault state verification.

.DESCRIPTION
    - Verifies required Key Vault secrets exist and are non-empty.
    - Verifies active key hash matches either current primary or secondary workspace key hash.
    - Prints only hashes/lengths; never prints secret values.

.PARAMETER ResourceGroup
    Azure resource group containing the Log Analytics workspace.

.PARAMETER WorkspaceName
    Log Analytics workspace name.

.PARAMETER VaultName
    Azure Key Vault name where Sentinel secrets are stored.
#>

[CmdletBinding()]
param(
    [string]$ResourceGroup = "korenetprod",
    [string]$WorkspaceName = "workspace-korenetprodzNC4",
    [string]$VaultName = "koreconfigsa"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-Hash {
    param([Parameter(Mandatory = $true)][string]$Value)
    [System.BitConverter]::ToString(
        (New-Object System.Security.Cryptography.SHA256Managed).ComputeHash(
            [System.Text.Encoding]::UTF8.GetBytes($Value)
        )
    ).Replace('-', '').ToLower()
}

function Get-KvSecretValue {
    param(
        [Parameter(Mandatory = $true)][string]$KV,
        [Parameter(Mandatory = $true)][string]$Name
    )
    $v = az keyvault secret show --vault-name $KV --name $Name --query value -o tsv 2>$null
    if ($LASTEXITCODE -ne 0 -or -not $v) {
        throw "Missing or empty Key Vault secret: $Name"
    }
    return $v
}

Write-Host "==> Verifying workspace key state and Key Vault mapping" -ForegroundColor Cyan

$keysJson = az monitor log-analytics workspace get-shared-keys -g $ResourceGroup -n $WorkspaceName 2>&1
if ($LASTEXITCODE -ne 0) {
    throw "Failed to fetch workspace shared keys: $keysJson"
}
$keys = $keysJson | ConvertFrom-Json

if (-not $keys.primarySharedKey -or -not $keys.secondarySharedKey) {
    throw "Workspace primary/secondary keys unavailable."
}

$primaryHash = Get-Hash -Value $keys.primarySharedKey
$secondaryHash = Get-Hash -Value $keys.secondarySharedKey

$sentinelWorkspaceId = Get-KvSecretValue -KV $VaultName -Name "SENTINEL-WORKSPACE-ID"
$compatWorkspaceId = Get-KvSecretValue -KV $VaultName -Name "AZURE-LOG-ANALYTICS-WORKSPACE-ID"
$activeKey = Get-KvSecretValue -KV $VaultName -Name "SENTINEL-SHARED-KEY"
$compatActiveKey = Get-KvSecretValue -KV $VaultName -Name "AZURE-LOG-ANALYTICS-SHARED-KEY"

$activeHash = Get-Hash -Value $activeKey
$compatHash = Get-Hash -Value $compatActiveKey

if ($sentinelWorkspaceId -ne $compatWorkspaceId) {
    throw "Workspace ID mismatch between SENTINEL-WORKSPACE-ID and AZURE-LOG-ANALYTICS-WORKSPACE-ID"
}

if ($activeHash -ne $compatHash) {
    throw "Active key mismatch between SENTINEL-SHARED-KEY and AZURE-LOG-ANALYTICS-SHARED-KEY"
}

$mode = "UNKNOWN"
if ($activeHash -eq $primaryHash) {
    $mode = "PRIMARY_ACTIVE"
}
elseif ($activeHash -eq $secondaryHash) {
    $mode = "SECONDARY_ACTIVE"
}
else {
    throw "Active Key Vault key hash does not match current workspace primary or secondary key hash"
}

Write-Host "workspaceIdLength=$($sentinelWorkspaceId.Length)"
Write-Host "primaryHash=$primaryHash"
Write-Host "secondaryHash=$secondaryHash"
Write-Host "activeHash=$activeHash"
Write-Host "mode=$mode"
Write-Host "SENTINEL_KEYVAULT_STATE_OK" -ForegroundColor Green
