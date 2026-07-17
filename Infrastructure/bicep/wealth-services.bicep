@description('Wealth management services deployment for wealth.korenet.cloud')
param domainName string = 'wealth.korenet.cloud'
param appServicePlan string = 'korenet-wealth-plan'
param location string = resourceGroup().location

resource wealthPlan 'Microsoft.Web/serverfarms@2022-03-01' = {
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

resource wealthApp 'Microsoft.Web/sites@2022-03-01' = {
  name: 'korenet-wealth-services'
  location: location
  properties: {
    serverFarmId: wealthPlan.id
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

resource wealthCustomDomain 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: wealthApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'A'
  }
}

output wealthAppUrl string = 'https://${domainName}'
output wealthAppName string = wealthApp.name
