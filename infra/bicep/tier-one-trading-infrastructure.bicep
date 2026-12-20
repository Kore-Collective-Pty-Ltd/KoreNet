targetScope = 'resourceGroup'

@description('AKS OIDC issuer URL used by Workload Identity federation.')
param aksOidcIssuerUrl string

@description('Azure region for the Tier One user-assigned managed identity.')
param location string = resourceGroup().location

@description('Kubernetes namespace containing the Tier One ServiceAccount.')
param kubernetesNamespace string = 'default'

@description('Tier One Kubernetes ServiceAccount name.')
param serviceAccountName string = 'tier-one-trading'

@description('Existing Azure Service Bus namespace.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Existing Key Vault containing the Teams webhook secret.')
param keyVaultName string = 'koreconfigsa'

var serviceBusDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
var keyVaultSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'
var topicNames = [
  'quest-decision-log'
  'korenet-compliance-errors'
  'korenet-infrastructure-errors'
]

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2024-01-01' existing = {
  name: serviceBusNamespaceName
}

resource topics 'Microsoft.ServiceBus/namespaces/topics@2024-01-01' existing = [for topicName in topicNames: {
  name: topicName
  parent: serviceBusNamespace
}]

resource keyVault 'Microsoft.KeyVault/vaults@2024-11-01' existing = {
  name: keyVaultName
}

resource tierOneIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'korenet-tier-one-trading-mi'
  location: location
}

resource tierOneFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  name: 'aks-tier-one-trading'
  parent: tierOneIdentity
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${kubernetesNamespace}:${serviceAccountName}'
    audiences: [
      'api://AzureADTokenExchange'
    ]
  }
}

resource topicSenderRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for (topicName, index) in topicNames: {
  name: guid(topics[index].id, tierOneIdentity.id, serviceBusDataSenderRoleId)
  scope: topics[index]
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataSenderRoleId)
    principalId: tierOneIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'Tier One publish-only access to ${topicName}.'
  }
}]

resource keyVaultSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, tierOneIdentity.id, keyVaultSecretsUserRoleId)
  scope: keyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultSecretsUserRoleId)
    principalId: tierOneIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'Tier One read-only access to Key Vault secret values through CSI.'
  }
}

@description('Tier One Workload Identity client ID for the Kubernetes manifest.')
output identityClientId string = tierOneIdentity.properties.clientId

@description('Tier One Workload Identity principal ID for RBAC verification.')
output identityPrincipalId string = tierOneIdentity.properties.principalId

@description('Exact federated Kubernetes ServiceAccount subject.')
output federatedSubject string = tierOneFederatedCredential.properties.subject
