@description('KoreNet managed messaging control plane: Azure Service Bus (topics + subscriptions), Event Hubs (hubs + consumer groups) and Event Grid topic. Replaces RabbitMQ.')

param location string = resourceGroup().location

@description('Service Bus namespace (FQDN becomes <name>.servicebus.windows.net).')
param serviceBusNamespaceName string = 'korenet-servicebus'

@description('Event Hubs namespace (FQDN becomes <name>.servicebus.windows.net). Must differ from the Service Bus namespace name.')
param eventHubsNamespaceName string = 'korenet-eventhubs'

@description('Event Grid custom topic name.')
param eventGridTopicName string = 'korenet-events'

@description('Default Service Bus subscription created on every topic and used by the API consumers.')
param subscriptionName string = 'korenet'

@description('Service Bus topics to provision. These match the topic names published by Common.Fabric MessageBus (default transport).')
param serviceBusTopics array = [
  'vault.operations'
  'approval.notification'
  'payment.approved'
  'payment.rejected'
  'payment.status.updated'
  'payment.stripe.succeeded'
  'payment.stripe.failed'
  'payment.stripe.canceled'
  'payment.stripe.charge.succeeded'
  'payment.stripe.invoice.succeeded'
  'settlement.relay'
]

@description('Event Hubs to provision (high-throughput streaming: stream.* / telemetry.* / metrics.*).')
param eventHubs array = [
  'korenet-events'
  'korenet-telemetry'
  'korenet-metrics'
]

@description('Consumer group created on every event hub and used by the API stream processors.')
param eventHubConsumerGroup string = 'korenet'

@description('Object id (principal id) of the workload/managed identity that needs data-plane access. Leave empty to skip role assignments.')
param appPrincipalId string = ''

// ---------------------------------------------------------------------------
// Azure Service Bus (Standard tier required for topics/subscriptions)
// ---------------------------------------------------------------------------
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: serviceBusNamespaceName
  location: location
  sku: {
    name: 'Standard'
    tier: 'Standard'
  }
  properties: {
    minimumTlsVersion: '1.2'
    disableLocalAuth: true
  }
}

resource serviceBusTopicResources 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [for topic in serviceBusTopics: {
  parent: serviceBus
  name: topic
  properties: {
    enablePartitioning: false
    supportOrdering: true
    defaultMessageTimeToLive: 'P14D'
  }
}]

resource serviceBusSubscriptions 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = [for (topic, i) in serviceBusTopics: {
  parent: serviceBusTopicResources[i]
  name: subscriptionName
  properties: {
    deadLetteringOnMessageExpiration: true
    maxDeliveryCount: 10
    lockDuration: 'PT1M'
  }
}]

@description('Wise webhook topics (KoreNet.API WiseWebhookService). New topics, so duplicate detection can be on: publishes carry a stable MessageId (wise:<eventId>) and a retried publish inside the window is dropped by the broker. requiresDuplicateDetection is immutable; do not move existing topics into this list.')
param wiseTopics array = [
  'wise.transfer.state_change'
  'wise.balance.credit'
  'wise.balance.debit'
  'wise.webhook.exception'
]

resource wiseTopicResources 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [for topic in wiseTopics: {
  parent: serviceBus
  name: topic
  properties: {
    enablePartitioning: false
    supportOrdering: true
    defaultMessageTimeToLive: 'P14D'
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT1H'
  }
}]

resource wiseSubscriptions 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = [for (topic, i) in wiseTopics: {
  parent: wiseTopicResources[i]
  name: subscriptionName
  properties: {
    deadLetteringOnMessageExpiration: true
    maxDeliveryCount: 10
    lockDuration: 'PT1M'
  }
}]

// ---------------------------------------------------------------------------
// Azure Event Hubs (Standard tier for consumer groups)
// ---------------------------------------------------------------------------
resource eventHubsNamespace 'Microsoft.EventHub/namespaces@2024-01-01' = {
  name: eventHubsNamespaceName
  location: location
  sku: {
    name: 'Standard'
    tier: 'Standard'
    capacity: 1
  }
  properties: {
    minimumTlsVersion: '1.2'
    disableLocalAuth: true
    isAutoInflateEnabled: true
    maximumThroughputUnits: 4
  }
}

resource eventHubResources 'Microsoft.EventHub/namespaces/eventhubs@2024-01-01' = [for hub in eventHubs: {
  parent: eventHubsNamespace
  name: hub
  properties: {
    messageRetentionInDays: 3
    partitionCount: 4
  }
}]

resource eventHubConsumerGroups 'Microsoft.EventHub/namespaces/eventhubs/consumergroups@2024-01-01' = [for (hub, i) in eventHubs: {
  parent: eventHubResources[i]
  name: eventHubConsumerGroup
}]

// ---------------------------------------------------------------------------
// Azure Event Grid custom topic (reactive notifications: event.* / notify.* / security.*)
// ---------------------------------------------------------------------------
resource eventGridTopic 'Microsoft.EventGrid/topics@2024-06-01-preview' = {
  name: eventGridTopicName
  location: location
  properties: {
    inputSchema: 'EventGridSchema'
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true
  }
}

// ---------------------------------------------------------------------------
// Data-plane role assignments for the workload identity (RBAC, no shared keys)
// ---------------------------------------------------------------------------
var serviceBusDataOwnerRoleId = '090c5cfd-751d-490a-894a-3ce6f1109419'
var eventHubsDataOwnerRoleId = 'f526a384-b230-433a-b45c-95f59c4a2dec'
var eventGridDataSenderRoleId = 'd5a91429-5739-47e2-a06b-3470a27159e7'

resource serviceBusRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(appPrincipalId)) {
  name: guid(serviceBus.id, appPrincipalId, serviceBusDataOwnerRoleId)
  scope: serviceBus
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', serviceBusDataOwnerRoleId)
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
  }
}

resource eventHubsRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(appPrincipalId)) {
  name: guid(eventHubsNamespace.id, appPrincipalId, eventHubsDataOwnerRoleId)
  scope: eventHubsNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', eventHubsDataOwnerRoleId)
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
  }
}

resource eventGridRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(appPrincipalId)) {
  name: guid(eventGridTopic.id, appPrincipalId, eventGridDataSenderRoleId)
  scope: eventGridTopic
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', eventGridDataSenderRoleId)
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
  }
}

// ---------------------------------------------------------------------------
// Outputs (feed these into app settings: Messaging:* configuration)
// ---------------------------------------------------------------------------
output serviceBusFullyQualifiedNamespace string = '${serviceBus.name}.servicebus.windows.net'
output eventHubsFullyQualifiedNamespace string = '${eventHubsNamespace.name}.servicebus.windows.net'
output eventGridEndpoint string = eventGridTopic.properties.endpoint
output eventGridTopicResourceId string = eventGridTopic.id
output serviceBusSubscriptionName string = subscriptionName
output eventHubConsumerGroupName string = eventHubConsumerGroup
