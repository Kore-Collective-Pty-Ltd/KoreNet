// =============================================================================
// Module: acr.bicep
// Provisions Azure Container Registry for MCP service images.
// =============================================================================

@description('Name of the Azure Container Registry.')
param acrName string

@description('Azure region.')
param location string

@description('Resource tags.')
param tags object

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: acrName
  location: location
  tags: tags
  sku: {
    name: 'Basic'
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Enabled'
    zoneRedundancy: 'Disabled'
    policies: {
      retentionPolicy: {
        days: 30
        status: 'enabled'
      }
      trustPolicy: {
        status: 'disabled'
        type: 'Notary'
      }
    }
    encryption: {
      status: 'disabled'
    }
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

@description('ACR login server hostname.')
output loginServer string = acr.properties.loginServer

@description('ACR resource ID.')
output acrId string = acr.id
