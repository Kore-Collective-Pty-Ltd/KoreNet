@description('Connection services deployment for connect.korenet.cloud')
param domainName string = 'connect.korenet.cloud'
param appServicePlan string = 'korenet-connection-plan'
param location string = resourceGroup().location

resource connectionPlan 'Microsoft.Web/serverfarms@2022-03-01' = {
  name: appServicePlan
  location: location
  sku: {
    name: 'B1'
    tier: 'Basic'
  }
  properties: {
    reserved: false
  }
}

resource connectionApp 'Microsoft.Web/sites@2022-03-01' = {
  name: 'korenet-connection-services'
  location: location
  properties: {
    serverFarmId: connectionPlan.id
    httpsOnly: true
    siteConfig: {
      netFrameworkVersion: 'v8.0'
      appSettings: [
        {
          name: 'WEBSITE_RUN_FROM_PACKAGE'
          value: '1'
        }
        {
          name: 'ASPNETCORE_ENVIRONMENT'
          value: 'Production'
        }
      ]
    }
  }
}

resource connectionCustomDomain 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: connectionApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'A'
  }
}

output connectionAppUrl string = 'https://${domainName}'
output connectionAppName string = connectionApp.name
