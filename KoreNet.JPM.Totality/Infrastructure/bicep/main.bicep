// JPM Totality Infrastructure - Main Deployment Template
// Version: 7.7.7
// Kore Collective Pty Ltd (2020/118214/07)

targetScope = 'resourceGroup'

// Parameters
@description('Environment name')
@allowed(['development', 'staging', 'production'])
param environment string = 'production'

@description('Location for resources')
param location string = resourceGroup().location

@description('AKS cluster name')
param aksClusterName string = 'akskoreneet'

@description('Container registry name')
param acrName string = 'korenetsacr'

@description('Key Vault name')
param keyVaultName string = 'korenet-kv'

@description('Log Analytics workspace name')
param logAnalyticsName string = 'jpm-totality-logs'

@description('Application Insights name')
param appInsightsName string = 'jpm-totality-insights'

@description('Redis Cache name')
param redisName string = 'jpm-totality-redis'

@description('Service Bus namespace name')
param serviceBusName string = 'jpm-totality-bus'

@description('Storage account name')
param storageAccountName string = 'jpmtotalitystorage'

@description('Tags for all resources')
param tags object = {
  Environment: environment
  Application: 'JPM-Totality'
  Version: '7.7.7'
  ManagedBy: 'Bicep'
  Owner: 'Kore Collective'
}

// Existing Resources
resource aksCluster 'Microsoft.ContainerService/managedClusters@2024-01-01' existing = {
  name: aksClusterName
}

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// Log Analytics Workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: logAnalyticsName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 90
    features: {
      enableLogAccessUsingOnlyResourcePermissions: true
    }
    workspaceCapping: {
      dailyQuotaGb: 10
    }
  }
}

// Application Insights
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: appInsightsName
  location: location
  tags: tags
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
    IngestionMode: 'LogAnalytics'
    publicNetworkAccessForIngestion: 'Enabled'
    publicNetworkAccessForQuery: 'Enabled'
    RetentionInDays: 90
  }
}

// Redis Cache
resource redis 'Microsoft.Cache/redis@2023-08-01' = {
  name: redisName
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'Premium'
      family: 'P'
      capacity: 1
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.2'
    redisConfiguration: {
      'maxmemory-policy': 'volatile-lru'
      'maxfragmentationmemory-reserved': '125'
      'maxmemory-delta': '125'
      'maxmemory-reserved': '125'
    }
    publicNetworkAccess: 'Disabled'
  }
}

// Service Bus Namespace
resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: serviceBusName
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
    disableLocalAuth: false
    zoneRedundant: true
  }
}

// Service Bus Queues
resource paymentQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'payment-events'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    enableBatchedOperations: true
    deadLetteringOnMessageExpiration: true
  }
}

resource complianceQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'compliance-events'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    enableBatchedOperations: true
    deadLetteringOnMessageExpiration: true
  }
}

resource callbackQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'callback-events'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    enableBatchedOperations: true
    deadLetteringOnMessageExpiration: true
  }
}

// Service Bus Topics
resource settlementTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'settlement-events'
  properties: {
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

resource ullTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBus
  name: 'ull-broadcasts'
  properties: {
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: false
    enableBatchedOperations: true
  }
}

// Storage Account
resource storageAccount 'Microsoft.Storage/storageAccounts@2023-01-01' = {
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
      defaultAction: 'Allow'
      bypass: 'AzureServices'
    }
  }
}

// Blob Containers
resource documentsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccount.name}/default/documents'
  properties: {
    publicAccess: 'None'
  }
}

resource reportsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccount.name}/default/reports'
  properties: {
    publicAccess: 'None'
  }
}

resource auditContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccount.name}/default/audit'
  properties: {
    publicAccess: 'None'
  }
}

// Managed Identity for JPM Totality Services
resource jpmTotalityIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'jpm-totality-identity'
  location: location
  tags: tags
}

// Key Vault Access Policy for Managed Identity
resource keyVaultAccessPolicy 'Microsoft.KeyVault/vaults/accessPolicies@2023-07-01' = {
  name: '${keyVaultName}/add'
  properties: {
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: jpmTotalityIdentity.properties.principalId
        permissions: {
          secrets: ['get', 'list']
          certificates: ['get', 'list']
          keys: ['get', 'list', 'sign', 'verify']
        }
      }
    ]
  }
}

// Action Group for Alerts
resource actionGroup 'Microsoft.Insights/actionGroups@2023-01-01' = {
  name: 'jpm-totality-alerts'
  location: 'global'
  tags: tags
  properties: {
    groupShortName: 'JPMAlerts'
    enabled: true
    emailReceivers: [
      {
        name: 'Operations Team'
        emailAddress: 'ops@korenet.cloud'
        useCommonAlertSchema: true
      }
      {
        name: 'Compliance Team'
        emailAddress: 'compliance@korenet.cloud'
        useCommonAlertSchema: true
      }
    ]
    webhookReceivers: [
      {
        name: 'Teams Webhook'
        serviceUri: 'https://outlook.office.com/webhook/PLACEHOLDER'
        useCommonAlertSchema: true
      }
    ]
  }
}

// Metric Alerts
resource highErrorRateAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'jpm-totality-high-error-rate'
  location: 'global'
  tags: tags
  properties: {
    description: 'Alert when error rate exceeds 5%'
    severity: 1
    enabled: true
    scopes: [
      appInsights.id
    ]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'HighErrorRate'
          metricName: 'requests/failed'
          operator: 'GreaterThan'
          threshold: 5
          timeAggregation: 'Average'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
    actions: [
      {
        actionGroupId: actionGroup.id
      }
    ]
  }
}

resource highLatencyAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'jpm-totality-high-latency'
  location: 'global'
  tags: tags
  properties: {
    description: 'Alert when latency exceeds 1 second'
    severity: 2
    enabled: true
    scopes: [
      appInsights.id
    ]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'HighLatency'
          metricName: 'requests/duration'
          operator: 'GreaterThan'
          threshold: 1000
          timeAggregation: 'Average'
          criterionType: 'StaticThresholdCriterion'
        }
      ]
    }
    actions: [
      {
        actionGroupId: actionGroup.id
      }
    ]
  }
}

// Outputs
output logAnalyticsWorkspaceId string = logAnalytics.id
output appInsightsInstrumentationKey string = appInsights.properties.InstrumentationKey
output appInsightsConnectionString string = appInsights.properties.ConnectionString
output redisHostName string = redis.properties.hostName
output redisSslPort int = redis.properties.sslPort
output serviceBusEndpoint string = serviceBus.properties.serviceBusEndpoint
output storageAccountName string = storageAccount.name
output managedIdentityClientId string = jpmTotalityIdentity.properties.clientId
output managedIdentityPrincipalId string = jpmTotalityIdentity.properties.principalId
