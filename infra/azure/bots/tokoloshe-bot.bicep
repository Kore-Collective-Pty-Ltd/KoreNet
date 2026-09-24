// Deploy with:
//   az deployment group create -g korenetprod -n tokoloshe-bot -f infra/azure/bots/tokoloshe-bot.bicep
@description('Entra app (bot) id for Tokoloshe')
param msaAppId string = '9b804ef8-2310-428c-b105-bd9e58205019'

@description('Entra tenant id')
param msaAppTenantId string = 'c44685be-fd01-4433-a3b6-c46d3e11b82c'

@description('Bot Framework messaging endpoint')
param messagingEndpoint string = 'https://teams-bot.korenet.cloud/api/messages'

resource tokolosheBot 'Microsoft.BotService/botServices@2022-09-15' = {
  name: 'korenet-tokoloshe'
  location: 'global'
  kind: 'azurebot'
  sku: {
    name: 'F0'
  }
  properties: {
    displayName: 'Tokoloshe'
    endpoint: messagingEndpoint
    msaAppId: msaAppId
    msaAppTenantId: msaAppTenantId
    msaAppType: 'SingleTenant'
    publicNetworkAccess: 'Enabled'
  }
}

resource tokolosheTeamsChannel 'Microsoft.BotService/botServices/channels@2022-09-15' = {
  parent: tokolosheBot
  name: 'MsTeamsChannel'
  location: 'global'
  properties: {
    channelName: 'MsTeamsChannel'
  }
}

output botName string = tokolosheBot.name
output endpoint string = tokolosheBot.properties.endpoint
