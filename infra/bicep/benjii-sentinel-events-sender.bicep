targetScope = 'resourceGroup'

@description('Existing Service Bus namespace authorized for this repair.')
@allowed([
  'korenet-servicebus-premium'
])
param serviceBusNamespaceName string

@description('Existing topic authorized for Benjii Prime event publication.')
@allowed([
  'sentinel-events'
])
param topicName string

@description('Object ID of the existing shared fleet managed identity used by Benjii Prime.')
@allowed([
  '0706e7a9-0b17-4d66-b89e-77565c35d73f'
])
param managedIdentityPrincipalId string

var senderRoleDefinitionId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39')

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource eventTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' existing = {
  parent: serviceBusNamespace
  name: topicName
}

resource eventSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(eventTopic.id, managedIdentityPrincipalId, senderRoleDefinitionId)
  scope: eventTopic
  properties: {
    principalId: managedIdentityPrincipalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: senderRoleDefinitionId
  }
}

output roleAssignmentId string = eventSender.id
output topicScope string = eventTopic.id
