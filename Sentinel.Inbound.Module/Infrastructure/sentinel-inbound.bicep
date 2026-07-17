@description('Location for all resources')
param location string = 'southafricanorth'

@description('Environment name')
param environment string = 'production'

@description('Service Bus namespace name')
param serviceBusNamespace string = 'korenet'

@description('Key Vault name')
param keyVaultName string = 'koreconfigsa'

@description('Storage account name')
param storageAccountName string = 'korenetsastorage'

@description('Application Insights name')
param appInsightsName string = 'korenetai'

@description('SQL Server name')
param sqlServerName string = 'koresql0001'

@description('SQL Database name')
param sqlDatabaseName string = 'sentinel_inbound'

@description('Logic App name')
param logicAppName string = 'sentinel-inbound-detector'

@description('AKS cluster name')
param aksClusterName string = 'akskoreneet'

@description('Container Registry name')
param containerRegistryName string = 'korenetsacr'

@description('Worker image tag')
param workerImageTag string = '7.7.7'

var serviceBusResourceId = resourceId('Microsoft.ServiceBus/namespaces', serviceBusNamespace)
var keyVaultResourceId = resourceId('Microsoft.KeyVault/vaults', keyVaultName)
var storageResourceId = resourceId('Microsoft.Storage/storageAccounts', storageAccountName)
var appInsightsResourceId = resourceId('Microsoft.Insights/components', appInsightsName)

resource serviceBusTopicBankSignals 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  name: '${serviceBusNamespace}/bank.signals'
  properties: {
    maxSizeInMegabytes: 5120
    defaultMessageTimeToLive: 'P14D'
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enableBatchedOperations: true
    enablePartitioning: false
    requiresDuplicateDetection: true
  }
}

resource serviceBusTopicTxnTrace 'Microsoft.ServiceBus/namespaces/topics@2022-10-01-preview' = {
  name: '${serviceBusNamespace}/korenet.txn.trace'
  properties: {
    maxSizeInMegabytes: 5120
    defaultMessageTimeToLive: 'P14D'
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    enableBatchedOperations: true
    enablePartitioning: false
    requiresDuplicateDetection: true
  }
}

resource subscriptionSentinelLogicApp 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  name: '${serviceBusNamespace}/bank.signals/sentinel.logicapp'
  properties: {
    lockDuration: 'PT5M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
  dependsOn: [
    serviceBusTopicBankSignals
  ]
}

resource subscriptionSentinelWorker 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  name: '${serviceBusNamespace}/bank.signals/sentinel.worker'
  properties: {
    lockDuration: 'PT5M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
  dependsOn: [
    serviceBusTopicBankSignals
  ]
}

resource subscriptionTxnTraceSentinel 'Microsoft.ServiceBus/namespaces/topics/subscriptions@2022-10-01-preview' = {
  name: '${serviceBusNamespace}/korenet.txn.trace/sentinel.worker'
  properties: {
    lockDuration: 'PT5M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
  }
  dependsOn: [
    serviceBusTopicTxnTrace
  ]
}

resource queueSentinelIncidents 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  name: '${serviceBusNamespace}/sentinel.incidents'
  properties: {
    maxSizeInMegabytes: 5120
    lockDuration: 'PT5M'
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    deadLetteringOnMessageExpiration: true
    enableBatchedOperations: true
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
  }
}

resource storageContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccountName}/default/sentinel-submissions'
  properties: {
    publicAccess: 'None'
  }
}

resource storageContainerEvidence 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccountName}/default/sentinel-evidence'
  properties: {
    publicAccess: 'None'
  }
}

resource storageContainerBriefings 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${storageAccountName}/default/sentinel-briefings'
  properties: {
    publicAccess: 'None'
  }
}

