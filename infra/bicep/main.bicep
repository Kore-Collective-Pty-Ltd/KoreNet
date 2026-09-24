targetScope = 'resourceGroup'

@description('Environment name (dev/staging/prod)')
param environmentName string = 'dev'

@description('Azure region')
param location string = resourceGroup().location

@description('Service Bus SKU')
@allowed(['Standard', 'Premium'])
param serviceBusSku string = 'Standard'

// ---- Service Bus ----
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: 'korenet-sb-${environmentName}'
  location: location
  sku: {
    name: serviceBusSku
    tier: serviceBusSku
  }
  properties: {}
}

var topics = [
  'korenet-payment-errors'
  'korenet-settlement-errors'
  'korenet-compliance-errors'
  'korenet-infrastructure-errors'
  'korenet-vault-errors'
]

resource sbTopics 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = [for t in topics: {
  name: t
  parent: serviceBusNamespace
  properties: {
    defaultMessageTimeToLive: 'P14D'
    maxSizeInMegabytes: 1024
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enableBatchedOperations: true
    enablePartitioning: serviceBusSku == 'Premium' ? false : true
  }
}]

// ---- Application Insights ----
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: 'korenet-log-${environmentName}'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'korenet-ai-${environmentName}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalytics.id
  }
}

// ---- Key Vault ----
resource keyVault 'Microsoft.KeyVault/vaults@2023-02-01' = {
  name: 'korenet-kv-${environmentName}'
  location: location
  properties: {
    sku: {
      family: 'A'
      name: 'standard'
    }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    softDeleteRetentionInDays: 7
    enabledForDeployment: false
  }
}

// ---- Redis Cache ----
resource redis 'Microsoft.Cache/redis@2023-08-01' = {
  name: 'korenet-redis-${environmentName}'
  location: location
  properties: {
    sku: {
      name: 'Basic'
      family: 'C'
      capacity: 0
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.2'
  }
}

// ---- Managed Identity for services ----
resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'korenet-id-${environmentName}'
  location: location
}

// Grant the managed identity Service Bus Data Sender + Data Receiver
resource sbSenderRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespace.id, managedIdentity.id, 'sender')
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39') // Service Bus Data Sender
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource sbReceiverRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespace.id, managedIdentity.id, 'receiver')
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0') // Service Bus Data Receiver
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// ---- Outputs ----
output serviceBusNamespace string = serviceBusNamespace.name
output appInsightsConnectionString string = appInsights.properties.ConnectionString
output keyVaultUri string = keyVault.properties.vaultUri
output redisHostName string = redis.properties.hostName
output managedIdentityClientId string = managedIdentity.properties.clientId
