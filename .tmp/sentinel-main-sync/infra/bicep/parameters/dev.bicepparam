using '../mcp-infra.bicep'

param location = 'southafricanorth'
param environment = 'dev'
param aksClusterName = 'akskoreneet'
param existingAksResourceGroup = 'rg-akskoreneet'   // UPDATE: actual AKS resource group
param existingAksSubscriptionId = ''                 // Leave empty to use current subscription
param acrName = 'acrkorenet'                         // UPDATE: must be globally unique
param serviceBusNamespaceName = 'sb-korenet-dev'
param serviceBusSku = 'Standard'
param enableKeyVault = false
param keyVaultName = ''

param tags = {
  environment: 'dev'
  project: 'korenet-mcp'
  managedBy: 'bicep'
  owner: 'platform-team'
}
