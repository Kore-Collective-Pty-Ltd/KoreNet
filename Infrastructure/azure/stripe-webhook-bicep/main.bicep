@description('Location for all resources')
param location string = resourceGroup().location

@description('Environment name')
param environment string = 'prod'

@description('Stripe webhook secret')
@secure()
param stripeWebhookSecret string

@description('Stripe secret key')
@secure()
param stripeSecretKey string

@description('Container registry name')
param containerRegistryName string = 'korenetsacr'

@description('AKS cluster name')
param aksClusterName string = 'akskoreneet'

@description('Key vault name for certificates')
param keyVaultName string = 'koreconfigsa'

// Variables
var stripeWebhookAppName = 'stripehook-${environment}'
var tags = {
  Environment: environment
  Application: 'KoreNet'
  Component: 'StripeWebhook'
}

// Existing resources
resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: containerRegistryName
}

resource aksCluster 'Microsoft.ContainerService/managedClusters@2023-08-01' existing = {
  name: aksClusterName
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// Application Insights for monitoring
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: '${stripeWebhookAppName}-insights'
  location: location
  kind: 'web'
  tags: tags
  properties: {
    Application_Type: 'web'
    Flow_Type: 'Redfield'
    Request_Source: 'IbizaAIExtension'
  }
}

// Log Analytics Workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: '${stripeWebhookAppName}-logs'
  location: location
  tags: tags
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
    features: {
      searchVersion: 1
      legacy: 0
      enableLogAccessUsingOnlyResourcePermissions: true
    }
  }
}

// Key Vault secrets for Stripe configuration
resource stripeWebhookSecretKv 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'stripehook-secret'
  properties: {
    value: stripeWebhookSecret
    attributes: {
      enabled: true
    }
  }
}

resource stripeSecretKeyKv 'Microsoft.KeyVault/vaults/secrets@2023-07-01' = {
  parent: keyVault
  name: 'stripe-secret-key'
  properties: {
    value: stripeSecretKey
    attributes: {
      enabled: true
    }
  }
}

// Network Security Group for additional security
resource nsg 'Microsoft.Network/networkSecurityGroups@2023-06-01' = {
  name: '${stripeWebhookAppName}-nsg'
  location: location
  tags: tags
  properties: {
    securityRules: [
      {
        name: 'AllowHTTPS'
        properties: {
          protocol: 'Tcp'
          sourcePortRange: '*'
          destinationPortRange: '443'
          sourceAddressPrefix: '*'
          destinationAddressPrefix: '*'
          access: 'Allow'
          priority: 1000
          direction: 'Inbound'
        }
      }
      {
        name: 'AllowHTTP'
        properties: {
          protocol: 'Tcp'
          sourcePortRange: '*'
          destinationPortRange: '80'
          sourceAddressPrefix: '*'
          destinationAddressPrefix: '*'
          access: 'Allow'
          priority: 1001
          direction: 'Inbound'
        }
      }
      {
        name: 'AllowStripeIPs'
        properties: {
          protocol: 'Tcp'
          sourcePortRange: '*'
          destinationPortRange: '443'
          sourceAddressPrefixes: [
            '3.18.12.0/23'
            '3.130.192.0/22'
            '13.114.14.0/24'
            '18.208.0.0/13'
            '35.154.0.0/16'
          ]
          destinationAddressPrefix: '*'
          access: 'Allow'
          priority: 900
          direction: 'Inbound'
        }
      }
    ]
  }
}

// Outputs
output appInsightsInstrumentationKey string = appInsights.properties.InstrumentationKey
output appInsightsConnectionString string = appInsights.properties.ConnectionString
output logAnalyticsWorkspaceId string = logAnalytics.id
output containerRegistryLoginServer string = containerRegistry.properties.loginServer
output aksClusterName string = aksCluster.name
output keyVaultName string = keyVault.name
