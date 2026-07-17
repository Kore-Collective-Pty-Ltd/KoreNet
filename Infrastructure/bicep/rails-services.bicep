@description('Rails services deployment for rails.korenet.cloud')
param domainName string = 'rails.korenet.cloud'
param appServicePlan string = 'korenet-rails-plan'
param location string = resourceGroup().location

resource railsPlan 'Microsoft.Web/serverfarms@2022-03-01' = {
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

resource railsApp 'Microsoft.Web/sites@2022-03-01' = {
  name: 'korenet-rails-services'
  location: location
  properties: {
    serverFarmId: railsPlan.id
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

resource railsCustomDomain 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: railsApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'A'
  }
}

output railsAppUrl string = 'https://${domainName}'
output railsAppName string = railsApp.name
