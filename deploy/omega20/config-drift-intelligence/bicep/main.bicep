// KoreNet Omega 20 — Config Drift Intelligence infrastructure (Bicep).
// Workload identity + federated credential, the sentinel-events consumer
// subscription, and least-privilege role assignments. References existing
// shared resources.

targetScope = 'resourceGroup'

@description('Azure region for new resources.')
param location string = resourceGroup().location

@description('AKS cluster name (for the OIDC issuer).')
param aksClusterName string = 'akskoreneet'

@description('Azure Container Registry name.')
param acrName string = 'korenetsacr'

@description('Existing Service Bus namespace name.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Existing Key Vault name holding config-drift-intelligence secrets.')
param keyVaultName string

@description('Kubernetes namespace of the config-drift-intelligence workload.')
param k8sNamespace string = 'default'

@description('Kubernetes service account federated to the config-drift-intelligence identity.')
param k8sServiceAccount string = 'omega20-cfg'

@description('Resource tags.')
param tags object = {
  platform: 'korenet-omega20'
  component: 'config-drift-intelligence'
  tier: 'intelligence'
  managedBy: 'bicep'
}

resource aks 'Microsoft.ContainerService/managedClusters@2024-05-01' existing = {
  name: aksClusterName
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-11-01-preview' existing = {
  name: acrName
}

resource sbNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource sentinelEvents 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' existing = {
  parent: sbNamespace
  name: 'sentinel-events'
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource cfgIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-omega20-cfg'
  location: location
  tags: tags
}

resource cfgFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: cfgIdentity
  name: 'fic-omega20-cfg'
  properties: {
    audiences: [ 'api://AzureADTokenExchange' ]
    issuer: aks.properties.oidcIssuerProfile.issuerURL
    subject: 'system:serviceaccount:${k8sNamespace}:${k8sServiceAccount}'
  }
}

resource cfgEventsSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelEvents
  name: 'korenet-cfg-consumer'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
  }
}

var acrPullRoleId = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var sbSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
var sbReceiverRoleId = '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0'
var kvSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, cfgIdentity.id, acrPullRoleId)
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRoleId)
    principalId: cfgIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource sbSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(sbNamespace.id, cfgIdentity.id, sbSenderRoleId)
  scope: sbNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbSenderRoleId)
    principalId: cfgIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource sbReceiver 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(sbNamespace.id, cfgIdentity.id, sbReceiverRoleId)
  scope: sbNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbReceiverRoleId)
    principalId: cfgIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource kvSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, cfgIdentity.id, kvSecretsUserRoleId)
  scope: keyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId: cfgIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

@description('Client ID to annotate on the omega20-cfg service account.')
output workloadIdentityClientId string = cfgIdentity.properties.clientId
output workloadIdentityPrincipalId string = cfgIdentity.properties.principalId
output cfgConsumerSubscription string = cfgEventsSubscription.name
output aksOidcIssuerUrl string = aks.properties.oidcIssuerProfile.issuerURL
