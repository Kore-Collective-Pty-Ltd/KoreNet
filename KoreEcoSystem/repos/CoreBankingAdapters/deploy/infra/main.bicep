// CoreBankingAdapters Infrastructure - Azure Bicep
targetScope = 'resourceGroup'

@description('Environment name')
param environment string = 'staging'

@description('Location for resources')
param location string = resourceGroup().location

@description('Container registry name')
param acrName string = 'korecollective'

@description('AKS cluster name')
param aksClusterName string = 'kors-aks-${environment}'

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' existing = {
  name: acrName
}

resource aksCluster 'Microsoft.ContainerService/managedClusters@2024-01-01' existing = {
  name: aksClusterName
}

// Service Bus namespace for messaging
resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2022-10-01-preview' existing = {
  name: 'kors-servicebus-${environment}'
}

// Key Vault for secrets
resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: 'kors-kv-${environment}'
}

output acrLoginServer string = containerRegistry.properties.loginServer
output aksClusterFqdn string = aksCluster.properties.fqdn
