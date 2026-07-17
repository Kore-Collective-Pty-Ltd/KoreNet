targetScope = 'resourceGroup'

@description('Primary location for all resources')
param location string = 'southafricanorth'

@description('Environment name')
param environmentName string = 'production'

@description('Key Vault name')
param keyVaultName string = 'koreconfigsa'

@description('Service Bus namespace')
param serviceBusNamespace string = 'korenet'

@description('App Insights name')
param appInsightsName string = 'korenetai'

@description('Storage account name')
param storageAccountName string = 'korenetsastorage'

@description('ACR name')
param acrName string = 'korenetsaacr'

var managedIdentityName = 'id-korenet-ops-${environmentName}'
var appServicePlanName = 'asp-korenet-ops-${environmentName}'
var apiAppName = 'app-korenet-ops-api-${environmentName}'
var dashboardAppName = 'app-korenet-ops-dashboard-${environmentName}'

resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: managedIdentityName
  location: location
}

resource appServicePlan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: appServicePlanName
  location: location
  kind: 'linux'
  sku: {
    name: 'P1v3'
    tier: 'PremiumV3'
    capacity: 2
  }
  properties: {
    reserved: true
  }
}

resource apiApp 'Microsoft.Web/sites@2023-12-01' = {
  name: apiAppName
  location: location
  kind: 'app,linux,container'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'DOCKER|${acrName}.azurecr.io/korenet-ops-api:7.7.7'
      alwaysOn: true
      http20Enabled: true
      minTlsVersion: '1.2'
      appSettings: [
        {
          name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
          value: appInsights.properties.ConnectionString
        }
        {
          name: 'KoreOrchestrator__Enabled'
          value: 'true'
        }
        {
          name: 'KoreOrchestrator__RequireStepToken'
          value: 'true'
        }
        {
          name: 'KoreOrchestrator__TimeoutSeconds'
          value: '10'
        }
        {
          name: 'KoreOrchestrator__ApiBaseUrl'
          value: 'https://orchestrator.korenet.cloud'
        }
        {
          name: 'KoreOrchestrator__DegradedModeAllowedForMonitoring'
          value: 'true'
        }
        {
          name: 'Connectors__DefaultMode'
          value: 'DISABLED'
        }
        {
          name: 'ConnectorCertification__MinimumExecutionScore'
          value: '85'
        }
        {
          name: 'ConnectorTelemetryScore__RollingWindowMinutes'
          value: '240'
        }
        {
          name: 'ConnectorTelemetryScore__MinRollingSlaScoreToStayExecutionEnabled'
          value: '90'
        }
        {
          name: 'Azure__VaultUri'
          value: 'https://${keyVaultName}.vault.azure.net'
        }
      ]
    }
  }
}

resource dashboardApp 'Microsoft.Web/sites@2023-12-01' = {
  name: dashboardAppName
  location: location
  kind: 'app,linux,container'
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      linuxFxVersion: 'DOCKER|${acrName}.azurecr.io/korenet-ops-dashboard:7.7.7'
      alwaysOn: true
      http20Enabled: true
      minTlsVersion: '1.2'
    }
  }
}

resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' = {
  name: serviceBusNamespace
  location: location
  sku: {
    name: 'Standard'
    tier: 'Standard'
  }
}

resource instructionsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-instructions'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource uvReconciliationQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-uv-reconciliation'
  properties: {
    maxDeliveryCount: 10
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource escalationsQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: 'korenet-escalations'
  properties: {
    maxDeliveryCount: 5
    lockDuration: 'PT5M'
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enablePartitioning: false
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource existingKeyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource keyVaultAccessPolicy 'Microsoft.KeyVault/vaults/accessPolicies@2023-07-01' = {
  parent: existingKeyVault
  name: 'add'
  properties: {
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: managedIdentity.properties.principalId
        permissions: {
          secrets: [
            'get'
            'list'
          ]
        }
      }
    ]
  }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: appInsightsName
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    RetentionInDays: 90
  }
}

resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageAccountName
  location: location
  sku: {
    name: 'Standard_LRS'
  }
  kind: 'StorageV2'
  properties: {
    supportsHttpsTrafficOnly: true
    minimumTlsVersion: 'TLS1_2'
  }
}

resource serviceBusDataSenderRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, managedIdentity.id, '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39')
  scope: serviceBus
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39')
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

resource serviceBusDataReceiverRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBus.id, managedIdentity.id, '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0')
  scope: serviceBus
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0')
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
  }
}

output managedIdentityPrincipalId string = managedIdentity.properties.principalId
output managedIdentityClientId string = managedIdentity.properties.clientId
output apiAppUrl string = 'https://${apiApp.properties.defaultHostName}'
output dashboardAppUrl string = 'https://${dashboardApp.properties.defaultHostName}'
output serviceBusEndpoint string = serviceBus.properties.serviceBusEndpoint
output appInsightsConnectionString string = appInsights.properties.ConnectionString
