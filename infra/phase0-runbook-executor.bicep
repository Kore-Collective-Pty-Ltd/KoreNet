targetScope = 'resourceGroup'

@description('Name of the existing Azure Storage account used for the approval nonce table.')
param storageAccountName string

@description('Name of the approval nonce table. Table names must be alphanumeric.')
@minLength(3)
@maxLength(63)
param nonceTableName string = 'RunbookApprovalNonces'

@description('Object ID of the Workload Identity principal used by mcp-runbook-executor.')
param executorPrincipalId string

@description('Name of the existing RBAC-enabled Key Vault used by the runbook executor.')
param keyVaultName string

@description('Name of the dedicated approval acceptance receipt signing key.')
param receiptSigningKeyName string = 'runbook-approval-receipt-signing'

var storageTableDataContributorRoleId = '0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3'
var keyVaultCryptoUserRoleId = '12338af0-0e69-4776-bea7-57ae8d297424'

resource storageAccount 'Microsoft.Storage/storageAccounts@2023-05-01' existing = {
  name: storageAccountName
}

resource tableService 'Microsoft.Storage/storageAccounts/tableServices@2023-05-01' existing = {
  name: 'default'
  parent: storageAccount
}

resource approvalNonceTable 'Microsoft.Storage/storageAccounts/tableServices/tables@2023-05-01' = {
  name: nonceTableName
  parent: tableService
  properties: {}
}

resource approvalNonceWriter 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(approvalNonceTable.id, executorPrincipalId, storageTableDataContributorRoleId)
  scope: approvalNonceTable
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', storageTableDataContributorRoleId)
    principalId: executorPrincipalId
    principalType: 'ServicePrincipal'
    description: 'Runbook executor atomic approval nonce claims on the dedicated table only.'
  }
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

resource receiptSigningKey 'Microsoft.KeyVault/vaults/keys@2023-07-01' = {
  name: receiptSigningKeyName
  parent: keyVault
  properties: {
    kty: 'RSA'
    keySize: 3072
    keyOps: [
      'sign'
      'verify'
    ]
    attributes: {
      enabled: true
      exportable: false
    }
  }
}

resource receiptSigningKeyUser 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(receiptSigningKey.id, executorPrincipalId, keyVaultCryptoUserRoleId)
  scope: receiptSigningKey
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', keyVaultCryptoUserRoleId)
    principalId: executorPrincipalId
    principalType: 'ServicePrincipal'
    description: 'Runbook executor signs approval acceptance receipts with the dedicated non-exportable key.'
  }
}

@description('Resource ID of the durable approval nonce table.')
output approvalNonceTableId string = approvalNonceTable.id

@description('Versioned Key Vault key URL for KORENET_APPROVAL_RECEIPT_KEY_ID.')
output receiptSigningKeyId string = receiptSigningKey.properties.keyUriWithVersion
