#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Wire an AKS Workload-Identity federated credential onto a User-Assigned Managed
  Identity (UAMI) and (optionally) annotate the target Kubernetes ServiceAccount.

.DESCRIPTION
  Post-deployment runtime cutover helper for KoreNet identity segregation.

  Primary use: after the gated HSM signing deploy
    `az deployment group create -g korenet-eastus2 \
        -f Infrastructure/bicep/hsm-signing/main.bicep \
        -p Infrastructure/bicep/hsm-signing/main.uami.bicepparam`
  creates UAMI `id-korenet-lick-signer`, this script federates that UAMI to the
  .NET LICK signer workload's ServiceAccount so the signer authenticates to Key
  Vault via Workload Identity (managed identity) instead of a client-secret SP.

  Secondary use: migrating the stripe-webhook-injector off the shared SP 806affba
  (blocked 2026-07-16 by a Conditional Access policy, AADSTS53003) onto a UAMI.
  Managed-identity / federated token exchange is not subject to that SP
  client-secret CA policy.

  SAFE BY DEFAULT: runs in -WhatIf mode unless -Execute is passed. Never handles
  secrets. Uses az CLI (DefaultAzureCredential / current az login context).

.NOTES
  Requires: az CLI (logged in, correct subscription), kubectl (for -AnnotateServiceAccount).
  Doctrine: no secrets, OIDC/Workload-Identity only, least privilege.
#>
[CmdletBinding()]
param(
  # UAMI created by the gated bicep deploy.
  [string] $UamiName = 'id-korenet-lick-signer',
  [string] $ResourceGroup = 'korenet-eastus2',

  # AKS OIDC issuer (akskoreneet / RG korenetprod). Resolve with:
  #   az aks show -g korenetprod -n akskoreneet --query oidcIssuerProfile.issuerUrl -o tsv
  [string] $OidcIssuer = 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/',

  # Target workload ServiceAccount that the UAMI is federated to.
  [Parameter(Mandatory = $true)] [string] $Namespace,
  [Parameter(Mandatory = $true)] [string] $ServiceAccount,

  # Name for the federated credential on the UAMI (must be unique per UAMI).
  [string] $FederatedCredentialName,

  # Also annotate + label the k8s ServiceAccount for Workload Identity.
  [switch] $AnnotateServiceAccount,

  # Actually perform changes. Omit for a dry run (default).
  [switch] $Execute
)

$ErrorActionPreference = 'Stop'
$correlationId = [guid]::NewGuid().ToString()
if (-not $FederatedCredentialName) {
  $FederatedCredentialName = "fc-$Namespace-$ServiceAccount"
}
$subject = "system:serviceaccount:${Namespace}:${ServiceAccount}"
$audience = 'api://AzureADTokenExchange'

function Write-Log([string]$sev, [string]$msg) {
  $entry = [ordered]@{
    timestamp     = (Get-Date).ToUniversalTime().ToString('o')
    severity      = $sev
    source        = 'wire_federated_credential.ps1'
    correlationId = $correlationId
    message       = $msg
  }
  Write-Host ($entry | ConvertTo-Json -Compress)
}

Write-Log 'INFO' "Plan: federate UAMI '$UamiName' (rg=$ResourceGroup) -> subject '$subject' (fc='$FederatedCredentialName', audience=$audience). Execute=$($Execute.IsPresent)"

# 1. Resolve the UAMI (must already exist from the gated bicep deploy).
$uami = az identity show --name $UamiName --resource-group $ResourceGroup --only-show-errors 2>$null | ConvertFrom-Json
if (-not $uami) {
  Write-Log 'HIGH' "UAMI '$UamiName' not found in rg '$ResourceGroup'. Run the gated HSM/UAMI bicep deploy first. Aborting."
  exit 1
}
Write-Log 'INFO' "UAMI resolved: clientId=$($uami.clientId) principalId=$($uami.principalId)"

# 2. Skip if the federated credential subject already exists (idempotent).
$existing = az identity federated-credential list --identity-name $UamiName --resource-group $ResourceGroup --only-show-errors 2>$null | ConvertFrom-Json
$match = $existing | Where-Object { $_.subject -eq $subject -and $_.issuer -eq $OidcIssuer }
if ($match) {
  Write-Log 'INFO' "Federated credential for subject '$subject' already exists ('$($match.name)'). No-op."
} else {
  if ($Execute) {
    az identity federated-credential create `
      --name $FederatedCredentialName `
      --identity-name $UamiName `
      --resource-group $ResourceGroup `
      --issuer $OidcIssuer `
      --subject $subject `
      --audiences $audience `
      --only-show-errors | Out-Null
    Write-Log 'INFO' "Created federated credential '$FederatedCredentialName'."
  } else {
    Write-Log 'INFO' "[dry-run] would create federated credential '$FederatedCredentialName'. Re-run with -Execute to apply."
  }
}

# 3. Optionally annotate + label the ServiceAccount so pods use Workload Identity.
if ($AnnotateServiceAccount) {
  $annotate = "azure.workload.identity/client-id=$($uami.clientId)"
  if ($Execute) {
    kubectl -n $Namespace annotate serviceaccount $ServiceAccount $annotate --overwrite | Out-Null
    Write-Log 'INFO' "Annotated SA $Namespace/$ServiceAccount with $annotate"
    Write-Log 'INFO' "Reminder: add label 'azure.workload.identity/use: \"true\"' to the WORKLOAD pod template (not the SA) so the webhook injects the projected token."
  } else {
    Write-Log 'INFO' "[dry-run] would annotate SA $Namespace/$ServiceAccount with $annotate (and workload pod template needs label azure.workload.identity/use=true)."
  }
}

Write-Log 'INFO' 'Done. Grant the UAMI Key Vault access separately (access-policy keys:get,sign,verify or Key Vault Crypto User RBAC) if not already handled by the bicep deploy.'
