#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Patch M365 login, CRM, and Graph secret keys in an existing korenet-api-secrets (merge only).
.DESCRIPTION
  Fixes incorrect secret naming: canonical KV names are MicrosoftGraph-* (not M365_*).
  Maps plaintext values to AzureAd / GRAPH_* / MicrosoftGraph__ keys (kubectl stores base64 in data).
#>
param(
    [string]$Vault = "koreconfigsa",
    [string]$Namespace = "korenet",
    [string]$Context = "akskoreneet-eastus",
    [string]$SecretName = "korenet-api-secrets"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Get-Kv([string]$Name) {
    $v = az keyvault secret show --vault-name $Vault --name $Name --query value -o tsv 2>&1
    if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($v)) {
        throw "Key Vault secret '$Name' not found in $Vault"
    }
    return $v.Trim()
}

function B64([string]$Plain) {
    return [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($Plain))
}

Write-Host "Fetching Microsoft Graph / M365 credentials from $Vault..." -ForegroundColor Cyan
$tenant  = Get-Kv "MicrosoftGraph-TenantId"
$client  = Get-Kv "MicrosoftGraph-ClientId"
$gsecret = Get-Kv "MicrosoftGraph-ClientSecret"

$data = [ordered]@{
    "GRAPH_TENANT_ID"              = (B64 $tenant)
    "GRAPH_CLIENT_ID"              = (B64 $client)
    "GRAPH_CLIENT_SECRET"          = (B64 $gsecret)
    "MicrosoftGraph__TenantId"     = (B64 $tenant)
    "MicrosoftGraph__ClientId"     = (B64 $client)
    "MicrosoftGraph__ClientSecret" = (B64 $gsecret)
    "AzureAd__TenantId"            = (B64 $tenant)
    "AzureAd__ClientId"            = (B64 $client)
    "AzureAd__ClientSecret"        = (B64 $gsecret)
}

try {
    $sentinelBearer = Get-Kv "SENTINEL-BEARER"
    $data["CRM_API_KEY"] = B64 $sentinelBearer
    $data["SENTINEL_BEARER"] = B64 $sentinelBearer
} catch {
    Write-Warning "SENTINEL-BEARER not in KV; CRM_API_KEY not patched"
}

$patch = @{ data = $data } | ConvertTo-Json -Compress
kubectl patch secret $SecretName -n $Namespace --context $Context --type=merge -p $patch
if ($LASTEXITCODE -ne 0) { throw "kubectl patch secret failed (exit $LASTEXITCODE)" }

Write-Host "Patched $SecretName with M365/AzureAd/Graph/CRM keys. Restart korenet-api pods." -ForegroundColor Green
