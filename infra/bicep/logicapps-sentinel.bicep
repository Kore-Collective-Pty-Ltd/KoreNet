@description('Logic App Standard plan name')
param planName string

@description('Logic App Standard storage account name (must be globally unique)')
param storageAccountName string

@description('Azure region for all resources')
param location string = resourceGroup().location

@description('EventHub namespace name (for trigger connections)')
param eventHubNamespaceName string

@description('Service Bus namespace name (for alerting)')
param serviceBusNamespaceName string

@description('Key Vault name (for token rotation secrets)')
param keyVaultName string

@description('Tags to apply to all resources')
param tags object = {}

// ─── Storage Account for Logic App Standard ───────────────────────────────────
resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' = {
  name: storageAccountName
  location: location
  tags: tags
  sku: { name: 'Standard_LRS' }
  kind: 'StorageV2'
  properties: {
    minimumTlsVersion: 'TLS1_2'
    allowBlobPublicAccess: false
    supportsHttpsTrafficOnly: true
  }
}

// ─── App Service Plan (Workflow Standard) ─────────────────────────────────────
resource plan 'Microsoft.Web/serverfarms@2023-12-01' = {
  name: planName
  location: location
  tags: tags
  sku: {
    name: 'WS1'
    tier: 'WorkflowStandard'
  }
  properties: {
    reserved: false
  }
}

// ─── Logic App Standard Site ──────────────────────────────────────────────────
resource logicApp 'Microsoft.Web/sites@2023-12-01' = {
  name: '${planName}-la'
  location: location
  tags: tags
  kind: 'workflowapp,functionapp'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    serverFarmId: plan.id
    siteConfig: {
      appSettings: [
        { name: 'FUNCTIONS_EXTENSION_VERSION', value: '~4' }
        { name: 'FUNCTIONS_WORKER_RUNTIME', value: 'node' }
        { name: 'WEBSITE_NODE_DEFAULT_VERSION', value: '~18' }
        { name: 'AzureWebJobsStorage', value: 'DefaultEndpointsProtocol=https;AccountName=${storageAccount.name};AccountKey=@Microsoft.KeyVault(VaultName=${keyVaultName};SecretName=la-storage-key);EndpointSuffix=core.windows.net' }
        { name: 'EVENTHUB_NAMESPACE', value: eventHubNamespaceName }
        { name: 'SERVICEBUS_NAMESPACE', value: serviceBusNamespaceName }
      ]
      minTlsVersion: '1.2'
    }
    httpsOnly: true
  }
}

// ─── Workflow Definitions (reference JSON files deployed separately) ──────────
// Workflows are deployed as part of the Logic App Standard file system via azd/GH Actions.
// See infra/logicapps/*.json for workflow definitions.

// ─── RBAC: EventHub Data Receiver (for triggers) ──────────────────────────────
var ehDataReceiverRoleId = 'a638d3c8-aa0a-4741-af5c-f96a6d4e1f48'

resource ehNamespaceRef 'Microsoft.EventHub/namespaces@2024-01-01' existing = {
  name: eventHubNamespaceName
}

resource ehReceiverRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: ehNamespaceRef
  name: guid(logicApp.id, ehNamespaceRef.id, ehDataReceiverRoleId)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', ehDataReceiverRoleId)
    principalId: logicApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// ─── RBAC: Service Bus Data Sender (for alerting) ─────────────────────────────
var sbDataSenderRoleId: string = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'

resource sbNamespaceRef 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

resource sbSenderRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: sbNamespaceRef
  name: guid(logicApp.id, sbNamespaceRef.id, sbDataSenderRoleId)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', sbDataSenderRoleId)
    principalId: logicApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// ─── RBAC: Key Vault Secrets User ─────────────────────────────────────────────
var kvSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource kvRef 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource kvSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: kvRef
  name: guid(logicApp.id, kvRef.id, kvSecretsUserRoleId)
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId: logicApp.identity.principalId
    principalType: 'ServicePrincipal'
  }
}

// ─── Outputs ──────────────────────────────────────────────────────────────────
@description('Logic App Standard principal ID (for additional RBAC assignments)')
output logicAppPrincipalId string = logicApp.identity.principalId

@description('Logic App Standard resource ID')
output logicAppId string = logicApp.id

@description('Logic App Standard default hostname')
output logicAppHostname string = logicApp.properties.defaultHostName
