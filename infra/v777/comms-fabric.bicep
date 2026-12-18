// ===========================================================================
// KoreNet Universal Communication Fabric V777 — Eventing redundancy IaC
// ---------------------------------------------------------------------------
// Provisions the secondary/tertiary/quaternary redundancy tiers + dedup cache
// declared in config/fleet/communication-fabric.v777.yaml#redundancyTiers.
//   Secondary  : Service Bus topics (on an EXISTING namespace)
//   Tertiary   : Event Hub namespace + hub (high-throughput mirror)
//   Quaternary : Event Grid topic (domain events / callbacks)
//   Dedup/cache: Azure Cache for Redis (dedup window + hot state)
//
// No secrets are declared inline. Access is via Workload Identity / RBAC at
// runtime; this template provisions resources + diagnostic settings only.
// Deploy ONLY via Scripts/v777/deploy-fabric.ps1 (gated) or the gated runbook
// RB-V777-EVENTING-PROVISION-001. `what-if` before every apply.
// ===========================================================================
targetScope = 'resourceGroup'

@description('Azure region for V777 eventing resources. Defaults to the resource group location.')
param location string = resourceGroup().location

@description('Environment discriminator (e.g. prod, staging). Used in resource names and tags.')
@allowed([
  'prod'
  'staging'
  'dev'
])
param environment string = 'prod'

@description('Name of the EXISTING Service Bus namespace that carries the secondary tier.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Service Bus topic names to ensure exist for the secondary redundancy tier.')
param serviceBusTopicNames array = [
  'korenet-payment-errors'
  'korenet-settlement-errors'
  'korenet-compliance-errors'
  'korenet-infrastructure-errors'
  'korenet-vault-errors'
  'korenet-graph-events'
  'korenet-github-events'
  'sentinel-events'
  'satellite-telemetry'
]

@description('Event Hub namespace SKU for the tertiary mirror tier.')
@allowed([
  'Standard'
  'Premium'
])
param eventHubSku string = 'Standard'

@description('Event Hub throughput units (steady-state minimum; auto-inflate raises on load).')
@minValue(1)
@maxValue(20)
param eventHubCapacity int = 1

@description('Log Analytics workspace resource ID for diagnostic settings (observability).')
param logAnalyticsWorkspaceId string

@description('Common resource tags.')
param tags object = {
  fabric: 'v777'
  component: 'communication-fabric'
  managedBy: 'infra/v777/comms-fabric.bicep'
  environment: environment
}

var namePrefix = 'korenet-v777-${environment}'

// ---------------------------------------------------------------------------
// Secondary tier — Service Bus topics on the existing namespace
// ---------------------------------------------------------------------------
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource serviceBusTopics 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [
  for topicName in serviceBusTopicNames: {
    parent: serviceBusNamespace
    name: topicName
    properties: {
      // Duplicate detection window matches spec redundancyTiers.deduplication.windowSeconds (600s).
      requiresDuplicateDetection: true
      duplicateDetectionHistoryTimeWindow: 'PT10M'
      supportOrdering: true
      enablePartitioning: false
      defaultMessageTimeToLive: 'P14D'
    }
  }
]

// ---------------------------------------------------------------------------
// Tertiary tier — Event Hub namespace + hub (high-throughput mirror)
// ---------------------------------------------------------------------------
resource eventHubNamespace 'Microsoft.EventHub/namespaces@2024-01-01' = {
  name: '${namePrefix}-eh'
  location: location
  tags: tags
  sku: {
    name: eventHubSku
    tier: eventHubSku
    capacity: eventHubCapacity
  }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    isAutoInflateEnabled: true
    maximumThroughputUnits: 20
    zoneRedundant: true
  }
}

resource eventHub 'Microsoft.EventHub/namespaces/eventhubs@2024-01-01' = {
  parent: eventHubNamespace
  name: 'v777-comms-mirror'
  properties: {
    messageRetentionInDays: 7
    partitionCount: 4
  }
}

resource eventHubDiag 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  scope: eventHubNamespace
  name: 'v777-eh-diag'
  properties: {
    workspaceId: logAnalyticsWorkspaceId
    logs: [
      {
        categoryGroup: 'allLogs'
        enabled: true
      }
    ]
    metrics: [
      {
        category: 'AllMetrics'
        enabled: true
      }
    ]
  }
}

// ---------------------------------------------------------------------------
// Quaternary tier — Event Grid topic (domain events + inbound callbacks)
// ---------------------------------------------------------------------------
resource eventGridTopic 'Microsoft.EventGrid/topics@2024-06-01-preview' = {
  name: '${namePrefix}-eg'
  location: location
  tags: tags
  sku: {
    name: 'Basic'
  }
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    inputSchema: 'CloudEventSchemaV1_0'
    publicNetworkAccess: 'Enabled'
    minimumTlsVersionAllowed: '1.2'
    disableLocalAuth: true // force Entra/RBAC auth — no shared-key
  }
}

resource eventGridDiag 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  scope: eventGridTopic
  name: 'v777-eg-diag'
  properties: {
    workspaceId: logAnalyticsWorkspaceId
    logs: [
      {
        categoryGroup: 'allLogs'
        enabled: true
      }
    ]
    metrics: [
      {
        category: 'AllMetrics'
        enabled: true
      }
    ]
  }
}

// ---------------------------------------------------------------------------
// Dedup / cache tier — Azure Cache for Redis
// ---------------------------------------------------------------------------
resource redis 'Microsoft.Cache/redis@2024-03-01' = {
  name: '${namePrefix}-redis'
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'Standard'
      family: 'C'
      capacity: 1
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.2'
    redisConfiguration: {
      'maxmemory-policy': 'volatile-lru'
    }
  }
}

// ---------------------------------------------------------------------------
// Outputs — consumed by verify-fabric.ps1 -Mode Live
// ---------------------------------------------------------------------------
output eventHubNamespaceName string = eventHubNamespace.name
output eventHubName string = eventHub.name
output eventGridTopicEndpoint string = eventGridTopic.properties.endpoint
output redisHostName string = redis.properties.hostName
output provisionedServiceBusTopics array = serviceBusTopicNames
