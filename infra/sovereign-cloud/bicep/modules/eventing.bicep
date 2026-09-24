// KoreNet Sovereign Cloud — Event Hub (high-volume streams) + Event Grid (fan-out).
@description('Region for the resources.')
param location string
@description('Event Hub namespace name (globally unique).')
param eventHubNamespaceName string
@description('Event Grid topic name (globally unique).')
param eventGridTopicName string
@description('Environment tag.')
param environment string
@description('Event hub name for the Event Fabric high-volume stream.')
param eventHubName string = 'korenet-events'

resource ehNamespace 'Microsoft.EventHub/namespaces@2024-01-01' = {
  name: eventHubNamespaceName
  location: location
  sku: { name: 'Standard', tier: 'Standard', capacity: 1 }
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    zoneRedundant: true
  }
}

resource eventHub 'Microsoft.EventHub/namespaces/eventhubs@2024-01-01' = {
  parent: ehNamespace
  name: eventHubName
  properties: {
    messageRetentionInDays: 7
    partitionCount: 4
  }
}

resource egTopic 'Microsoft.EventGrid/topics@2023-12-15-preview' = {
  name: eventGridTopicName
  location: location
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    inputSchema: 'EventGridSchema'
    publicNetworkAccess: 'Enabled'
    minimumTlsVersionAllowed: '1.2'
  }
}

output eventHubNamespaceFqdn string = '${eventHubNamespaceName}.servicebus.windows.net'
output eventHubName string = eventHub.name
output eventGridEndpoint string = egTopic.properties.endpoint
