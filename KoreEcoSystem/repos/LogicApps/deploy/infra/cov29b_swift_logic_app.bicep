// KoreNet COV-29B alternate SWIFT rail — Azure Logic App (Consumption).
//
// This Logic App receives a LICK-signed MT202 COV or pacs.009 COV envelope
// from the InvestecCov29BOrchestrator (korenet_infrastructure/sovereign/
// investec_cov_29b_orchestrator.py running with KORENET_COV29B_RAIL=LOGIC_APP),
// verifies the HMAC-SHA256 LICK signature against koreconfigsa/KORE-LICK-HMAC-KEY,
// drops the FIN/MX body into the Standard Bank SAA SFTP inbound folder,
// publishes an audit event to the korenet-cov29b-audit Service Bus queue,
// and returns a bank reference back to KoreNet.
//
// The workflow definition itself lives in cov29b_swift_workflow.json next
// to this file; it is loaded at deploy time so the definition can be
// version-controlled as JSON rather than inlined into Bicep.

targetScope = 'resourceGroup'

@description('Name of the Logic App')
param logicAppName string = 'korenet-cov29b-swift'

@description('Location for all resources')
param location string = resourceGroup().location

@description('Key Vault name hosting KORE-LICK-HMAC-KEY and SAA-SFTP-CREDENTIAL')
param keyVaultName string = 'koreconfigsa'

@description('Key Vault secret name for the LICK HMAC signing key')
param lickHmacSecretName string = 'KORE-LICK-HMAC-KEY'

@description('Service Bus namespace for audit events')
param serviceBusNamespace string = 'korenet-servicebus'

@description('Service Bus queue that receives COV-29B audit events')
param serviceBusQueueName string = 'korenet-cov29b-audit'

@description('SAA SFTP host for the inbound cover-leg drop')
param saaSftpHost string = 'saa-sftp.standardbank.co.za'

@description('SAA SFTP directory for the inbound cover-leg drop')
param saaSftpDirectory string = '/inbound/cov29b'

@description('Key Vault secret name for the SAA SFTP credential (JSON { user, password | privateKey })')
param saaSftpCredentialSecretName string = 'SAA-SFTP-CREDENTIAL'

@description('Tags applied to all resources')
param tags object = {
  app: 'korenet-cov29b-swift'
  rail: 'LOGIC_APP'
  downstream: 'SWIFT_ALLIANCE_ACCESS'
  owner: 'bryan@korenet.cloud'
}

// User-assigned managed identity used by the Logic App for Key Vault + Service Bus access.
resource managedIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: '${logicAppName}-identity'
  location: location
  tags: tags
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource serviceBus 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespace
}

resource auditQueue 'Microsoft.ServiceBus/namespaces/queues@2022-10-01-preview' = {
  parent: serviceBus
  name: serviceBusQueueName
  properties: {
    maxDeliveryCount: 10
    defaultMessageTimeToLive: 'P14D'
    lockDuration: 'PT5M'
    enablePartitioning: false
    enableBatchedOperations: true
    deadLetteringOnMessageExpiration: true
  }
}

// Grant the managed identity read access to the LICK HMAC secret in koreconfigsa.
resource keyVaultSecretsUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: keyVault
  name: guid(keyVault.id, managedIdentity.id, 'Key Vault Secrets User')
  properties: {
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    // Key Vault Secrets User built-in role.
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      '4633458b-17de-408a-b874-0445c86b69e6'
    )
  }
}

// Grant the managed identity send access to the COV-29B audit queue.
resource serviceBusDataSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: auditQueue
  name: guid(auditQueue.id, managedIdentity.id, 'Azure Service Bus Data Sender')
  properties: {
    principalId: managedIdentity.properties.principalId
    principalType: 'ServicePrincipal'
    // Azure Service Bus Data Sender built-in role.
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
    )
  }
}

resource workflow 'Microsoft.Logic/workflows@2019-05-01' = {
  name: logicAppName
  location: location
  tags: tags
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: {
      '${managedIdentity.id}': {}
    }
  }
  properties: {
    state: 'Enabled'
    parameters: {
      keyVaultName: { value: keyVaultName }
      lickHmacSecretName: { value: lickHmacSecretName }
      saaSftpHost: { value: saaSftpHost }
      saaSftpDirectory: { value: saaSftpDirectory }
      saaSftpCredentialSecretName: { value: saaSftpCredentialSecretName }
    }
    definition: json(loadTextContent('cov29b_swift_workflow.json'))
  }
}

output logicAppResourceId string = workflow.id
output logicAppName string = workflow.name
output managedIdentityPrincipalId string = managedIdentity.properties.principalId
// The HTTP trigger callback URL must be fetched post-deploy via:
//   az rest --method post \
//     --uri "https://management.azure.com${workflow.id}/triggers/When_KoreNet_POSTs_a_cover_leg/listCallbackUrl?api-version=2019-05-01"
// and stored in Azure Key Vault under COV29B-LOGICAPP-URL for KoreNet.
