// KoreNet Sovereign Cloud — Service Bus namespace + doctrine error topics.
@description('Region for the namespace.')
param location string
@description('Namespace name (globally unique).')
param namespaceName string
@description('Environment tag.')
param environment string

// Doctrine topics (copilot-instructions.md §7 / AGENTS.md error routing).
var topicNames = [
  'korenet-payment-errors'
  'korenet-settlement-errors'
  'korenet-compliance-errors'
  'korenet-infrastructure-errors'
  'korenet-vault-errors'
  'sentinel-events'
  'korenet-github-events'
  'korenet-graph-events'
]

resource namespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: namespaceName
  location: location
  sku: { name: 'Premium', tier: 'Premium', capacity: 1 } // Premium enables Geo-DR
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    zoneRedundant: true
  }
}

resource topics 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [
  for t in topicNames: {
    parent: namespace
    name: t
    properties: {
      defaultMessageTimeToLive: 'P14D'
      enablePartitioning: false
      supportOrdering: true
      requiresDuplicateDetection: true
      duplicateDetectionHistoryTimeWindow: 'PT10M'
    }
  }
]

output namespaceId string = namespace.id
output namespaceFqdn string = replace(
  replace(namespace.properties.serviceBusEndpoint, 'https://', ''),
  ':443/',
  ''
)
