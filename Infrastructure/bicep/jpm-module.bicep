// JPM Module Azure Infrastructure
// Version: 7.7.7
// Production-grade Bicep template for JPMorgan Chase Bank integration module

@description('The location for all resources')
param location string = resourceGroup().location

@description('Environment name (dev, staging, prod)')
@allowed(['dev', 'staging', 'prod'])
param environment string = 'prod'

@description('KoreNet version')
param version string = '7.7.7'

@description('Azure Container Registry name')
param acrName string = 'korenetsacr'

@description('AKS cluster name')
param aksClusterName string = 'akstor-net'

@description('Key Vault name for secrets')
param keyVaultName string = 'koreconfigsa'

@description('Key Vault name for certificates')
param certKeyVaultName string = 'korenet-kv'

@description('Resource group for AKS cluster')
param aksResourceGroup string = 'korenetprod'

@description('Log Analytics workspace ID')
param logAnalyticsWorkspaceId string = ''

@description('Enable Application Insights')
param enableAppInsights bool = true

@description('Tags for all resources')
param tags object = {
  Environment: environment
  Application: 'KoreNet-JPM'
  Version: version
  ManagedBy: 'Bicep'
  Owner: 'Kore Collective Pty Ltd'
  Registration: '2020/118214/07'
}

// Variables
var jpmModuleName = 'jpm-module'
var appInsightsName = 'ai-${jpmModuleName}-${environment}'
var storageAccountName = 'st${replace(jpmModuleName, '-', '')}${environment}'

// Reference existing Key Vault for secrets
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// Reference existing Key Vault for certificates
resource certKeyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: certKeyVaultName
}

// Reference existing ACR
resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

// Application Insights for monitoring
resource appInsights 'Microsoft.Insights/components@2020-02-02' = if (enableAppInsights) {
  name: appInsightsName
  location: location
  kind: 'web'
  tags: tags
  properties: {
    Application_Type: 'web'
    WorkspaceResourceId: logAnalyticsWorkspaceId != '' ? logAnalyticsWorkspaceId : null
    IngestionMode: logAnalyticsWorkspaceId != '' ? 'LogAnalytics' : 'ApplicationInsights'
    publicNetworkAccessForIngestion: 'Enabled'
    publicNetworkAccessForQuery: 'Enabled'
  }
}

// Storage Account for JPM module data
resource storageAccount 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: storageAccountName
  location: location
  tags: tags
  sku: {
    name: 'Standard_LRS'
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

// Blob container for JPM documents
resource blobContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccount.name}/default/jpm-documents'
  properties: {
    publicAccess: 'None'
  }
}

// Blob container for JPM reports
resource reportsContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccount.name}/default/jpm-reports'
  properties: {
    publicAccess: 'None'
  }
}

// Blob container for sandbox data
resource sandboxContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccount.name}/default/jpm-sandbox'
  properties: {
    publicAccess: 'None'
  }
}

// Service Bus namespace for JPM events
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: 'sb-${jpmModuleName}-${environment}'
  location: location
  tags: tags
  sku: {
    name: 'Standard'
    tier: 'Standard'
  }
  properties: {
    minimumTlsVersion: '1.2'
    publicNetworkAccess: 'Enabled'
  }
}

// Service Bus queue for payment events
resource paymentEventsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBusNamespace
  name: 'jpm-payment-events'
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

// Service Bus queue for callback events
resource callbackEventsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBusNamespace
  name: 'jpm-callback-events'
  properties: {
    maxDeliveryCount: 5
    defaultMessageTimeToLive: 'P7D'
    lockDuration: 'PT2M'
    enablePartitioning: false
  }
}

// Service Bus topic for sandbox events
resource sandboxEventsTopic 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  parent: serviceBusNamespace
  name: 'jpm-sandbox-events'
  properties: {
    maxSizeInMegabytes: 1024
    defaultMessageTimeToLive: 'P1D'
    enablePartitioning: false
  }
}

// Event Grid topic for JPM notifications
resource eventGridTopic 'Microsoft.EventGrid/topics@2023-12-15-preview' = {
  name: 'egt-${jpmModuleName}-${environment}'
  location: location
  tags: tags
  properties: {
    inputSchema: 'EventGridSchema'
    publicNetworkAccess: 'Enabled'
  }
}

// Add JPM secrets to Key Vault
resource jpmAccountNumberSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'JPM-ACCOUNT-NUMBER'
  properties: {
    value: '' // Value to be set manually or via CI/CD
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

resource jpmRoutingNumberSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'JPM-ROUTING-NUMBER'
  properties: {
    value: '021000021' // JPM default routing number
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

resource jpmSwiftCodeSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'JPM-SWIFT-CODE'
  properties: {
    value: 'CHASUS33'
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

resource jpmAccountNameSecret 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'JPM-ACCOUNT-NAME'
  properties: {
    value: 'Kore Collective Pty Ltd'
    contentType: 'text/plain'
    attributes: {
      enabled: true
    }
  }
}

// Managed Identity for JPM module
resource jpmManagedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-${jpmModuleName}-${environment}'
  location: location
  tags: tags
}

// Role assignment for Key Vault access
resource keyVaultSecretsUserRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(keyVault.id, jpmManagedIdentity.id, 'Key Vault Secrets User')
  scope: keyVault
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4633458b-17de-408a-b874-0445c86b69e6')
    principalId: jpmManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Role assignment for Storage access
resource storageBlobDataContributorRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(storageAccount.id, jpmManagedIdentity.id, 'Storage Blob Data Contributor')
  scope: storageAccount
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', 'ba92f5b4-2d11-453d-a403-e96b0029c9fe')
    principalId: jpmManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Role assignment for Service Bus access
resource serviceBusDataOwnerRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespace.id, jpmManagedIdentity.id, 'Azure Service Bus Data Owner')
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '090c5cfd-751d-490a-894a-3ce6f1109419')
    principalId: jpmManagedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

// Outputs
output appInsightsInstrumentationKey string = enableAppInsights ? appInsights.properties.InstrumentationKey : ''
output appInsightsConnectionString string = enableAppInsights ? appInsights.properties.ConnectionString : ''
output storageAccountName string = storageAccount.name
output storageAccountId string = storageAccount.id
output serviceBusNamespaceName string = serviceBusNamespace.name
output serviceBusNamespaceId string = serviceBusNamespace.id
output eventGridTopicEndpoint string = eventGridTopic.properties.endpoint
output managedIdentityClientId string = jpmManagedIdentity.properties.clientId
output managedIdentityPrincipalId string = jpmManagedIdentity.properties.principalId
