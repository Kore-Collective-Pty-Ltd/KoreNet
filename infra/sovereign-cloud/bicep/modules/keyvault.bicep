// KoreNet Sovereign Cloud — Key Vault (RBAC, soft-delete, purge protection).
@description('Region for the vault.')
param location string
@description('Vault name (globally unique).')
param vaultName string
@description('Environment tag.')
param environment string
@description('Entra tenant id.')
param tenantId string

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: vaultName
  location: location
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    tenantId: tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true // RBAC model — no access policies
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
    enablePurgeProtection: true
    publicNetworkAccess: 'Enabled'
    networkAcls: { defaultAction: 'Allow', bypass: 'AzureServices' }
  }
}

output vaultId string = vault.id
output vaultUri string = vault.properties.vaultUri
