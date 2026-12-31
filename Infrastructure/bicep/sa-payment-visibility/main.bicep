@description('SA Payment Visibility Infrastructure - Azure Managed Services')
@description('Deploys PostgreSQL, Service Bus, Storage, Redis, and Key Vault for SA Payment Visibility Module')

targetScope = 'resourceGroup'

@description('Environment name')
@allowed(['dev', 'staging', 'production'])
param environment string = 'production'

@description('Location for all resources')
param location string = resourceGroup().location

@description('Base name for resources')
param baseName string = 'korenet-sa-vis'

@description('PostgreSQL administrator login')
@secure()
param sqlAdminLogin string

@description('PostgreSQL administrator password')
@secure()
param sqlAdminPassword string

@description('Tags for all resources')
param tags object = {
  environment: environment
  service: 'sa-payment-visibility'
  team: 'korenet-engineering'
  version: '7.7.7'
}

var uniqueSuffix = uniqueString(resourceGroup().id, baseName)
var pgServerName = '${baseName}-pg-${uniqueSuffix}'
var sbNamespaceName = '${baseName}-sb-${uniqueSuffix}'
var storageName = replace('${baseName}st${uniqueSuffix}', '-', '')
var redisName = '${baseName}-redis-${uniqueSuffix}'
@description('Name of existing KoreNet Key Vault (korenet-kv)')
param existingKeyVaultName string = 'korenet-kv'


// Azure SQL Server (KoreNetProd target family — Epic #7978)
resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: sqlServerName
  location: location
  tags: tags
  properties: {
    administratorLogin: sqlAdminLogin
    administratorLoginPassword: sqlAdminPassword
    minimalTlsVersion: '1.2'
    publicNetworkAccess: 'Disabled'
  }
}

resource sqlDatabase 'Microsoft.Sql/servers/databases@2023-08-01-preview' = {
  parent: sqlServer
  name: 'sa_payment_visibility'
  location: location
  sku: {
    name: environment == 'production' ? 'S2' : 'Basic'
  }
}

resource sqlFirewall 'Microsoft.Sql/servers/firewallRules@2023-08-01-preview' = {
  parent: sqlServer
  name: 'AllowAzureServices'
  properties: {
    startIpAddress: '0.0.0.0'
    endIpAddress: '0.0.0.0'
  }
}

// Azure Service Bus Namespace
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: sbNamespaceName
  location: location
  tags: tags
  sku: {
    name: environment == 'production' ? 'Premium' : 'Standard'
    tier: environment == 'production' ? 'Premium' : 'Standard'
    capacity: environment == 'production' ? 1 : 0
  }
  properties: {
    minimumTlsVersion: '1.2'
    zoneRedundant: environment == 'production'
  }
}

resource visibilityTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBusNamespace
  name: 'korenet.sa.payment.visibility'
  properties: {
    maxSizeInMegabytes: environment == 'production' ? 5120 : 1024
    defaultMessageTimeToLive: 'P14D'
    enablePartitioning: environment == 'production'
    enableBatchedOperations: true
  }
}

resource visibilitySubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: visibilityTopic
  name: 'sa-visibility-worker'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    deadLetteringOnFilterEvaluationExceptions: true
    enableBatchedOperations: true
  }
}

resource alertSubscription 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  parent: visibilityTopic
  name: 'sa-visibility-alerts'
  properties: {
    maxDeliveryCount: 5
    lockDuration: 'PT2M'
    defaultMessageTimeToLive: 'P7D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
}

resource alertSubscriptionRule 'Microsoft.ServiceBus/namespaces/topics/subscriptions/rules@2022-10-01-preview' = {
  parent: alertSubscription
  name: 'AlertsOnly'
  properties: {
    filterType: 'SqlFilter'
    sqlFilter: {
      sqlExpression: 'event_type = \'SA_PAYMENT_ALERT\''
    }
  }
}

// Azure Storage Account (Immutable Audit Logs)
resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageName
  location: location
  tags: tags
  kind: 'StorageV2'
  sku: {
    name: environment == 'production' ? 'Standard_GRS' : 'Standard_LRS'
  }
  properties: {
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    allowBlobPublicAccess: false
    encryption: {
      services: {
        blob: {
          enabled: true
          keyType: 'Account'
        }
      }
      keySource: 'Microsoft.Storage'
    }
  }
}

resource blobService 'Microsoft.Storage/storageAccounts/blobServices@2023-05-01' = {
  parent: storageAccount
  name: 'default'
  properties: {
    containerDeleteRetentionPolicy: {
      enabled: true
      days: 30
    }
    deleteRetentionPolicy: {
      enabled: true
      days: 30
    }
  }
}

resource auditContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-05-01' = {
  parent: blobService
  name: 'sa-payment-audit'
  properties: {
    publicAccess: 'None'
    metadata: {
      service: 'sa-payment-visibility'
      retention: '2555days'
    }
  }
}

resource immutabilityPolicy 'Microsoft.Storage/storageAccounts/blobServices/containers/immutabilityPolicies@2023-05-01' = {
  parent: auditContainer
  name: 'default'
  properties: {
    immutabilityPeriodSinceCreationInDays: environment == 'production' ? 2555 : 30
    allowProtectedAppendWrites: true
  }
}

// Azure Cache for Redis
resource redisCache 'Microsoft.Cache/redis@2023-08-01' = {
  name: redisName
  location: location
  tags: tags
  properties: {
    sku: {
      name: environment == 'production' ? 'Premium' : 'Basic'
      family: environment == 'production' ? 'P' : 'C'
      capacity: environment == 'production' ? 1 : 0
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.2'
    redisConfiguration: {
      'maxmemory-policy': 'allkeys-lru'
    }
  }
}

// Reference existing KoreNet Key Vault (korenet-kv / koreconfigsa)
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: existingKeyVaultName
}

// Store connection strings in Key Vault
resource pgConnectionStringSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'sa-visibility-pg-connection'
  properties: {
    value: 'Server=${sqlServer.properties.fullyQualifiedDomainName};Database=sa_payment_visibility;User ID=${sqlAdminLogin};Password=${sqlAdminPassword};Encrypt=True'
  }
}

resource sbConnectionStringSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'sa-visibility-sb-connection'
  properties: {
    value: listKeys(resourceId('Microsoft.ServiceBus/namespaces/authorizationRules', sbNamespaceName, 'RootManageSharedAccessKey'), '2022-10-01-preview').primaryConnectionString
  }
}

resource storageConnectionStringSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'sa-visibility-storage-connection'
  properties: {
    value: 'DefaultEndpointsProtocol=https;AccountName=${storageAccount.name};AccountKey=${storageAccount.listKeys().keys[0].value};EndpointSuffix=core.windows.net'
  }
}

resource redisConnectionStringSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'sa-visibility-redis-connection'
  properties: {
    value: '${redisCache.properties.hostName}:${redisCache.properties.sslPort},password=${redisCache.listKeys().primaryKey},ssl=true,abortConnect=false'
  }
}

// Outputs
output sqlServerFqdn string = sqlServer.properties.fullyQualifiedDomainName
output serviceBusNamespace string = serviceBusNamespace.name
output storageAccountName string = storageAccount.name
output redisCacheHostName string = redisCache.properties.hostName
output keyVaultName string = keyVault.name
output keyVaultUri string = keyVault.properties.vaultUri
