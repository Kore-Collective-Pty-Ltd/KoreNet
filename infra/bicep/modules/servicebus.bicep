// =============================================================================
// Module: servicebus.bicep
// Provisions Service Bus namespace + mandatory KoreNet operational topics.
// =============================================================================

@description('Service Bus namespace name.')
param namespaceName string

@description('Service Bus SKU tier.')
@allowed(['Basic', 'Standard', 'Premium'])
param sku string = 'Standard'

@description('Azure region.')
param location string

@description('Resource tags.')
param tags object

// ---------------------------------------------------------------------------
// Namespace
// ---------------------------------------------------------------------------

resource sbNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: namespaceName
  location: location
  tags: tags
  sku: {
    name: sku
    tier: sku
  }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true   // Entra ID auth only; no SAS keys
  }
}

// ---------------------------------------------------------------------------
// Mandatory KoreNet operational topics
// ---------------------------------------------------------------------------

var topicNames = [
  'quest-decision-log'
  'quest-campaign-events'
  'korenet-payment-errors'
  'korenet-settlement-errors'
  'korenet-compliance-errors'
  'korenet-infrastructure-errors'
  'korenet-vault-errors'
  'sentinel-events'
  'korenet-graph-events'
  'korenet-github-events'
  'korenet-card-applications'
  'korenet-card-approved'
  'korenet-card-issued'
  'korenet-card-activated'
  'korenet-card-transactions'
  'korenet-card-settlements'
  'korenet-card-disputes'
  'korenet-card-errors'
]

resource sbTopics 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [for t in topicNames: {
  name: t
  parent: sbNamespace
  properties: {
    defaultMessageTimeToLive: 'P14D'
    maxSizeInMegabytes: 1024
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enableBatchedOperations: true
    enablePartitioning: sku != 'Premium'
    supportOrdering: false
  }
}]

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

@description('Service Bus namespace resource ID.')
output namespaceId string = sbNamespace.id

@description('Service Bus namespace name.')
output namespaceName string = sbNamespace.name

@description('Service Bus namespace FQDN.')
output namespaceFqdn string = '${namespaceName}.servicebus.windows.net'

@description('List of provisioned topic names.')
output topicNames array = topicNames
