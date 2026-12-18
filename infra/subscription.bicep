targetScope = 'subscription'

@minLength(1)
@maxLength(64)
@description('Name of the the environment which is used to generate a short unique hash used in all resources.')
param environmentName string

@minLength(1)
@description('Primary location for all resources')
param location string

@description('Name of the resource group')
param resourceGroupName string = 'rg-${environmentName}'

// Create resource group
resource rg 'Microsoft.Resources/resourceGroups@2021-04-01' = {
  name: resourceGroupName
  location: location
  tags: {
    'azd-env-name': environmentName
  }
}

// Main deployment module
module main 'main.bicep' = {
  name: 'main-deployment'
  scope: rg
  params: {
    environmentName: environmentName
    location: location
  }
}

// Outputs
output RESOURCE_GROUP_ID string = rg.id
output AZURE_CONTAINER_APPS_ENVIRONMENT_DEFAULT_DOMAIN string = main.outputs.AZURE_CONTAINER_APPS_ENVIRONMENT_DEFAULT_DOMAIN
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = main.outputs.AZURE_CONTAINER_REGISTRY_ENDPOINT
output AZURE_COSMOS_CONNECTION_STRING_KEY string = main.outputs.AZURE_COSMOS_CONNECTION_STRING_KEY
output AZURE_KEY_VAULT_ENDPOINT string = main.outputs.AZURE_KEY_VAULT_ENDPOINT
output PRODUCTION_DASHBOARD_ENDPOINT string = main.outputs.PRODUCTION_DASHBOARD_ENDPOINT
output SYMBOLIC_CORE_ENDPOINT string = main.outputs.SYMBOLIC_CORE_ENDPOINT
output KOREID_SERVICE_ENDPOINT string = main.outputs.KOREID_SERVICE_ENDPOINT
