targetScope = 'resourceGroup'

@description('Name of the existing Azure Storage account that owns the dedicated state tables.')
param storageAccountName string

@description('AKS OIDC issuer URL used by Workload Identity federation.')
param aksOidcIssuerUrl string

@description('Azure region for the user-assigned managed identities.')
param location string = resourceGroup().location

@description('Kubernetes namespace containing the KoreMessages and KoreTradeX service accounts.')
param kubernetesNamespace string

@description('Name of the existing Azure Service Bus namespace containing the infrastructure error topic.')
param serviceBusNamespaceName string

@description('Name of the existing infrastructure error topic to which KoreTradeX may publish.')
param infrastructureErrorsTopicName string = 'korenet-infrastructure-errors'

@description('Name of the KoreMessages replay table.')
@minLength(3)
@maxLength(63)
param messageReplayTableName string = 'KoreMessagesReplay'

var storageTableDataContributorRoleId = '0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3'
var serviceBusDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'

resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageAccountName
}

resource tableService 'Microsoft.Storage/storageAccounts/tableServices@2023-05-01' existing = {
  name: 'default'
  parent: storageAccount
}

resource messageReplayTable 'Microsoft.Storage/storageAccounts/tableServices/tables@2023-05-01' = {
  name: messageReplayTableName
  parent: tableService
  properties: {}
}

resource messageIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'korenet-koremessages-mi'
  location: location
}

resource messageFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  name: 'aks-koremessages'
  parent: messageIdentity
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${kubernetesNamespace}:koremessages'
    audiences: [
      'api://AzureADTokenExchange'
    ]
  }
}

resource messageReplayWriter 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(messageReplayTable.id, messageIdentity.id, storageTableDataContributorRoleId)
  scope: messageReplayTable
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageTableDataContributorRoleId)
    principalId: messageIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'KoreMessages atomic replay records on its dedicated table only.'
  }
}

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2024-01-01' existing = {
  name: serviceBusNamespaceName
}

resource infrastructureErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2024-01-01' existing = {
  name: infrastructureErrorsTopicName
  parent: serviceBusNamespace
}

resource tradingIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'korenet-koretradex-mi'
  location: location
}

resource tradingFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  name: 'aks-koretradex'
  parent: tradingIdentity
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${kubernetesNamespace}:koretradex'
    audiences: [
      'api://AzureADTokenExchange'
    ]
  }
}

resource tradingInfrastructureErrorSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(infrastructureErrorsTopic.id, tradingIdentity.id, serviceBusDataSenderRoleId)
  scope: infrastructureErrorsTopic
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataSenderRoleId)
    principalId: tradingIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'KoreTradeX publish-only access to infrastructure guard errors.'
  }
}

@description('KoreMessages Workload Identity client ID for the Helm service-account annotation.')
output messageIdentityClientId string = messageIdentity.properties.clientId

@description('Non-secret Azure Table service endpoint used by KoreMessages.')
output tableEndpoint string = 'https://${storageAccount.name}.table.${environment().suffixes.storage}'

@description('Provisioned KoreMessages replay table name.')
output messageReplayTableName string = messageReplayTable.name

@description('KoreTradeX Workload Identity client ID for the Helm service-account annotation.')
output tradingIdentityClientId string = tradingIdentity.properties.clientId

@description('Non-secret Azure Service Bus namespace FQDN used by KoreTradeX.')
output serviceBusNamespaceFqdn string = replace(replace(serviceBusNamespace.properties.serviceBusEndpoint, 'https://', ''), ':443/', '')

@description('Kubernetes namespace bound into both federated identity subjects.')
output kubernetesNamespace string = kubernetesNamespace