@description('Azure App Service deployment for KoreNet.API with custom domains')
param location string = resourceGroup().location
param appServicePlanName string = 'KoreNet-ASP'
param appServiceName string = 'WebhooksAPI'
param customDomains array = [
  'hooks.korenet.cloud'
  'api.korenet.cloud'
]

// App Service Plan
resource appServicePlan 'Microsoft.Web/serverfarms@2023-01-01' = {
  name: appServicePlanName
  location: location
  sku: {
    name: 'P1v3'
    tier: 'PremiumV3'
    size: 'P1v3'
    family: 'Pv3'
    capacity: 1
  }
  properties: {
    reserved: false
  }
}

// App Service
resource appService 'Microsoft.Web/sites@2023-01-01' = {
  name: appServiceName
  location: location
  properties: {
    serverFarmId: appServicePlan.id
    httpsOnly: true
    siteConfig: {
      netFrameworkVersion: 'v9.0'
      use32BitWorkerProcess: false
      alwaysOn: true
      ftpsState: 'Disabled'
      minTlsVersion: '1.2'
      http20Enabled: true
      appSettings: [
        {
          name: 'ASPNETCORE_ENVIRONMENT'
          value: 'Production'
        }
        {
          name: 'WEBSITE_RUN_FROM_PACKAGE'
          value: '1'
        }
        {
          name: 'JWT__Issuer'
          value: 'korenet.cloud'
        }
        {
          name: 'JWT__Audience'
          value: 'api.korenet.cloud'
        }
      ]
      connectionStrings: []
    }
  }
}

// Custom Domain Bindings
resource customDomainBindings 'Microsoft.Web/sites/hostNameBindings@2023-01-01' = [for domain in customDomains: {
  parent: appService
  name: domain
  properties: {
    hostNameType: 'Verified'
    sslState: 'SniEnabled'
    customHostNameDnsRecordType: 'CName'
  }
}]

// SSL Certificates (managed certificates)
resource sslCertificates 'Microsoft.Web/certificates@2023-01-01' = [for domain in customDomains: {
  name: '${domain}-ssl'
  location: location
  properties: {
    serverFarmId: appServicePlan.id
    canonicalName: domain
  }
  dependsOn: [
    customDomainBindings
  ]
}]

// Application Insights
resource applicationInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: '${appServiceName}-insights'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    Request_Source: 'rest'
  }
}

// Key Vault for secrets
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'kv-korenet-${uniqueString(resourceGroup().id)}'
  location: location
  properties: {
    sku: {
      family: 'A'
      name: 'standard'
    }
    tenantId: subscription().tenantId
    accessPolicies: [
      {
        tenantId: subscription().tenantId
        objectId: appService.identity.principalId
        permissions: {
          secrets: [
            'get'
            'list'
          ]
        }
      }
    ]
    enabledForDeployment: false
    enabledForDiskEncryption: false
    enabledForTemplateDeployment: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
    enableRbacAuthorization: false
  }
}

// Outputs
output appServiceUrl string = 'https://${appService.properties.defaultHostName}'
output customDomainUrls array = [for domain in customDomains: 'https://${domain}']
output applicationInsightsInstrumentationKey string = applicationInsights.properties.InstrumentationKey
output keyVaultName string = keyVault.name
