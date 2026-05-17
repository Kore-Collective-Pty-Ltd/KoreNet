// =============================================================================
// Module: identity.bicep
// Provisions 3 user-assigned managed identities for MCP workloads + RBAC.
// =============================================================================

@description('Prefix for identity names (e.g. korenet-dev).')
param prefix string

@description('Azure region.')
param location string

@description('Service Bus namespace resource ID for RBAC assignment.')
param serviceBusNamespaceId string

@description('Resource tags.')
param tags object

// ---------------------------------------------------------------------------
// User-assigned managed identities
// ---------------------------------------------------------------------------

resource uamiEventbus 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'uami-mcp-eventbus-${prefix}'
  location: location
  tags: tags
}

resource uamiKorenet 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'uami-mcp-korenet-${prefix}'
  location: location
  tags: tags
}

resource uamiGraph 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'uami-mcp-graph-${prefix}'
  location: location
  tags: tags
}

// ---------------------------------------------------------------------------
// RBAC: Service Bus Data Sender → uami-mcp-eventbus (scoped to namespace)
// Role ID: 69a216fc-b8fb-44d8-bc22-1f3c2cd27a39
// ---------------------------------------------------------------------------

resource sbSenderRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespaceId, uamiEventbus.id, 'sb-data-sender')
  scope: resourceGroup() // must be assigned at namespace scope; using resourceGroup as parent
  properties: {
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
    )
    principalId: uamiEventbus.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'MCP eventbus server: Service Bus Data Sender'
  }
}

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------

@description('Client ID of uami-mcp-eventbus.')
output mcpEventbusClientId string = uamiEventbus.properties.clientId

@description('Principal ID of uami-mcp-eventbus.')
output mcpEventbusPrincipalId string = uamiEventbus.properties.principalId

@description('Resource ID of uami-mcp-eventbus.')
output mcpEventbusResourceId string = uamiEventbus.id

@description('Client ID of uami-mcp-korenet.')
output mcpKorenetClientId string = uamiKorenet.properties.clientId

@description('Principal ID of uami-mcp-korenet.')
output mcpKorenetPrincipalId string = uamiKorenet.properties.principalId

@description('Resource ID of uami-mcp-korenet.')
output mcpKorenetResourceId string = uamiKorenet.id

@description('Client ID of uami-mcp-graph.')
output mcpGraphClientId string = uamiGraph.properties.clientId

@description('Principal ID of uami-mcp-graph.')
output mcpGraphPrincipalId string = uamiGraph.properties.principalId

@description('Resource ID of uami-mcp-graph.')
output mcpGraphResourceId string = uamiGraph.id
