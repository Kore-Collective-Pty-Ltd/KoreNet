// KoreNet Sovereign Cloud — geo-replicated Azure Container Registry.
@description('Primary region for the registry.')
param location string
@description('Resource name (globally unique, alphanumeric).')
param registryName string
@description('Environment tag.')
param environment string
@description('Regions to geo-replicate the registry to (excluding the primary).')
param replicaLocations array = []

resource acr 'Microsoft.ContainerRegistry/registries@2023-11-01-preview' = {
  name: registryName
  location: location
  sku: { name: 'Premium' } // Premium required for geo-replication + private link
  tags: { environment: environment, platform: 'korenet-sovereign' }
  properties: {
    adminUserEnabled: false // Workload Identity / RBAC only — never admin creds
    publicNetworkAccess: 'Enabled'
    zoneRedundancy: 'Enabled'
    policies: {
      quarantinePolicy: { status: 'enabled' }
      trustPolicy: { type: 'Notary', status: 'enabled' }
      retentionPolicy: { status: 'enabled', days: 30 }
    }
  }
}

resource replicas 'Microsoft.ContainerRegistry/registries/replications@2023-11-01-preview' = [
  for region in replicaLocations: {
    parent: acr
    name: region
    location: region
    properties: { zoneRedundancy: 'Enabled' }
  }
]

output registryId string = acr.id
output loginServer string = acr.properties.loginServer
