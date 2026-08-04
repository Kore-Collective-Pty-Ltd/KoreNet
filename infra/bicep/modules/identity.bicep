// =============================================================================
// Module: identity.bicep
// Provisions user-assigned managed identities for MCP workloads + RBAC.
// Includes: eventbus, korenet, graph, github, koreoracle, auditor (read-only).
// =============================================================================

@description('Prefix for identity names (e.g. korenet-dev).')
param prefix string

@description('Azure region.')
param location string

@description('Service Bus namespace name for RBAC assignment.')
param serviceBusNamespaceName string

@description('OIDC issuer URL of the AKS cluster hosting MCP workloads.')
param aksOidcIssuerUrl string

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

resource uamiGithub 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'uami-mcp-github-${prefix}'
  location: location
  tags: tags
}

resource uamiKoreoracle 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'uami-mcp-koreoracle-${prefix}'
  location: location
  tags: tags
}

resource uamiAuditor 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'uami-mcp-auditor-${prefix}'
  location: location
  tags: union(tags, {
    'korenet-role': 'auditor-readonly'
    'korenet-access': 'read-only'
  })
}

resource runbookExecutorFederatedCredential 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: uamiEventbus
  name: 'aks-runbook-executor'
  properties: {
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:korenet-copilot:mcp-runbook-executor-sa'
    audiences: [
      'api://AzureADTokenExchange'
    ]
  }
}

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: serviceBusNamespaceName
}

// ---------------------------------------------------------------------------
// RBAC: Service Bus Data Sender/Receiver → MCP workloads (scoped to namespace)
// Role ID: 69a216fc-b8fb-44d8-bc22-1f3c2cd27a39
// Role ID: 4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0
// ---------------------------------------------------------------------------

var sbDataSenderRoleId = '69a216fc-b8fb-44d8-bc22-1f3c2cd27a39'
var sbDataReceiverRoleId = '4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0'

var senderIdentityIds = [
  uamiEventbus.id
  uamiGraph.id
  uamiGithub.id
  uamiKoreoracle.id
]

var senderPrincipalIds = [
  uamiEventbus.properties.principalId
  uamiGraph.properties.principalId
  uamiGithub.properties.principalId
  uamiKoreoracle.properties.principalId
]

var senderDescriptions = [
  'MCP eventbus server: Service Bus Data Sender'
  'MCP graph server: Service Bus Data Sender for Graph webhook fan-out'
  'MCP GitHub server: Service Bus Data Sender for GitHub webhook fan-out'
  'MCP KoreOracle server: Service Bus Data Sender for Sentinel heartbeat/error events'
]

resource sbSenderRoles 'Microsoft.Authorization/roleAssignments@2022-04-01' = [for i in range(0, length(senderIdentityIds)): {
  name: guid(serviceBusNamespace.id, senderIdentityIds[i], 'sb-data-sender')
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      sbDataSenderRoleId
    )
    principalId: senderPrincipalIds[i]
    principalType: 'ServicePrincipal'
    description: senderDescriptions[i]
  }
}]

resource sbEventbusReceiverRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespace.id, uamiEventbus.id, 'sb-data-receiver')
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      sbDataReceiverRoleId
    )
    principalId: uamiEventbus.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'MCP eventbus server: Service Bus Data Receiver for peek-lock consumers'
  }
}

// ---------------------------------------------------------------------------
// RBAC: Service Bus Data Receiver (read-only) → MCP Auditor
// The auditor identity can ONLY peek/receive messages (no publish/send).
// No Key Vault access. No settlement/payment write capability.
// ---------------------------------------------------------------------------
resource sbAuditorReceiverRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  name: guid(serviceBusNamespace.id, uamiAuditor.id, 'sb-data-receiver-auditor')
  scope: serviceBusNamespace
  properties: {
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions',
      sbDataReceiverRoleId
    )
    principalId: uamiAuditor.properties.principalId
    principalType: 'ServicePrincipal'
    description: 'MCP auditor server: Service Bus Data Receiver ONLY (read-only audit — no send, no KV, no execute)'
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

@description('Client ID of uami-mcp-github.')
output mcpGithubClientId string = uamiGithub.properties.clientId

@description('Principal ID of uami-mcp-github.')
output mcpGithubPrincipalId string = uamiGithub.properties.principalId

@description('Resource ID of uami-mcp-github.')
output mcpGithubResourceId string = uamiGithub.id

@description('Client ID of uami-mcp-koreoracle.')
output mcpKoreoracleClientId string = uamiKoreoracle.properties.clientId

@description('Principal ID of uami-mcp-koreoracle.')
output mcpKoreoraclePrincipalId string = uamiKoreoracle.properties.principalId

@description('Resource ID of uami-mcp-koreoracle.')
output mcpKoreoracleResourceId string = uamiKoreoracle.id

@description('Client ID of uami-mcp-auditor (read-only).')
output mcpAuditorClientId string = uamiAuditor.properties.clientId

@description('Principal ID of uami-mcp-auditor (read-only).')
output mcpAuditorPrincipalId string = uamiAuditor.properties.principalId

@description('Resource ID of uami-mcp-auditor (read-only).')
output mcpAuditorResourceId string = uamiAuditor.id
