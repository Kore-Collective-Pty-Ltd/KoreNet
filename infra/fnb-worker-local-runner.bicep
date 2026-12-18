targetScope = 'resourceGroup'

@description('Dedicated runner identity; never reuse the shared executor identity.')
@allowed(['uami-fnb-worker-local-runner'])
param identityName string = 'uami-fnb-worker-local-runner'

@description('Region of the banks-local runner identity.')
@allowed(['southafricanorth'])
param location string = 'southafricanorth'

@description('Measured banks-cluster OIDC issuer; a cluster replacement requires review.')
@allowed(['https://southafricanorth.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/530cd96b-899e-41f6-901b-3a15f50356d9/'])
param oidcIssuer string = 'https://southafricanorth.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/530cd96b-899e-41f6-901b-3a15f50356d9/'

@description('Existing audit namespace in the deployment resource group korenetprod.')
@allowed(['korenet-servicebus-premium'])
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Only this audit topic receives a send grant.')
@allowed(['korenet-infrastructure-errors'])
param auditTopicName string = 'korenet-infrastructure-errors'

@description('Existing approval nonce storage account, never recreated here.')
@allowed(['koreconfigsa'])
param storageAccountName string = 'koreconfigsa'

@description('Existing nonce table; permission permits read/add but not update/delete.')
@allowed(['RunbookApprovalNonces'])
param nonceTableName string = 'RunbookApprovalNonces'

@description('Existing RBAC-enabled receipt vault; no secret-read grant is created.')
@allowed(['koreconfigsa'])
param vaultName string = 'koreconfigsa'

@description('Existing acceptance-receipt key, not the operator approval signing key.')
@allowed(['runbook-approval-receipt-signing'])
param receiptKeyName string = 'runbook-approval-receipt-signing'

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' = {
  name: identityName
  location: location
}

resource federation 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2024-11-30' = {
  parent: identity
  name: 'banks-fnb-worker-local-runner'
  properties: {
    issuer: oidcIssuer
    subject: 'system:serviceaccount:korenet:fnb-worker-local-runner'
    audiences: ['api://AzureADTokenExchange']
  }
}

resource auditNamespace 'Microsoft.ServiceBus/namespaces@2026-01-01' existing = {
  name: serviceBusNamespaceName
}
resource auditTopic 'Microsoft.ServiceBus/namespaces/topics@2026-01-01' existing = {
  parent: auditNamespace
  name: auditTopicName
}
resource storage 'Microsoft.Storage/storageAccounts@2026-06-01' existing = {
  name: storageAccountName
}
resource tableService 'Microsoft.Storage/storageAccounts/tableServices@2026-06-01' existing = {
  parent: storage
  name: 'default'
}
resource nonceTable 'Microsoft.Storage/storageAccounts/tableServices/tables@2026-06-01' existing = {
  parent: tableService
  name: nonceTableName
}
resource vault 'Microsoft.KeyVault/vaults@2026-05-15' existing = {
  name: vaultName
}
resource receiptKey 'Microsoft.KeyVault/vaults/keys@2026-05-15' existing = {
  parent: vault
  name: receiptKeyName
}

resource nonceRole 'Microsoft.Authorization/roleDefinitions@2022-04-01' = {
  name: guid(resourceGroup().id, identityName, 'nonce-read-add')
  properties: {
    roleName: '${identityName}-nonce-read-add'
    description: 'Read approval provenance and atomically add a consumed nonce; no overwrite or delete.'
    type: 'CustomRole'
    assignableScopes: [resourceGroup().id]
    permissions: [{
      actions: []
      notActions: []
      dataActions: [
        'Microsoft.Storage/storageAccounts/tableServices/tables/entities/read'
        'Microsoft.Storage/storageAccounts/tableServices/tables/entities/add/action'
      ]
      notDataActions: []
    }]
  }
}

resource receiptRole 'Microsoft.Authorization/roleDefinitions@2022-04-01' = {
  name: guid(resourceGroup().id, identityName, 'receipt-sign')
  properties: {
    roleName: '${identityName}-receipt-sign'
    description: 'Read receipt public-key metadata and sign acceptance receipts; no secret access or key mutation.'
    type: 'CustomRole'
    assignableScopes: [resourceGroup().id]
    permissions: [{
      actions: []
      notActions: []
      dataActions: [
        'Microsoft.KeyVault/vaults/keys/read'
        'Microsoft.KeyVault/vaults/keys/sign/action'
      ]
      notDataActions: []
    }]
  }
}

var senderRoleId = subscriptionResourceId('Microsoft.Authorization/roleDefinitions', '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39')

resource auditSender 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(auditTopic.id, identity.id, senderRoleId)
  scope: auditTopic
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: senderRoleId
  }
}
resource nonceWriter 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(nonceTable.id, identity.id, nonceRole.id)
  scope: nonceTable
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: nonceRole.id
  }
}
resource receiptSigner 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(receiptKey.id, identity.id, receiptRole.id)
  scope: receiptKey
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: receiptRole.id
  }
}

output clientId string = identity.properties.clientId
output principalId string = identity.properties.principalId
output identityResourceId string = identity.id
output federationSubject string = federation.properties.subject
