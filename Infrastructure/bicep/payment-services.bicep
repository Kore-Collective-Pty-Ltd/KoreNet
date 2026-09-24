@description('Payment services deployment for pay.korenet.cloud')
param domainName string = 'pay.korenet.cloud'
param appServicePlan string = 'korenet-payment-plan'
param location string = resourceGroup().location

resource paymentPlan 'Microsoft.Web/serverfarms@2022-03-01' = {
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

resource paymentApp 'Microsoft.Web/sites@2022-03-01' = {
  name: 'korenet-payment-services'
  location: location
  properties: {
    serverFarmId: paymentPlan.id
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

resource paymentCustomDomain 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: paymentApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'A'
  }
}

output paymentAppUrl string = 'https://${domainName}'
output paymentAppName string = paymentApp.name
