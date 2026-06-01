#Requires -Version 7.0
<#
.SYNOPSIS
  Generate FNB portal credential upload token, store in Key Vault, and wire AKS deployments.

.NOTES
  Prints the token once to the console. Do not commit or log it in tickets.
#>
[CmdletBinding()]
param(
    [string] $KeyVaultName = "koreconfigsa",
    [string] $SecretName = "FNB-PORTAL-CREDENTIALS-UPLOAD-TOKEN",
    [string] $Namespace = "korenet",
    [string] $ApiDeployment = "korenet-akskoreneet-korenet-api",
    [string] $EliteDeployment = "elite-bank",
    [string] $EliteNamespace = "default",
    [switch] $SkipCluster
)

$ErrorActionPreference = "Stop"

$bytes = [System.Security.Cryptography.RandomNumberGenerator]::GetBytes(48)
$token = [Convert]::ToBase64String($bytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')

Write-Host "Storing upload token in Key Vault $KeyVaultName as $SecretName ..."
az keyvault secret set --vault-name $KeyVaultName --name $SecretName --value $token | Out-Null

if (-not $SkipCluster) {
    kubectl set env "deployment/$ApiDeployment" -n $Namespace `
        "FNB_PORTAL_CREDENTIALS_UPLOAD_TOKEN=$token" | Out-Null
    kubectl set env "deployment/$EliteDeployment" -n $EliteNamespace `
        "FNB_PORTAL_CREDENTIALS_UPLOAD_TOKEN=$token" | Out-Null
    kubectl rollout restart "deployment/$ApiDeployment" -n $Namespace | Out-Null
    kubectl rollout restart "deployment/$EliteDeployment" -n $EliteNamespace | Out-Null
    Write-Host "Restarted $ApiDeployment and $EliteDeployment."
}

$portalBase = "https://elite.korenet.cloud"
Write-Host ""
Write-Host "======== FNB PORTAL CREDENTIAL UPLOAD TOKEN (shown once) ========"
Write-Host $token
Write-Host "================================================================="
Write-Host ""
Write-Host "Portal URL (share with FNB relationship team):"
Write-Host "  ${portalBase}/fnb-credentials?token=$token"
Write-Host ""
Write-Host "API (curl):"
Write-Host "  curl -X POST https://api.korenet.cloud/api/v1/fnb/portal/credentials \"
Write-Host "    -H 'Content-Type: application/json' \"
Write-Host "    -H 'X-Fnb-Portal-Credential-Token: $token' \"
Write-Host "    -d '{\"clientId\":\"...\",\"clientSecret\":\"...\",\"confirmationPhrase\":\"CONFIRM FNB PORTAL CREDENTIALS\"}'"