resource keyVaultSecretRoutingFnbName 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Routing-FNB-Name'
  properties: {
    value: 'Muzi Mavaso'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRoutingFnbEmail 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Routing-FNB-Email'
  properties: {
    value: 'muzi.mavaso@fnb.co.za'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRoutingAbsaName 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Routing-ABSA-Name'
  properties: {
    value: 'Nick Swindler'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRoutingAbsaEmail 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Routing-ABSA-Email'
  properties: {
    value: 'nick.swindler@absa.co.za'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretDefaultOpsEmail 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Routing-DefaultOps-Email'
  properties: {
    value: 'ops@korenet.cloud'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretDefaultComplianceEmail 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Routing-DefaultCompliance-Email'
  properties: {
    value: 'compliance@korenet.cloud'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRegulatorFnbName 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Regulator-FNB-Name'
  properties: {
    value: 'South African Reserve Bank – Prudential Authority'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRegulatorFnbFrameworks 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Regulator-FNB-Frameworks'
  properties: {
    value: 'National Payment System Act; SARB Directives; PA Standards'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRegulatorAbsaName 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Regulator-ABSA-Name'
  properties: {
    value: 'South African Reserve Bank – Prudential Authority'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretRegulatorAbsaFrameworks 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-Regulator-ABSA-Frameworks'
  properties: {
    value: 'National Payment System Act; SARB Directives; PA Standards'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretAutoSubmitEnabled 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-AutoSubmit-Enabled'
  properties: {
    value: 'false'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretAutoSubmitMode 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-AutoSubmit-Mode'
  properties: {
    value: 'PREPARE_ONLY'
    contentType: 'text/plain'
  }
}

resource keyVaultSecretAutoSubmitRequireHumanAck 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  name: '${keyVaultName}/Sentinel-AutoSubmit-RequireHumanAck'
  properties: {
    value: 'true'
    contentType: 'text/plain'
  }
}

resource logicAppServicePlan 'Microsoft.Web/serverfarms@2023-01-01' = {
  name: '${logicAppName}-plan'
  location: location
  sku: {
    name: 'WS1'
    tier: 'WorkflowStandard'
  }
  kind: 'elastic'
  properties: {
    maximumElasticWorkerCount: 20
    elasticScaleEnabled: true
  }
}

resource logicApp 'Microsoft.Web/sites@2023-01-01' = {
  name: logicAppName
  location: location
  kind: 'functionapp,workflowapp'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: logicAppServicePlan.id
    httpsOnly: true
    siteConfig: {
      netFrameworkVersion: 'v6.0'
      appSettings: [
        {
          name: 'FUNCTIONS_EXTENSION_VERSION'
          value: '~4'
        }
        {
          name: 'FUNCTIONS_WORKER_RUNTIME'
          value: 'dotnet'
        }
        {
          name: 'AzureWebJobsStorage'
          value: 'DefaultEndpointsProtocol=https;AccountName=${storageAccountName};EndpointSuffix=core.windows.net'
        }
        {
          name: 'WEBSITE_CONTENTAZUREFILECONNECTIONSTRING'
          value: 'DefaultEndpointsProtocol=https;AccountName=${storageAccountName};EndpointSuffix=core.windows.net'
        }
        {
          name: 'WEBSITE_CONTENTSHARE'
          value: logicAppName
        }
        {
          name: 'APPLICATIONINSIGHTS_CONNECTION_STRING'
          value: reference(appInsightsResourceId, '2020-02-02').ConnectionString
        }
        {
          name: 'ServiceBus__ConnectionString'
          value: '@Microsoft.KeyVault(SecretUri=https://${keyVaultName}.vault.azure.net/secrets/ServiceBus-ConnectionString/)'
        }
        {
          name: 'KoreNetApi__BaseUrl'
          value: 'https://api.korenet.cloud'
        }
        {
          name: 'KeyVault__Name'
          value: keyVaultName
        }
      ]
    }
  }
}

resource logicAppKeyVaultAccess 'Microsoft.KeyVault/vaults/accessPolicies@2023-07-01' = {
  name: '${keyVaultName}/add'
  properties: {
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: logicApp.identity.principalId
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

output serviceBusTopicBankSignalsId string = serviceBusTopicBankSignals.id
output serviceBusTopicTxnTraceId string = serviceBusTopicTxnTrace.id
output queueSentinelIncidentsId string = queueSentinelIncidents.id
output logicAppId string = logicApp.id
output logicAppPrincipalId string = logicApp.identity.principalId
output storageContainerSubmissionsId string = storageContainer.id
output storageContainerEvidenceId string = storageContainerEvidence.id
output storageContainerBriefingsId string = storageContainerBriefings.id
