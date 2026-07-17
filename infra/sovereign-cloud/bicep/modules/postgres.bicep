// KoreNet Sovereign Cloud — PostgreSQL Flexible Server (durable state).
// Entra-only auth (passwordless / sovereign): no admin password is ever set.
@description('Region for the server.')
param location string
@description('Server name (globally unique).')
param serverName string
@description('Environment tag.')
param environment string
@description('Entra tenant id.')
param tenantId string
@description('Object id of the Entra admin (user/group/service principal).')
param aadAdminObjectId string
@description('Entra admin principal display name.')
param aadAdminName string
@description('Entra admin principal type.')
@allowed(['User', 'Group', 'ServicePrincipal'])
param aadAdminPrincipalType string = 'Group'

resource pg 'Microsoft.DBforPostgreSQL/flexibleServers@2023-06-01-preview' = {
  name: serverName
  location: location
  sku: { name: 'Standard_D2ds_v5', tier: 'GeneralPurpose' }
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    version: '16'
    storage: { storageSizeGB: 128, autoGrow: 'Enabled' }
    backup: { backupRetentionDays: 35, geoRedundantBackup: 'Enabled' }
    highAvailability: { mode: 'ZoneRedundant' }
    authConfig: {
      activeDirectoryAuth: 'Enabled'
      passwordAuth: 'Disabled' // sovereign: Entra-only, no password
      tenantId: tenantId
    }
  }
}

resource aadAdmin 'Microsoft.DBforPostgreSQL/flexibleServers/administrators@2023-06-01-preview' = {
  parent: pg
  name: aadAdminObjectId
  properties: {
    principalName: aadAdminName
    principalType: aadAdminPrincipalType
    tenantId: tenantId
  }
}

resource koreDb 'Microsoft.DBforPostgreSQL/flexibleServers/databases@2023-06-01-preview' = {
  parent: pg
  name: 'korenet'
  properties: { charset: 'UTF8', collation: 'en_US.utf8' }
}

output serverId string = pg.id
output serverFqdn string = pg.properties.fullyQualifiedDomainName
