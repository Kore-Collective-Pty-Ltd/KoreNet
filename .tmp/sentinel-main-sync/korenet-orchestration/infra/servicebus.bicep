// =============================================================================
// korenet-orchestration/infra/servicebus.bicep
//
// Provisions the KoreNet Azure Service Bus namespace — the sole event
// backbone for all inter-service and workflow communication.
//
// Design principles:
//   - Premium SKU: VNet/private-endpoint integration, zone redundancy, 1 MB msgs
//   - disableLocalAuth=true: Managed Identity only; no SAS keys permitted
//   - publicNetworkAccess=Disabled: all traffic via private endpoint
//   - Dead-lettering ENABLED on every subscription: no silent message loss
//   - Duplicate detection on all topics: idempotent consumers
//   - Retention sized to regulatory minimum per domain
//
// Deploy:
//   az deployment group create \
//     --resource-group korenet-rg \
//     --template-file servicebus.bicep \
//     --parameters environment=prod logAnalyticsWorkspaceId=<id>
// =============================================================================

@description('Target environment')
@allowed(['dev', 'staging', 'prod'])
param environment string = 'prod'

@description('Azure region')
param location string = resourceGroup().location

@description('Service Bus Premium capacity units (1 | 2 | 4 | 8 | 16)')
@allowed([1, 2, 4, 8, 16])
param premiumCapacity int = 1

@description('Log Analytics workspace resource ID — required for Sentinel ingestion')
param logAnalyticsWorkspaceId string

param tags object = {
  environment: environment
  system: 'korenet'
  owner: 'platform-engineering'
  dataClassification: 'confidential'
  costCenter: 'platform'
}

// =============================================================================
// NAMESPACE
// Premium is mandatory for private endpoints, zone redundancy, and MSI-only auth.
// =============================================================================
resource sb 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: 'korenet-bus-${environment}'
  location: location
  tags: tags
  sku: { name: 'Premium'; tier: 'Premium'; capacity: premiumCapacity }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Disabled'
    disableLocalAuth: true
    zoneRedundant: true
  }
}

// =============================================================================
// TOPIC: korenet-commands
// The INTENT channel. AI orchestrator places validated, authorised commands here.
// Sole consumer: Executor Logic App (executor-sub).
// Short TTL (10 min): stale commands must NEVER execute — fail fast.
// Ordering required: single partition, no parallelism.
// =============================================================================
resource topicCommands 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-commands'
  properties: {
    defaultMessageTimeToLive: 'PT10M'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: true
    enablePartitioning: false
    maxSizeInMegabytes: 1024
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: false
  }
}

resource subCommandsExecutor 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicCommands
  name: 'executor-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT5M'
    maxDeliveryCount: 3
    enableBatchedOperations: false
    requiresSession: false
  }
}

// =============================================================================
// TOPIC: korenet-events
// Broad domain event bus. All KoreNet services emit domain events here.
// Consumers: audit pipeline, analytics, Sentinel ingestion connector.
// 7-day hot retention; cold archive (WORM Blob) handled by separate pipeline.
// =============================================================================
resource topicEvents 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-events'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: false
    enablePartitioning: true
    maxSizeInMegabytes: 5120
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: true
  }
}

resource subEventsAudit 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicEvents
  name: 'audit-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT2M'
    maxDeliveryCount: 5
    enableBatchedOperations: true
    requiresSession: false
  }
}

resource subEventsSentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicEvents
  name: 'sentinel-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT2M'
    maxDeliveryCount: 5
    enableBatchedOperations: true
    requiresSession: false
  }
}

// =============================================================================
// TOPIC: korenet-payment-errors
// Payment workflow failures. Consumer: Compensation Logic App.
// 30-day retention: regulatory minimum for payment failure records (SARB).
// =============================================================================
resource topicPaymentErrors 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-payment-errors'
  properties: {
    defaultMessageTimeToLive: 'P30D'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: true
    enablePartitioning: false
    maxSizeInMegabytes: 1024
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: false
  }
}

resource subPaymentErrorsCompensation 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicPaymentErrors
  name: 'compensation-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT5M'
    maxDeliveryCount: 3
    enableBatchedOperations: false
    requiresSession: false
  }
}

// =============================================================================
// TOPIC: korenet-settlement-errors
// Settlement / clearing failures. Consumer: Compensation Logic App.
// 30-day retention mirrors payment-errors for cross-domain consistency.
// =============================================================================
resource topicSettlementErrors 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-settlement-errors'
  properties: {
    defaultMessageTimeToLive: 'P30D'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: true
    enablePartitioning: false
    maxSizeInMegabytes: 1024
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: false
  }
}

