// ============================================================
// KoreNet Auditor MCP — Workload Identity Federation
//
// Creates the federated credential binding between the
// uami-mcp-auditor managed identity and the AKS ServiceAccount
// (mcp-auditor-sa in korenet namespace).
//
// This is the ONLY identity federation for the auditor.
// The auditor has NO Key Vault access, NO Service Bus send,
// and NO runbook/payment/settlement execution capability.
//
// Deploy:
//   az deployment group create \
//     -g korenetprod \
//     -f auditor-identity-federation.bicep \
//     -p aksOidcIssuerUrl="$(az aks show -n akskoreneet -g korenetprod --query 'oidcIssuerProfile.issuerUrl' -o tsv)"
// ============================================================

@description('AKS OIDC issuer URL — from: az aks show -n akskoreneet -g korenetprod --query "oidcIssuerProfile.issuerUrl" -o tsv')
param aksOidcIssuerUrl string

@description('Azure region')
param location string = 'southafricanorth'

@description('Environment prefix matching the mcp-infra deployment')
param prefix string = 'korenet-prod'

// Reference the existing auditor managed identity created by mcp-infra.bicep
resource uamiAuditor 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'uami-mcp-auditor-${prefix}'
}

// Federated credential: AKS Workload Identity binds this UAMI to the
// mcp-auditor-sa ServiceAccount in the korenet namespace.
resource auditorFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  name: 'aks-korenet-mcp-auditor-sa'
  parent: uamiAuditor
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:korenet:mcp-auditor-sa'
    audiences: ['api://AzureADTokenExchange']
  }
}

output auditorClientId string = uamiAuditor.properties.clientId
output auditorPrincipalId string = uamiAuditor.properties.principalId
