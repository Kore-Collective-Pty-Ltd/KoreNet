targetScope = 'resourceGroup'

@description('Azure region for the RTGS Workload Identity.')
param location string

@description('Name of the dedicated RTGS user-assigned managed identity.')
param identityName string

@description('AKS OIDC issuer URL.')
param oidcIssuerUrl string

@description('Existing Key Vault containing the private RTGS peer secrets.')
param keyVaultName string

@description('Kubernetes namespace containing the RTGS ServiceAccount.')
param serviceAccountNamespace string = 'default'

@description('Kubernetes ServiceAccount federated to this identity.')
param serviceAccountName string = 'rtgs-connector-sa'

var keyVaultSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource rtgsIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
  tags: {
    workload: 'rtgs-connector'
    securityBoundary: 'private-rtgs-egress'
    managedBy: 'bicep'
  }
}

resource rtgsFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: rtgsIdentity
  name: 'aks-rtgs-connector'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: oidcIssuerUrl
    subject: 'system:serviceaccount:${serviceAccountNamespace}:${serviceAccountName}'
  }
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource keyVaultSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: keyVault
  name: guid(keyVault.id, rtgsIdentity.id, keyVaultSecretsUserRoleId)
  properties: {
    principalId: rtgsIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      keyVaultSecretsUserRoleId
    )
    description: 'RTGS connector Workload Identity - Key Vault Secrets User on private peer secrets vault'
  }
}

output identityResourceId string = rtgsIdentity.id
output clientId string = rtgsIdentity.properties.clientId
output principalId string = rtgsIdentity.properties.principalId
output federatedCredentialName string = rtgsFederatedCredential.name
output keyVaultRoleAssignmentId string = keyVaultSecretsUser.id
