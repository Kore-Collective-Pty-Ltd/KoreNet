// =============================================================================
// Module: keyvault.bicep  (optional — only deployed if enableKeyVault = true)
// Provisions Key Vault with RBAC authorization + reader roles for MCP identities.
// =============================================================================

@description('Key Vault name.')
param keyVaultName string

@description('Azure region.')
param location string

@description('Resource tags.')
param tags object

@description('Object ID of uami-mcp-eventbus for Key Vault Reader role.')
param mcpEventbusObjectId string

@description('Object ID of uami-mcp-korenet for Key Vault Reader role.')
param mcpKorenetObjectId string

@description('Object ID of uami-mcp-graph for Key Vault Reader role.')
param mcpGraphObjectId string

// ---------------------------------------------------------------------------
// Key Vault
// ---------------------------------------------------------------------------

resource kv 'Microsoft.KeyVault/vaults@2023-02-01' = {
  name: keyVaultName
  location: location
  tags: tags
  properties: {
    sku: {
      family: 'A'
      name: 'standard'
    }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
    enabledForDeployment: false
    enabledForTemplateDeployment: false
    enabledForDiskEncryption: false
    publicNetworkAccess: 'Disabled'   // private endpoint required in prod
    networkAcls: {
      defaultAction: 'Deny'
      bypass: 'AzureServices'
      ipRules: []
      virtualNetworkRules: []
    }
  }
}

// ---------------------------------------------------------------------------
// RBAC: Key Vault Secrets User for each MCP managed identity
// Role ID: 4633458b-17de-408a-b874-0445c86b69e6
// ---------------------------------------------------------------------------

var kvSecretsUserRoleId = '4633458b-17de-408a-b874-0445c86b69e6'

resource kvRoleEventbus 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(kv.id, mcpEventbusObjectId, 'kv-secrets-user')
  scope: kv
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId: mcpEventbusObjectId
    principalType: 'ServicePrincipal'
    description: 'MCP eventbus: Key Vault Secrets User'
  }
}

resource kvRoleKorenet 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(kv.id, mcpKorenetObjectId, 'kv-secrets-user')
  scope: kv
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId: mcpKorenetObjectId
    principalType: 'ServicePrincipal'
    description: 'MCP korenet: Key Vault Secrets User'
  }
}

resource kvRoleGraph 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(kv.id, mcpGraphObjectId, 'kv-secrets-user')
  scope: kv
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', kvSecretsUserRoleId)
    principalId: mcpGraphObjectId
    principalType: 'ServicePrincipal'
    description: 'MCP graph: Key Vault Secrets User'
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

@description('Key Vault URI.')
output keyVaultUri string = kv.properties.vaultUri

@description('Key Vault resource ID.')
output keyVaultId string = kv.id
