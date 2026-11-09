@description('Azure SignalR Service for KoreNet real-time push (notifications, payment/approval/vault status).')

param location string = resourceGroup().location

@description('SignalR resource name.')
param signalRName string = 'korenet-signalr'

@description('SignalR SKU. Standard_S1 supports production scale and multiple units.')
@allowed([
  'Free_F1'
  'Standard_S1'
])
param skuName string = 'Standard_S1'

@description('Unit count (1,2,5,10,...). Free tier must be 1.')
param capacity int = 1

@description('Allowed CORS origins for the SignalR service (the SPA / dashboard origins).')
param allowedOrigins array = [
  'https://api.korenet.cloud'
  'https://control.korenet.cloud'
  'https://admin.korenet.cloud'
]

@description('Object id (principal id) of the workload/managed identity that hosts the SignalR hub. Leave empty to skip role assignment.')
param appPrincipalId string = ''

resource signalR 'Microsoft.SignalRService/signalR@2024-03-01' = {
  name: signalRName
  location: location
  sku: {
    name: skuName
    tier: skuName == 'Free_F1' ? 'Free' : 'Standard'
    capacity: capacity
  }
  kind: 'SignalR'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    // Default mode: the app self-hosts the hub and uses Azure SignalR as the
    // backplane (builder.Services.AddSignalR().AddAzureSignalR()).
    features: [
      {
        flag: 'ServiceMode'
        value: 'Default'
      }
      {
        flag: 'EnableConnectivityLogs'
        value: 'True'
      }
    ]
    cors: {
      allowedOrigins: allowedOrigins
    }
    tls: {
      clientCertEnabled: false
    }
  }
}

// SignalR App Server role lets the app negotiate/broadcast using managed identity (no keys).
var signalRAppServerRoleId = '420fcaa2-552c-430f-98ca-3264be4806c7'

resource signalRRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = if (!empty(appPrincipalId)) {
  name: guid(signalR.id, appPrincipalId, signalRAppServerRoleId)
  scope: signalR
  properties: {
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', signalRAppServerRoleId)
    principalId: appPrincipalId
    principalType: 'ServicePrincipal'
  }
}

output signalRName string = signalR.name
output signalRHostName string = signalR.properties.hostName
output signalREndpoint string = 'https://${signalR.properties.hostName}'
