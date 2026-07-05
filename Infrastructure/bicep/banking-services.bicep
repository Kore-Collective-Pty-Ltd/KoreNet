@description('Banking services deployment for bank.korenet.cloud')
param domainName string = 'bank.korenet.cloud'
param appServicePlan string = 'korenet-banking-plan'
param location string = resourceGroup().location

resource bankingPlan 'Microsoft.Web/serverfarms@2022-03-01' = {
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

resource bankingApp 'Microsoft.Web/sites@2022-03-01' = {
  name: 'korenet-banking-services'
  location: location
  properties: {
    serverFarmId: bankingPlan.id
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

resource bankingCustomDomain 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: bankingApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'A'
  }
}

output bankingAppUrl string = 'https://${domainName}'
output bankingAppName string = bankingApp.name