resource subSettlementErrorsCompensation 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicSettlementErrors
  name: 'compensation-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT5M'
    maxDeliveryCount: 3
    enableBatchedOperations: false
    requiresSession: false
  }
}

// =============================================================================
// TOPIC: korenet-compliance-errors
// AML/KYC/sanctions violations, rail-separation breaches, and schema failures.
// Consumers: Compliance-Approval Logic App + Sentinel ingestion.
// 90-day hot retention. Long-term archive (7-year WORM) provisioned separately.
// Session-based subscription: per-entity ordered approval flows.
// maxDeliveryCount=1: do NOT auto-retry compliance alerts.
// =============================================================================
resource topicComplianceErrors 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-compliance-errors'
  properties: {
    defaultMessageTimeToLive: 'P90D'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: true
    enablePartitioning: false
    maxSizeInMegabytes: 1024
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: false
  }
}

resource subComplianceErrorsApproval 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicComplianceErrors
  name: 'compliance-approval-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT10M'
    maxDeliveryCount: 1
    enableBatchedOperations: false
    requiresSession: true
  }
}

resource subComplianceErrorsSentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicComplianceErrors
  name: 'sentinel-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT2M'
    maxDeliveryCount: 5
    enableBatchedOperations: false
    requiresSession: false
  }
}

// =============================================================================
// TOPIC: korenet-infra-errors
// Platform and infrastructure failures. Consumer: Sentinel playbooks, on-call.
// Partitioned: infrastructure errors can burst during incidents.
// =============================================================================
resource topicInfraErrors 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-infra-errors'
  properties: {
    defaultMessageTimeToLive: 'P7D'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: false
    enablePartitioning: true
    maxSizeInMegabytes: 2048
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: true
  }
}

resource subInfraErrorsSentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicInfraErrors
  name: 'sentinel-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT2M'
    maxDeliveryCount: 5
    enableBatchedOperations: true
    requiresSession: false
  }
}

// =============================================================================
// TOPIC: korenet-vault-errors
// Key Vault access anomalies, secret rotation failures, expiry events.
// Consumer: Vault-Security Logic App.
// Critical path: messages here must NEVER be silently dropped.
// =============================================================================
resource topicVaultErrors 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: sb
  name: 'korenet-vault-errors'
  properties: {
    defaultMessageTimeToLive: 'P30D'
    duplicateDetectionHistoryTimeWindow: 'PT5M'
    requiresDuplicateDetection: true
    supportOrdering: true
    enablePartitioning: false
    maxSizeInMegabytes: 1024
    maxMessageSizeInKilobytes: 1024
    enableBatchedOperations: false
  }
}

resource subVaultErrorsSecurity 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: topicVaultErrors
  name: 'vault-security-sub'
  properties: {
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    lockDuration: 'PT5M'
    maxDeliveryCount: 3
    enableBatchedOperations: false
    requiresSession: false
  }
}

// =============================================================================
// DIAGNOSTICS — all logs streamed to Log Analytics → Sentinel workspace
// =============================================================================
resource diagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'korenet-bus-diagnostics'
  scope: sb
  properties: {
    workspaceId: logAnalyticsWorkspaceId
    logs: [
      { category: 'OperationalLogs';       enabled: true; retentionPolicy: { days: 90; enabled: true } }
      { category: 'VNetAndIPFilteringLogs'; enabled: true; retentionPolicy: { days: 90; enabled: true } }
      { category: 'RuntimeAuditLogs';      enabled: true; retentionPolicy: { days: 90; enabled: true } }
    ]
    metrics: [
      { category: 'AllMetrics'; enabled: true; retentionPolicy: { days: 30; enabled: true } }
    ]
  }
}

// =============================================================================
// OUTPUTS
// =============================================================================
output namespaceName string = sb.name
output namespaceId string = sb.id
output namespaceEndpoint string = sb.properties.serviceBusEndpoint
output topicNames object = {
  commands:          topicCommands.name
  events:            topicEvents.name
  paymentErrors:     topicPaymentErrors.name
  settlementErrors:  topicSettlementErrors.name
  complianceErrors:  topicComplianceErrors.name
  infraErrors:       topicInfraErrors.name
  vaultErrors:       topicVaultErrors.name
}
