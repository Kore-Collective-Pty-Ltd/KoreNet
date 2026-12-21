// ============================================================
// KoreNet Control Plane — Managed Identities
// Provisions 3 workload-identity-enabled managed identities:
//   kors-golive, sentinel, kore-orchestrator
// Each MI gets:
//   - User-assigned managed identity
//   - Federated credential for AKS OIDC (korenet namespace)
//   - Role assignment on korenet-servicebus-premium (SB Data Owner)
//   - Role assignment on koreconfigsa Key Vault (Secrets User)
// Deploy: az deployment group create -g korenetprod -f control-plane-identities.bicep -p control-plane-identities.parameters.json
// ============================================================

@description('AKS OIDC issuer URL — from: az aks show -n akskoreneet -g korenetprod --query "oidcIssuerProfile.issuerUrl" -o tsv')
param aksOidcIssuerUrl string

@description('Azure region for MI resources')
param location string = 'eastus'

@description('Service Bus namespace resource ID')
param serviceBusNamespaceId string

@description('koreconfigsa Key Vault resource ID')
param koreConfigSaKeyVaultId string

// ── Role Definition IDs ───────────────────────────────────────
var sbDataOwnerRoleId     = '090c5cfd-751d-490a-894a-3ce6f1109419'  // Azure Service Bus Data Owner
var kvSecretsUserRoleId   = '4633458b-17de-408a-b874-0445c86b69e6'  // Key Vault Secrets User

// ── Component definitions ─────────────────────────────────────
var components = [
  { name: 'kors-golive',        saName: 'kors-golive-sa' }
  { name: 'sentinel',           saName: 'sentinel-sa' }
  { name: 'kore-orchestrator',  saName: 'kore-orchestrator-sa' }
]

// ── User-Assigned Managed Identities ─────────────────────────
resource managedIdentities 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = [for c in components: {
  name: 'korenet-${c.name}-mi'
  location: location
  tags: {
    'korenet-component': c.name
    'korenet-tier': 'control-plane'
    'korenet-managed-by': 'bicep'
  }
}]

// ── Federated Credentials (AKS Workload Identity) ────────────
resource federatedCredentials 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [for (c, i) in components: {
  name: 'aks-korenet-${c.saName}'
  parent: managedIdentities[i]
  properties: {
    issuer:   aksOidcIssuerUrl
    subject:  'system:serviceaccount:korenet:${c.saName}'
    audiences: ['api://AzureADTokenExchange']
  }
}]

// ── Service Bus Data Owner role assignments ───────────────────
resource sbRoleAssignments 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (c, i) in components: {
  name: guid(managedIdentities[i].id, serviceBusNamespaceId, sbDataOwnerRoleId)
  scope: resourceGroup()
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbDataOwnerRoleId)
    principalId:      managedIdentities[i].properties.principalId
    principalType:    'ServicePrincipal'
    description:      'KoreNet ${c.name} MI — Service Bus Data Owner for korenet-servicebus-premium'
  }
}]

// ── Key Vault Secrets User role assignments (koreconfigsa) ────
resource kvSecretsRoleAssignments 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (c, i) in components: {
  name: guid(managedIdentities[i].id, koreConfigSaKeyVaultId, kvSecretsUserRoleId)
  scope: resourceGroup()
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId:      managedIdentities[i].properties.principalId
    principalType:    'ServicePrincipal'
    description:      'KoreNet ${c.name} MI — Key Vault Secrets User on koreconfigsa'
  }
}]

// ── Outputs (referenced by K8s deployment pipeline) ──────────
output korsGoLiveClientId      string = managedIdentities[0].properties.clientId
output korsGoLivePrincipalId   string = managedIdentities[0].properties.principalId
output sentinelClientId        string = managedIdentities[1].properties.clientId
output sentinelPrincipalId     string = managedIdentities[1].properties.principalId
output orchestratorClientId    string = managedIdentities[2].properties.clientId
output orchestratorPrincipalId string = managedIdentities[2].properties.principalId
