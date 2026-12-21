// =============================================================================
// KoreNet MCP Infrastructure — mcp-infra.bicep
// Entry point for MCP agent infra: ACR, Service Bus topics, identities, RBAC.
// Does NOT create AKS. References existing cluster for OIDC outputs.
// =============================================================================

targetScope = 'resourceGroup'

@description('Azure region for all new resources.')
param location string = 'southafricanorth'

@description('Short environment tag (dev, staging, prod).')
param environment string = 'dev'

@description('Name of the existing AKS cluster.')
param aksClusterName string = 'akskoreneet'

@description('Resource group of the existing AKS cluster.')
param existingAksResourceGroup string

@description('Subscription ID of the existing AKS cluster. Defaults to current subscription.')
param existingAksSubscriptionId string = subscription().subscriptionId

@description('Azure Container Registry name (only used when createAcr = true).')
param acrName string = 'acrkorenet'

@description('Whether to create a new ACR. Set false to use an existing registry.')
param createAcr bool = true

@description('Service Bus namespace name.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Service Bus SKU.')
@allowed(['Basic', 'Standard', 'Premium'])
param serviceBusSku string = 'Standard'

@description('Enable Key Vault module.')
param enableKeyVault bool = false

@description('Key Vault name (required if enableKeyVault = true).')
param keyVaultName string = ''

@description('Resource tags applied to all resources.')
param tags object = {
  environment: environment
  project: 'korenet-mcp'
  managedBy: 'bicep'
}

var prefix = 'korenet-${environment}'

resource aksCluster 'Microsoft.ContainerService/managedClusters@2024-05-01' existing = {
  name: aksClusterName
  scope: resourceGroup(existingAksSubscriptionId, existingAksResourceGroup)
}

// ---------------------------------------------------------------------------
// Modules
// ---------------------------------------------------------------------------

module acr 'modules/acr.bicep' = if (createAcr) {
  name: 'deploy-mcp-acr'
  params: {
    acrName: acrName
    location: location
    tags: tags
  }
}

module serviceBus 'modules/servicebus.bicep' = {
  name: 'deploy-mcp-servicebus'
  params: {
    namespaceName: serviceBusNamespaceName
    sku: serviceBusSku
    location: location
    tags: tags
  }
}

module identity 'modules/identity.bicep' = {
  name: 'deploy-mcp-identities'
  params: {
    prefix: prefix
    location: location
    serviceBusNamespaceName: serviceBus.outputs.namespaceName
    aksOidcIssuerUrl: aksCluster.properties.oidcIssuerProfile.issuerURL
    tags: tags
  }
}

module kv 'modules/keyvault.bicep' = if (enableKeyVault) {
  name: 'deploy-mcp-keyvault'
  params: {
    keyVaultName: keyVaultName
    location: location
    tags: tags
    mcpEventbusObjectId: identity.outputs.mcpEventbusPrincipalId
    mcpKorenetObjectId: identity.outputs.mcpKorenetPrincipalId
    mcpGraphObjectId: identity.outputs.mcpGraphPrincipalId
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

@description('ACR login server (empty if createAcr = false).')
#disable-next-line BCP318
output acrLoginServer string = createAcr ? acr.outputs.loginServer : ''

@description('Service Bus namespace FQDN.')
output serviceBusNamespace string = serviceBus.outputs.namespaceFqdn

@description('Service Bus topic names.')
output serviceBusTopics array = serviceBus.outputs.topicNames

@description('Client ID of uami-mcp-eventbus.')
output mcpEventbusClientId string = identity.outputs.mcpEventbusClientId

@description('Client ID of uami-mcp-korenet.')
output mcpKorenetClientId string = identity.outputs.mcpKorenetClientId

@description('Client ID of uami-mcp-graph.')
output mcpGraphClientId string = identity.outputs.mcpGraphClientId

@description('Client ID of uami-mcp-github.')
output mcpGithubClientId string = identity.outputs.mcpGithubClientId

@description('Client ID of uami-mcp-koreoracle.')
output mcpKoreoracleClientId string = identity.outputs.mcpKoreoracleClientId

@description('Client ID of uami-mcp-auditor (read-only).')
output mcpAuditorClientId string = identity.outputs.mcpAuditorClientId

@description('Principal ID of uami-mcp-eventbus.')
output mcpEventbusPrincipalId string = identity.outputs.mcpEventbusPrincipalId

@description('Principal ID of uami-mcp-korenet.')
output mcpKorenetPrincipalId string = identity.outputs.mcpKorenetPrincipalId

@description('Principal ID of uami-mcp-graph.')
output mcpGraphPrincipalId string = identity.outputs.mcpGraphPrincipalId

@description('Principal ID of uami-mcp-github.')
output mcpGithubPrincipalId string = identity.outputs.mcpGithubPrincipalId

@description('Principal ID of uami-mcp-koreoracle.')
output mcpKoreoraclePrincipalId string = identity.outputs.mcpKoreoraclePrincipalId

@description('Principal ID of uami-mcp-auditor (read-only).')
output mcpAuditorPrincipalId string = identity.outputs.mcpAuditorPrincipalId

@description('Command to retrieve AKS OIDC issuer URL for Workload Identity federation.')
output aksOidcIssuerCommand string = 'az aks show --name ${aksClusterName} --resource-group ${existingAksResourceGroup} --subscription ${existingAksSubscriptionId} --query "oidcIssuerProfile.issuerUrl" -o tsv'
