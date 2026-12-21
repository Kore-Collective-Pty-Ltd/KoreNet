// Wise webhook topics on the EXISTING primary Service Bus namespace.
// Deploys only the topics and their 'korenet' subscriptions: the namespace's
// region, SKU and auth settings are never touched by this template.

@description('Existing Service Bus namespace that hosts the Wise topics.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Subscription created on each Wise topic.')
param subscriptionName string = 'korenet'

@description('Wise webhook topics (KoreNet.API WiseWebhookService). New topics, so duplicate detection can be on: publishes carry a stable MessageId (wise:<eventId>) and a retried publish inside the window is dropped by the broker. requiresDuplicateDetection is immutable; do not move existing topics into this list.')
param wiseTopics array = [
  'wise.transfer.state_change'
  'wise.balance.credit'
  'wise.balance.debit'
  'wise.webhook.exception'
]

resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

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

output wiseTopicNames array = [for (topic, i) in wiseTopics: wiseTopicResources[i].name]
