// KoreNet COV-29B alternate SWIFT rail — Azure Logic App (Consumption).
//
// This Logic App acts as a thin Azure-hosted wrapper around the
// `korenet_swiftnet_gateway` reference pattern
// (KoreEcoSystem/repos/LogicApps/reference/korenet_swiftnet_gateway/): it
// receives a LICK-signed MT202 COV or pacs.009 COV envelope from the
// InvestecCov29BOrchestrator (korenet_infrastructure/sovereign/
// investec_cov_29b_orchestrator.py running with KORENET_COV29B_RAIL=LOGIC_APP),
// verifies the HMAC-SHA256 LICK signature against koreconfigsa/KORE-LICK-HMAC-KEY,
// HMAC-SHA256 signs the FIN/MX body with the SwiftNet gateway secret, and
// delivers the cover leg over mTLS HTTPS to the KoreNet SwiftNet Gateway
// dServer endpoint (see deployment_topology.json in the reference bundle).
// Audit events are published to the korenet-cov29b-audit Service Bus queue
// and the dServer bank reference is returned to KoreNet.
//
// The workflow definition itself lives in cov29b_swift_workflow.json next
// to this file; it is loaded at deploy time so the definition can be
// version-controlled as JSON rather than inlined into Bicep.

targetScope = 'resourceGroup'

@description('Name of the Logic App')
param logicAppName string = 'korenet-cov29b-swift'

@description('Location for all resources')
param location string = resourceGroup().location

@description('Key Vault name hosting KORE-LICK-HMAC-KEY + SwiftNet gateway secrets')
param keyVaultName string = 'koreconfigsa'

@description('Key Vault secret name for the LICK HMAC signing key')
param lickHmacSecretName string = 'KORE-LICK-HMAC-KEY'

@description('Service Bus namespace for audit events')
param serviceBusNamespace string = 'korenet-servicebus-premium'

@description('Service Bus queue that receives COV-29B audit events')
param serviceBusQueueName string = 'korenet-cov29b-audit'

@description('KoreNet SwiftNet Gateway dServer base URL (mTLS HTTPS endpoint that accepts the pacs.009 COV / MT202 COV cover leg). Matches the dserver role in korenet_swiftnet_gateway/deployment_topology.json.')
param dServerBaseUrl string = 'https://dserver.korenet.internal/api/payments'

@description('Key Vault secret name for the SwiftNet gateway HMAC-SHA256 body-signing key')
param gatewayHmacSecretName string = 'KORENET-SWIFTNET-GATEWAY-HMAC-KEY'

@description('Key Vault secret name for the mTLS client certificate (base64-encoded PKCS#12)')
param dServerClientCertPfxSecretName string = 'KORENET-SWIFTNET-GATEWAY-CLIENT-PFX'

@description('Key Vault secret name for the mTLS client certificate password')
param dServerClientCertPasswordSecretName string = 'KORENET-SWIFTNET-GATEWAY-CLIENT-PFX-PASSWORD'

@description('HTTP request timeout (seconds) applied to the dServer mTLS POST')
param dServerRequestTimeoutSeconds int = 30

@description('Tags applied to all resources')
param tags object = {
  app: 'korenet-cov29b-swift'
  rail: 'LOGIC_APP'
  downstream: 'KORENET_SWIFTNET_GATEWAY_DSERVER'
  referenceBundle: 'korenet_swiftnet_gateway'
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

// Grant the managed identity read access to the LICK HMAC + SwiftNet gateway secrets
// in koreconfigsa (LICK HMAC key, gateway HMAC key, mTLS client PFX + password).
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
      gatewayHmacSecretName: { value: gatewayHmacSecretName }
      dServerBaseUrl: { value: dServerBaseUrl }
      dServerClientCertPfxSecretName: { value: dServerClientCertPfxSecretName }
      dServerClientCertPasswordSecretName: { value: dServerClientCertPasswordSecretName }
      dServerRequestTimeoutSeconds: { value: dServerRequestTimeoutSeconds }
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
