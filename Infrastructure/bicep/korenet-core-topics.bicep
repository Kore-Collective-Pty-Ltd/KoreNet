// ============================================================================
// KoreNet Core Error & Operational Topics — Azure Bicep Template
// Version: 7.7.8
// Provisions the 5 core error topics + korenet-github-events + sentinel-events
// + satellite-telemetry on the existing korenet-servicebus namespace.
//
// NOTE: requiresDuplicateDetection is 'false' on every topic here to MATCH the
// live namespace. That property is IMMUTABLE in Azure Service Bus — the live
// topics were created without duplicate detection, so declaring 'true' would
// make a deployment attempt an immutable change (fails, or forces destructive
// topic recreation that would drop subscriptions + in-flight messages). Keep it
// false unless the topics are being recreated from scratch in a fresh namespace.
// ============================================================================

@description('Existing Service Bus namespace name')
param serviceBusNamespaceName string = 'korenet-servicebus'

// ============================================================================
// Reference existing Service Bus namespace
// ============================================================================
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

// ============================================================================
// Core Error Topics (5)
// These are the primary error routing topics consumed by all agents per AGENTS.md
// ============================================================================

resource paymentErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-payment-errors'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource settlementErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-settlement-errors'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource complianceErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-compliance-errors'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource infrastructureErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-infrastructure-errors'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource vaultErrorsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-vault-errors'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

// ============================================================================
// Operational Topics
// ============================================================================

resource githubEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-github-events'
  properties: {
    defaultMessageTimeToLive: 'P3D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource sentinelEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'sentinel-events'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource graphEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-graph-events'
  properties: {
    defaultMessageTimeToLive: 'P3D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

resource satelliteTelemetryTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'satellite-telemetry'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: false
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

// ============================================================================
// Subscriptions — Core Error Topics
// Each error topic gets: teams-notification (for Teams routing),
// sentinel-monitor (for Sentinel surveillance), scribe-audit (for audit trail)
// ============================================================================

// --- Payment Errors subscriptions ---
resource paymentErrors_teams 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: paymentErrorsTopic
  name: 'teams-notification'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource paymentErrors_sentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: paymentErrorsTopic
  name: 'sentinel-monitor'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource paymentErrors_scribe 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: paymentErrorsTopic
  name: 'scribe-audit'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// --- Settlement Errors subscriptions ---
resource settlementErrors_teams 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: settlementErrorsTopic
  name: 'teams-notification'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource settlementErrors_sentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: settlementErrorsTopic
  name: 'sentinel-monitor'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource settlementErrors_scribe 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: settlementErrorsTopic
  name: 'scribe-audit'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// --- Compliance Errors subscriptions ---
resource complianceErrors_teams 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: complianceErrorsTopic
  name: 'teams-notification'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource complianceErrors_sentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: complianceErrorsTopic
  name: 'sentinel-monitor'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource complianceErrors_scribe 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: complianceErrorsTopic
  name: 'scribe-audit'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// --- Infrastructure Errors subscriptions ---
resource infraErrors_teams 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: infrastructureErrorsTopic
  name: 'teams-notification'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource infraErrors_sentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: infrastructureErrorsTopic
  name: 'sentinel-monitor'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource infraErrors_scribe 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: infrastructureErrorsTopic
  name: 'scribe-audit'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// --- Vault Errors subscriptions ---
resource vaultErrors_teams 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: vaultErrorsTopic
  name: 'teams-notification'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource vaultErrors_sentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: vaultErrorsTopic
  name: 'sentinel-monitor'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource vaultErrors_scribe 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: vaultErrorsTopic
  name: 'scribe-audit'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// ============================================================================
// Subscriptions — Operational Topics
// ============================================================================

// --- GitHub Events subscriptions ---
resource githubEvents_scribe 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: githubEventsTopic
  name: 'scribe-audit'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P3D'
  }
}

resource githubEvents_inspector 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: githubEventsTopic
  name: 'inspector-gadget'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P3D'
  }
}

// --- Sentinel Events subscriptions ---
resource sentinelEvents_fleet 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelEventsTopic
  name: 'korenet-fleet-heartbeat-consumer'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource sentinelEvents_hachiko 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelEventsTopic
  name: 'hachiko-watchdog'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource sentinelEvents_mass 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelEventsTopic
  name: 'mass-surveillance'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// The Sentinel worker's own trigger feed. Every KRPT/ledger/ACK publisher writes here, so
// without this subscription the worker's state machine and SLA tiers receive nothing.
resource sentinelEvents_worker 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sentinelEventsTopic
  name: 'sentinel-worker'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P7D'
    deadLetteringOnMessageExpiration: true
  }
}

// Heartbeats share this topic but are not sentinel domain events; without this filter they
// deserialize to an empty envelope and dead-letter. Matches every other non-heartbeat
// subscriber. The auto-created $Default (1=1) rule must be deleted for this to take effect.
resource sentinelEvents_worker_noHeartbeat 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: sentinelEvents_worker
  name: 'no-agent-heartbeat'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'sys.Label IS NULL OR sys.Label <> \'agent.heartbeat\''
    }
  }
}

// --- Graph Events subscriptions ---
resource graphEvents_sentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: graphEventsTopic
  name: 'sentinel-monitor'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P3D'
  }
}

resource graphEvents_commander 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: graphEventsTopic
  name: 'commander-ops'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P3D'
  }
}

// --- Satellite Telemetry subscriptions ---
// fleetReporting.transports.telemetry = satellite-telemetry (see AGENTS.md +
// benjii-prime-fleet-inheritance.option3.yaml). Benjii Prime is the reporting
// hub; MASS correlates fleet analytics; Hachiko watches continuity.
resource satelliteTelemetry_benjiiPrime 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: satelliteTelemetryTopic
  name: 'benjii-prime-hub'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource satelliteTelemetry_mass 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: satelliteTelemetryTopic
  name: 'mass-surveillance'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

resource satelliteTelemetry_hachiko 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: satelliteTelemetryTopic
  name: 'hachiko-watchdog'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT30S'
    defaultMessageTimeToLive: 'P7D'
  }
}

// ============================================================================
// Outputs
// ============================================================================
output serviceBusNamespace string = serviceBus.name
output paymentErrorsTopicName string = paymentErrorsTopic.name
output settlementErrorsTopicName string = settlementErrorsTopic.name
output complianceErrorsTopicName string = complianceErrorsTopic.name
output infrastructureErrorsTopicName string = infrastructureErrorsTopic.name
output vaultErrorsTopicName string = vaultErrorsTopic.name
output githubEventsTopicName string = githubEventsTopic.name
output sentinelEventsTopicName string = sentinelEventsTopic.name
output graphEventsTopicName string = graphEventsTopic.name
output satelliteTelemetryTopicName string = satelliteTelemetryTopic.name
