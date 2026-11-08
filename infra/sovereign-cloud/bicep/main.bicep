// KoreNet Sovereign Cloud — resource-group-scoped orchestrator.
//
// Deploys one sovereign-region stack: observability, ACR (geo-replicated),
// Key Vault, Service Bus (+ doctrine topics), Event Hub + Event Grid, Redis,
// existing Entra-governed Azure SQL, Azure OpenAI (+ embedding/chat deployments), AKS
// (Workload Identity + Azure RBAC), and a data-residency policy assignment.
//
// Multi-region: deploy this stack once per sovereign region and front it with
// Azure Front Door / Traffic Manager (global module, out of RG scope). ACR is
// geo-replicated; Azure SQL durability and geo-DR are managed by its approved owner.
//
// Validate: az bicep build --file main.bicep
// Deploy:   az deployment group create -g <rg> -f main.bicep -p main.bicepparam
targetScope = 'resourceGroup'

@description('Primary region for this stack.')
param location string = resourceGroup().location
@description('Environment (dev|staging|prod).')
param environment string
@description('Short, globally-unique resource name prefix (lowercase alphanumeric).')
@minLength(3)
@maxLength(12)
param namePrefix string
@description('Entra tenant id.')
param tenantId string = tenant().tenantId
@description('Object id of the Entra admin group for platform RBAC.')
param aadAdminObjectId string
@description('Entra admin group display name (retained for platform policy).')
param aadAdminName string
@description('Name of existing approved Azure SQL logical server. Does not provision or change a database.')
param sqlServerName string
@description('Approved sovereign regions (data residency).')
param allowedLocations array
@description('ACR geo-replication target regions (excluding primary).')
param acrReplicaLocations array = []

var uniquePart = uniqueString(resourceGroup().id)
var acrName = toLower('${namePrefix}acr${take(uniquePart, 6)}')
var kvName = take(toLower('${namePrefix}kv${uniquePart}'), 24)
var sbName = toLower('${namePrefix}-sb-${take(uniquePart, 6)}')
var ehName = toLower('${namePrefix}-eh-${take(uniquePart, 6)}')
var egName = toLower('${namePrefix}-eg-${take(uniquePart, 6)}')
var redisName = toLower('${namePrefix}-redis-${take(uniquePart, 6)}')
var aoaiName = toLower('${namePrefix}-oai-${take(uniquePart, 6)}')
var aksName = '${namePrefix}-aks'

module residency 'modules/dataresidency.bicep' = {
  name: 'residency'
  params: { allowedLocations: allowedLocations, environment: environment }
}

module obs 'modules/observability.bicep' = {
  name: 'observability'
  params: { location: location, prefix: namePrefix, environment: environment }
}

module acr 'modules/acr.bicep' = {
  name: 'acr'
  params: {
    location: location
    registryName: acrName
    environment: environment
    replicaLocations: acrReplicaLocations
  }
}

module kv 'modules/keyvault.bicep' = {
  name: 'keyvault'
  params: {
    location: location
    vaultName: kvName
    environment: environment
    tenantId: tenantId
  }
}

module sb 'modules/servicebus.bicep' = {
  name: 'servicebus'
  params: { location: location, namespaceName: sbName, environment: environment }
}

module eventing 'modules/eventing.bicep' = {
  name: 'eventing'
  params: {
    location: location
    eventHubNamespaceName: ehName
    eventGridTopicName: egName
    environment: environment
  }
}

module redis 'modules/redis.bicep' = {
  name: 'redis'
  params: { location: location, redisName: redisName, environment: environment }
}

// Read-only reference to separately authorized Azure SQL.
// No SQL database changes occur when deploying this infrastructure stack.
resource sql 'Microsoft.Sql/servers@2023-08-01' existing = {
  name: sqlServerName
}

module openai 'modules/openai.bicep' = {
  name: 'openai'
  params: { location: location, accountName: aoaiName, environment: environment }
}

module aks 'modules/aks.bicep' = {
  name: 'aks'
  params: {
    location: location
    clusterName: aksName
    dnsPrefix: '${namePrefix}-${environment}'
    environment: environment
    logAnalyticsWorkspaceId: obs.outputs.workspaceId
  }
}

output acrLoginServer string = acr.outputs.loginServer
output keyVaultUri string = kv.outputs.vaultUri
output serviceBusFqdn string = sb.outputs.namespaceFqdn
output eventGridEndpoint string = eventing.outputs.eventGridEndpoint
output sqlFqdn string = sql.properties.fullyQualifiedDomainName
output openAiEndpoint string = openai.outputs.endpoint
output aksOidcIssuerUrl string = aks.outputs.oidcIssuerUrl
output appInsightsConnectionString string = obs.outputs.appInsightsConnectionString
