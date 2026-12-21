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

// Custom domain must be bound WITHOUT SNI/thumbprint first so Azure can verify
// domain ownership against the site before a certificate can be issued/attached.
resource bankingCustomDomain 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: bankingApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'Disabled'
    customHostNameDnsRecordType: 'A'
  }
}

// App Service Managed Certificate for the custom domain. Requires the
// hostNameBinding above to already exist for domain-ownership validation.
resource bankingCertificate 'Microsoft.Web/certificates@2022-03-01' = {
  name: '${domainName}-cert'
  location: location
  properties: {
    serverFarmId: bankingPlan.id
    canonicalName: domainName
    hostNames: [
      domainName
    ]
  }
  dependsOn: [
    bankingCustomDomain
  ]
}

// Re-bind the custom domain with SNI enabled and the issued certificate's
// thumbprint so HTTPS requests to bank.korenet.cloud actually terminate TLS
// with a valid certificate instead of the default/no certificate (which
// causes browser SSL errors).
resource bankingCustomDomainSsl 'Microsoft.Web/sites/hostNameBindings@2022-03-01' = {
  parent: bankingApp
  name: domainName
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'A'
    thumbprint: bankingCertificate.properties.thumbprint
  }
}

output bankingAppUrl string = 'https://${domainName}'
output bankingAppName string = bankingApp.name
