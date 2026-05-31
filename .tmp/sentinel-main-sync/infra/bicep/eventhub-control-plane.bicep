@description('EventHub namespace name')
param namespaceName string

@description('Azure region for all resources')
param location string = resourceGroup().location

@description('SKU tier for the EventHub namespace')
@allowed(['Basic', 'Standard', 'Premium'])
param skuTier string = 'Standard'

@description('Throughput units (applies to Standard tier)')
param throughputUnits int = 1

@description('Message retention in days')
param messageRetentionInDays int = 7

@description('Partition count for the control-plane hub')
param partitionCount int = 4

@description('Tags to apply to all resources')
param tags object = {}

// ─── EventHub Namespace ───────────────────────────────────────────────────────
resource ehNamespace 'Microsoft.EventHub/namespaces@2024-01-01' = {
  name: namespaceName
  location: location
  tags: tags
  sku: {
    name: skuTier
    tier: skuTier
    capacity: throughputUnits
  }
  properties: {
    isAutoInflateEnabled: false
    kafkaEnabled: true
    zoneRedundant: true
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: true  // Managed Identity only — no SAS
  }
}

// ─── Control-Plane Hub ────────────────────────────────────────────────────────
resource controlPlaneHub 'Microsoft.EventHub/namespaces/eventhubs@2024-01-01' = {
  parent: ehNamespace
  name: 'korenet-control-plane'
  properties: {
    messageRetentionInDays: messageRetentionInDays
    partitionCount: partitionCount
    status: 'Active'
  }
}

// ─── Consumer Groups ──────────────────────────────────────────────────────────
var consumerGroups = [
  '$Default'
  'la-sentinel-halt'
  'la-drift-breach'
  'la-envelope-fail'
  'la-settlement-stall'
  'orchestrator-preflight'
  'metrics-scraper'
]

resource consumerGroup 'Microsoft.EventHub/namespaces/eventhubs/consumergroups@2024-01-01' = [
  for group in consumerGroups: {
    parent: controlPlaneHub
    name: group
  }
]

// ─── Authorization Rule (Listen-only for Logic Apps) ─────────────────────────
resource listenRule 'Microsoft.EventHub/namespaces/eventhubs/authorizationRules@2024-01-01' = {
  parent: controlPlaneHub
  name: 'LogicAppsListen'
  properties: {
    rights: ['Listen']
  }
}

// ─── Managed Identity Sender Role (for orchestrator etc.) ────────────────────
// Assign "Azure Event Hubs Data Sender" at namespace scope via roleAssignment in your RBAC module.
// Role ID: 2b629674-e913-4c01-ae53-ef4638d8f975

// ─── Outputs ─────────────────────────────────────────────────────────────────
@description('EventHub namespace FQDN')
output namespaceFqdn string = '${ehNamespace.name}.servicebus.windows.net'

@description('Control-plane hub resource ID')
output controlPlaneHubId string = controlPlaneHub.id

@description('Listen-only connection rule resource ID (for Logic Apps)')
output listenRuleId string = listenRule.id
