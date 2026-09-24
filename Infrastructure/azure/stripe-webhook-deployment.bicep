@description('Location for all resources')
param location string = resourceGroup().location

@description('Environment name')
param environment string = 'prod'

@description('Container Registry name')
param acrName string = 'korenetsacr'

@description('AKS cluster name')
param aksClusterName string = 'akskoreneet'

@description('Key Vault name for secrets')
param keyVaultName string = 'koreconfigsa'

@description('Stripe webhook endpoint secret name in Key Vault')
param stripeWebhookSecretName string = 'stripehook-secret'

resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource aks 'Microsoft.ContainerService/managedClusters@2023-08-01' existing = {
  name: aksClusterName
}

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: keyVaultName
}

// Application Insights for monitoring
resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'stripehook-insights-${environment}'
  location: location
  kind: 'web'
  properties: {
    Application_Type: 'web'
    Flow_Type: 'Redfield'
    Request_Source: 'IbizaAIExtension'
  }
}

// Log Analytics Workspace
resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: 'stripehook-logs-${environment}'
  location: location
  properties: {
    sku: {
      name: 'PerGB2018'
    }
    retentionInDays: 30
  }
}

// Azure Monitor Alert Rules
resource webhookErrorAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'stripehook-error-rate'
  location: 'global'
  properties: {
    description: 'Alert when Stripe webhook error rate exceeds 5%'
    severity: 2
    enabled: true
    scopes: [
      appInsights.id
    ]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'ErrorRate'
          metricName: 'requests/failed'
          operator: 'GreaterThan'
          threshold: 5
          timeAggregation: 'Average'
        }
      ]
    }
    actions: []
  }
}

resource webhookLatencyAlert 'Microsoft.Insights/metricAlerts@2018-03-01' = {
  name: 'stripehook-high-latency'
  location: 'global'
  properties: {
    description: 'Alert when Stripe webhook response time exceeds 2 seconds'
    severity: 3
    enabled: true
    scopes: [
      appInsights.id
    ]
    evaluationFrequency: 'PT1M'
    windowSize: 'PT5M'
    criteria: {
      'odata.type': 'Microsoft.Azure.Monitor.SingleResourceMultipleMetricCriteria'
      allOf: [
        {
          name: 'ResponseTime'
          metricName: 'requests/duration'
          operator: 'GreaterThan'
          threshold: 2000
          timeAggregation: 'Average'
        }
      ]
    }
    actions: []
  }
}

output appInsightsInstrumentationKey string = appInsights.properties.InstrumentationKey
output appInsightsConnectionString string = appInsights.properties.ConnectionString
output logAnalyticsWorkspaceId string = logAnalytics.id
