using 'main.bicep'

// KoreNet Sovereign Cloud — production (South Africa sovereign) parameters.
// Replace the Entra admin object id + name with your platform admin group.
param environment = 'prod'
param namePrefix = 'korenet'
param location = 'southafricanorth'
param allowedLocations = [
  'southafricanorth'
  'southafricawest'
]
param sqlServerName = 'korenet-sql-san-prod'
param acrReplicaLocations = [
  'southafricawest'
]
param aadAdminObjectId = '00000000-0000-0000-0000-000000000000'
param aadAdminName = 'korenet-platform-admins'
