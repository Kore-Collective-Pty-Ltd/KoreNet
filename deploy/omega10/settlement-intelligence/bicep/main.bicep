// KoreNet Omega 10 — Settlement Intelligence Engine infrastructure (Bicep).
// Parity with the Terraform module: workload identity + federated credential,
// Service Bus topics, and least-privilege role assignments. References existing
// shared platform resources; never recreates them.

targetScope = 'resourceGroup'

@description('Azure region for new resources.')
param location string = resourceGroup().location

@description('AKS cluster name (for the OIDC issuer used by the federated credential).')
param aksClusterName string = 'akskoreneet'

@description('Azure Container Registry name.')
param acrName string = 'korenetsacr'

@description('Existing Service Bus namespace name.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Existing Key Vault name holding SIE secrets.')
param keyVaultName string

@description('Kubernetes namespace of the SIE workload.')
param k8sNamespace string = 'default'

@description('Kubernetes service account federated to the SIE identity.')
param k8sServiceAccount string = 'omega10-sie'

@description('Resource tags.')
param tags object = {
  platform: 'korenet-omega10'
  component: 'settlement-intelligence'
  tier: 'layer4-settlement'
  managedBy: 'bicep'
}

// ---- Existing resources ---------------------------------------------------
resource aks 'Microsoft.ContainerService/managedClusters@2024-05-01' existing = {
  name: aksClusterName
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-11-01-preview' existing = {
  name: acrName
}

resource sbNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// ---- Workload identity -----------------------------------------------------
resource sieIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-omega10-sie'
  location: location
  tags: tags
}

resource sieFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: sieIdentity
  name: 'fic-omega10-sie'
  properties: {
    audiences: [ 'api://AzureADTokenExchange' ]
    issuer: aks.properties.oidcIssuerProfile.issuerURL
    subject: 'system:serviceaccount:${k8sNamespace}:${k8sServiceAccount}'
  }
}

// ---- Service Bus topics ----------------------------------------------------
resource settlementEvents 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sbNamespace
  name: 'settlement-events'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enableBatchedOperations: true
  }
}

resource settlementErrors 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sbNamespace
  name: 'korenet-settlement-errors'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P14D'
    enableBatchedOperations: true
  }
}

resource scribeSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: settlementEvents
  name: 'korenet-sie-scribe'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
  }
}

// ---- Role definitions (built-in GUIDs) ------------------------------------
var acrPullRoleId = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var sbSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
var sbReceiverRoleId = '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0'
var kvSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource acrPull 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(acr.id, sieIdentity.id, acrPullRoleId)
  scope: acr
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', acrPullRoleId)
    principalId: sieIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource sbSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(sbNamespace.id, sieIdentity.id, sbSenderRoleId)
  scope: sbNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbSenderRoleId)
    principalId: sieIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource sbReceiver 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(sbNamespace.id, sieIdentity.id, sbReceiverRoleId)
  scope: sbNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbReceiverRoleId)
    principalId: sieIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource kvSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, sieIdentity.id, kvSecretsUserRoleId)
  scope: keyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId: sieIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// ---- Outputs ---------------------------------------------------------------
@description('Client ID to annotate on the omega10-sie service account.')
output workloadIdentityClientId string = sieIdentity.properties.clientId

@description('Principal (object) ID of the SIE managed identity.')
output workloadIdentityPrincipalId string = sieIdentity.properties.principalId

output settlementEventsTopic string = settlementEvents.name
output settlementErrorsTopic string = settlementErrors.name
output aksOidcIssuerUrl string = aks.properties.oidcIssuerProfile.issuerURL
