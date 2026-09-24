// ============================================================================
// JPM SOVEREIGN GENESIS Codex - Azure Bicep Template
// Version: 7.7.7 - Sovereign Genesis Edition
// Military-Grade Sovereign Financial Genesis Infrastructure
// ============================================================================

@description('Location for all resources')
param location string = resourceGroup().location

@description('Environment name')
@allowed(['dev', 'staging', 'production'])
param environment string = 'production'

@description('Genesis module version')
param genesisVersion string = '7.7.7'

@description('AKS cluster name')
param aksClusterName string = 'akskoreneet'

@description('Container registry name')
param containerRegistryName string = 'korenetsacr'

@description('Key Vault name for secrets')
param keyVaultName string = 'korenet-kv'

@description('Key Vault name for application secrets')
param appKeyVaultName string = 'koreconfigsa'

@description('Log Analytics workspace name')
param logAnalyticsName string = 'korenet-logs'

@description('Application Insights name')
param appInsightsName string = 'korenet-insights'

@description('Storage account name for Genesis artifacts')
param storageAccountName string = 'korenetgenesis'

@description('Service Bus namespace for Genesis messaging')
param serviceBusNamespace string = 'korenet-genesis-sb'

@description('PostgreSQL server name')
param postgresServerName string = 'korenet-postgres'

@description('Redis cache name')
param redisCacheName string = 'korenet-redis'

// Variables
var genesisResourcePrefix = 'jpm-genesis'
var tags = {
  environment: environment
  application: 'jpm-genesis'
  version: genesisVersion
  managedBy: 'bicep'
  compliance: 'SARB-BoA-AFRA-ACB-BIS'
}

// ============================================================================
// Storage Account for Genesis Artifacts
// ============================================================================
resource genesisStorage 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: storageAccountName
  location: location
  tags: tags
  sku: {
    name: 'Standard_ZRS'
  }
  kind: 'StorageV2'
  properties: {
    accessTier: 'Hot'
    supportsHttpsTrafficOnly: true
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    networkAcls: {
      defaultAction: 'Deny'
      bypass: 'AzureServices'
    }
    encryption: {
      services: {
        blob: {
          enabled: true
        }
        file: {
          enabled: true
        }
      }
      keySource: 'Microsoft.Storage'
    }
  }
}

// Blob containers for Genesis artifacts
resource volumesContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${genesisStorage.name}/default/genesis-volumes'
  properties: {
    publicAccess: 'None'
  }
}

resource pdfsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${genesisStorage.name}/default/genesis-pdfs'
  properties: {
    publicAccess: 'None'
  }
}

resource regulatorsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${genesisStorage.name}/default/genesis-regulators'
  properties: {
    publicAccess: 'None'
  }
}

resource flowsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${genesisStorage.name}/default/genesis-flows'
  properties: {
    publicAccess: 'None'
  }
}

resource assetsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${genesisStorage.name}/default/genesis-assets'
  properties: {
    publicAccess: 'None'
  }
}

// ============================================================================
// Service Bus for Genesis Messaging
// ============================================================================
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: serviceBusNamespace
  location: location
  tags: tags
  sku: {
    name: 'Premium'
    tier: 'Premium'
    capacity: 1
  }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
    zoneRedundant: true
  }
}

// Genesis queues
resource genesisFlowQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'genesis-flow'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource genesisComplianceQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'genesis-compliance'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource genesisSettlementQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'genesis-settlement'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

// Genesis topics
resource genesisEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'genesis-events'
  properties: {
    defaultMessageTimeToLive: 'P14D'
    maxSizeInMegabytes: 5120
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enablePartitioning: false
  }
}

// Subscriptions for Genesis events
resource omniViewSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: genesisEventsTopic
  name: 'omniview-genesis'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
  }
}

resource sentinelSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: genesisEventsTopic
  name: 'sentinel-genesis'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
  }
}

resource krptSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: genesisEventsTopic
  name: 'krpt-genesis'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
  }
}

// ============================================================================
// Key Vault Secrets for Genesis
// ============================================================================
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource appKeyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: appKeyVaultName
}

// Genesis-specific secrets
resource genesisApiKeySecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: appKeyVault
  name: 'genesis-api-key'
  properties: {
    value: 'GENESIS-${uniqueString(resourceGroup().id, 'genesis-api-key')}'
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

resource genesisSigningKeySecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: appKeyVault
  name: 'genesis-signing-key'
  properties: {
    value: 'SIGN-${uniqueString(resourceGroup().id, 'genesis-signing-key')}'
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

resource genesisEncryptionKeySecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: appKeyVault
  name: 'genesis-encryption-key'
  properties: {
    value: 'ENC-${uniqueString(resourceGroup().id, 'genesis-encryption-key')}'
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

// ============================================================================
// Log Analytics and Application Insights
// ============================================================================
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' existing = {
  name: logAnalyticsName
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' existing = {
  name: appInsightsName
}

// Genesis-specific workbook
resource genesisWorkbook 'Microsoft.Insights/workbooks@2022-04-01' = {
  name: guid(resourceGroup().id, 'genesis-workbook')
  location: location
  tags: tags
  kind: 'shared'
  properties: {
    displayName: 'JPM Genesis Dashboard'
    category: 'workbook'
    sourceId: appInsights.id
    serializedData: '{"version":"Notebook/1.0","items":[{"type":1,"content":{"json":"# JPM SOVEREIGN GENESIS Dashboard\\n\\nReal-time monitoring of the 333-step Sovereign Genesis Flow"}},{"type":3,"content":{"version":"KqlItem/1.0","query":"requests | where name contains \\"genesis\\" | summarize count() by bin(timestamp, 1h)","size":0,"title":"Genesis Requests Over Time","timeContext":{"durationMs":86400000},"queryType":0,"resourceType":"microsoft.insights/components"}}],"isLocked":false}'
  }
}

// ============================================================================
// Event Grid for Genesis Events
// ============================================================================
resource genesisEventGridTopic 'Microsoft.EventGrid/topics@2023-12-15-preview' = {
  name: '${genesisResourcePrefix}-events'
  location: location
  tags: tags
  properties: {
    inputSchema: 'CloudEventSchemaV1_0'
    publicNetworkAccess: 'Enabled'
  }
}

// ============================================================================
// Managed Identity for Genesis
// ============================================================================
resource genesisManagedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${genesisResourcePrefix}-identity'
  location: location
  tags: tags
}

// Role assignments for Genesis identity
resource keyVaultSecretsUserRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(appKeyVault.id, genesisManagedIdentity.id, 'Key Vault Secrets User')
  scope: appKeyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')
    principalId: genesisManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource storageBlobDataContributorRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(genesisStorage.id, genesisManagedIdentity.id, 'Storage Blob Data Contributor')
  scope: genesisStorage
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
    principalId: genesisManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource serviceBusDataOwnerRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, genesisManagedIdentity.id, 'Service Bus Data Owner')
  scope: serviceBus
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '090c5cfd-751d-490a-894a-3ce6f1109419')
    principalId: genesisManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// ============================================================================
// Outputs
// ============================================================================
output storageAccountName string = genesisStorage.name
output storageAccountId string = genesisStorage.id
output serviceBusNamespace string = serviceBus.name
output serviceBusId string = serviceBus.id
output eventGridTopicEndpoint string = genesisEventGridTopic.properties.endpoint
output managedIdentityClientId string = genesisManagedIdentity.properties.clientId
output managedIdentityPrincipalId string = genesisManagedIdentity.properties.principalId
