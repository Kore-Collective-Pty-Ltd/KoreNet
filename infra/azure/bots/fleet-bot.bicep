@description('Azure Bot resource name, e.g. korenet-tokoloshe')
param botServiceName string

@description('Entra app (bot) id')
param msaAppId string

@description('Entra tenant id')
param msaAppTenantId string

@description('Agent display name')
param displayName string

@description('Bot Framework messaging endpoint')
param messagingEndpoint string = 'https://teams-bot.korenet.cloud/api/messages'

resource fleetBot 'Microsoft.BotService/botServices@2022-09-15' = {
  name: botServiceName
  location: 'global'
  kind: 'azurebot'
  sku: {
    name: 'F0'
  }
  properties: {
    displayName: displayName
    endpoint: messagingEndpoint
    msaAppId: msaAppId
    msaAppTenantId: msaAppTenantId
    msaAppType: 'SingleTenant'
    publicNetworkAccess: 'Enabled'
  }
}

resource teamsChannel 'Microsoft.BotService/botServices/channels@2022-09-15' = {
  parent: fleetBot
  name: 'MsTeamsChannel'
  location: 'global'
  properties: {
    channelName: 'MsTeamsChannel'
  }
}

output botName string = fleetBot.name
output endpoint string = fleetBot.properties.endpoint
