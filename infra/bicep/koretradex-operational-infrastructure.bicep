targetScope = 'resourceGroup'

@description('AKS OIDC issuer URL used by Workload Identity federation.')
param aksOidcIssuerUrl string

@description('Azure region for the KoreTradeX user-assigned managed identity.')
param location string = resourceGroup().location

@description('Kubernetes namespace containing the KoreTradeX ServiceAccount.')
param kubernetesNamespace string = 'default'

@description('KoreTradeX Kubernetes ServiceAccount name.')
param serviceAccountName string = 'koretradex-platform'

@description('Existing Azure Service Bus namespace.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('KoreTradeX domain-event topic.')
param tradingEventsTopicName string = 'korenet-trade-events'

@description('Existing infrastructure error topic.')
param infrastructureErrorsTopicName string = 'korenet-infrastructure-errors'

var serviceBusDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2024-01-01' existing = {
  name: serviceBusNamespaceName
}

resource infrastructureErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2024-01-01' existing = {
  name: infrastructureErrorsTopicName
  parent: serviceBusNamespace
}

resource tradingEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2024-01-01' = {
  name: tradingEventsTopicName
  parent: serviceBusNamespace
  properties: {
    defaultMessageTimeToLive: 'P14D'
    enableBatchedOperations: true
    enableExpress: false
    enablePartitioning: true
    maxSizeInMegabytes: 1024
    status: 'Active'
  }
}

resource tradingIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'korenet-koretradex-mi'
  location: location
}

resource tradingFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  name: 'aks-koretradex-platform'
  parent: tradingIdentity
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${kubernetesNamespace}:${serviceAccountName}'
    audiences: [
      'api://AzureADTokenExchange'
    ]
  }
}

resource tradingDomainEventSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(tradingEventsTopic.id, tradingIdentity.id, serviceBusDataSenderRoleId)
  scope: tradingEventsTopic
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataSenderRoleId)
    principalId: tradingIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'KoreTradeX publish-only access to its domain-event topic.'
  }
}

resource tradingInfrastructureErrorSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(infrastructureErrorsTopic.id, tradingIdentity.id, serviceBusDataSenderRoleId)
  scope: infrastructureErrorsTopic
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataSenderRoleId)
    principalId: tradingIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'KoreTradeX publish-only access to infrastructure errors.'
  }
}

@description('KoreTradeX Workload Identity client ID for the Kubernetes ServiceAccount annotation.')
output tradingIdentityClientId string = tradingIdentity.properties.clientId

@description('KoreTradeX Workload Identity principal ID for RBAC verification.')
output tradingIdentityPrincipalId string = tradingIdentity.properties.principalId

@description('Provisioned KoreTradeX domain-event topic name.')
output tradingEventsTopicName string = tradingEventsTopic.name

@description('Exact federated ServiceAccount subject.')
output federatedSubject string = tradingFederatedCredential.properties.subject
