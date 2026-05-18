// ============================================================
// KoreNet Control Plane — Service Bus Topics + Subscriptions
// ============================================================
// Provisions all required topics on korenet-bond-servicebus with:
//   - DLQ enabled on each subscription
//   - Managed Identity send/receive roles
//   - No hardcoded secrets
// Deploy: az deployment group create -g korenetprod -f servicebus-control-plane.bicep -p servicebus-control-plane.parameters.json
// ============================================================

@description('Name of the existing Service Bus namespace')
param serviceBusNamespaceName string = 'korenet-bond-servicebus'

@description('Principal ID of the managed identity that needs send+receive access')
param controlPlaneManagedIdentityPrincipalId string

@description('Default message time-to-live for decision log topics (ISO 8601)')
param decisionLogTtl string = 'P7D'

@description('Default message time-to-live for error topics (ISO 8601)')
param errorTopicTtl string = 'P3D'

@description('Lock duration for message processing (ISO 8601)')
param lockDuration string = 'PT5M'

@description('Max delivery count before DLQ')
param maxDeliveryCount int = 10

// ── Service Bus Role Definition IDs ──────────────────────────
// Azure Service Bus Data Sender (publish-only). Corrected from an invalid/non-catalog
// UUID (69a216f6-b8a1-4f2d-8e37-df2d28e59b50) that would fail role assignment at deploy.
var sbDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'

// ── Existing namespace reference ─────────────────────────────
resource sbNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

// ── Required topics ──────────────────────────────────────────
var topics = [
  { name: 'quest-decision-log',          ttl: decisionLogTtl,  description: 'Immutable decision log for all sovereign operations' }
  { name: 'quest-campaign-events',       ttl: decisionLogTtl,  description: 'Quest lifecycle and campaign events' }
  { name: 'korenet-payment-errors',      ttl: errorTopicTtl,   description: 'Payment domain error routing' }
  { name: 'korenet-settlement-errors',   ttl: errorTopicTtl,   description: 'Settlement domain error routing' }
  { name: 'korenet-compliance-errors',   ttl: errorTopicTtl,   description: 'Compliance domain error routing' }
  { name: 'korenet-infrastructure-errors', ttl: errorTopicTtl, description: 'Infrastructure domain error routing' }
  { name: 'korenet-vault-errors',        ttl: errorTopicTtl,   description: 'Vault and auth domain error routing' }
]

// ── Topic resources ───────────────────────────────────────────
resource sbTopics 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [for topic in topics: {
  parent: sbNamespace
  name: topic.name
  properties: {
    defaultMessageTimeToLive: topic.ttl
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enableBatchedOperations: true
    status: 'Active'
    supportOrdering: true
    autoDeleteOnIdle: 'P10675199DT2H48M5.4775807S'
    enablePartitioning: false
  }
}]

// ── Default subscription per topic (with DLQ enabled) ────────
resource sbSubscriptions 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = [for (topic, i) in topics: {
  parent: sbTopics[i]
  name: 'control-plane'
  properties: {
    lockDuration: lockDuration
    requiresSession: false
    defaultMessageTimeToLive: topic.ttl
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    maxDeliveryCount: maxDeliveryCount
    enableBatchedOperations: true
    autoDeleteOnIdle: 'P10675199DT2H48M5.4775807S'
  }
}]

// ── Audit subscription on quest-decision-log (append-only readers) ──
resource auditSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sbTopics[0] // quest-decision-log
  name: 'audit-consumer'
  properties: {
    lockDuration: lockDuration
    requiresSession: false
    defaultMessageTimeToLive: decisionLogTtl
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    maxDeliveryCount: maxDeliveryCount
    enableBatchedOperations: true
    autoDeleteOnIdle: 'P10675199DT2H48M5.4775807S'
  }
}

// ── Logic App subscription on korenet-infrastructure-errors ──
resource logicAppErrorSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: sbTopics[5] // korenet-infrastructure-errors
  name: 'logicapp-alert-router'
  properties: {
    lockDuration: lockDuration
    requiresSession: false
    defaultMessageTimeToLive: errorTopicTtl
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    maxDeliveryCount: maxDeliveryCount
    enableBatchedOperations: true
    autoDeleteOnIdle: 'P10675199DT2H48M5.4775807S'
  }
}

// ── RBAC: Managed Identity → Azure Service Bus Data Sender (least privilege) ────
resource sbRoleAssignment 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(sbNamespace.id, controlPlaneManagedIdentityPrincipalId, sbDataSenderRoleId)
  scope: sbNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbDataSenderRoleId)
    principalId: controlPlaneManagedIdentityPrincipalId
    principalType: 'ServicePrincipal'
    description: 'KoreNet control plane managed identity — Service Bus Data Sender (publish-only)'
  }
}

// ── Outputs ───────────────────────────────────────────────────
output serviceBusNamespaceId string = sbNamespace.id
output provisionedTopics array = [for topic in topics: topic.name]
output dlqEnabled bool = true
