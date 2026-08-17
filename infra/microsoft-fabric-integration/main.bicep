@description('Azure region for the user-assigned managed identity.')
param location string = resourceGroup().location

@description('Name of the dedicated Microsoft Fabric integration identity.')
param identityName string = 'uami-microsoftfabric-integration-korenet-prod'

@description('AKS OIDC issuer URL.')
param oidcIssuer string

@description('Kubernetes namespace containing the integration ServiceAccount.')
param serviceAccountNamespace string = 'default'

@description('Kubernetes ServiceAccount federated to this identity.')
param serviceAccountName string = 'microsoftfabric-integration-sa'

resource fabricIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
  tags: {
    workload: 'microsoft-fabric-integration'
    environment: 'production'
    owner: 'korenet'
  }
}

resource aksFederation 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = {
  parent: fabricIdentity
  name: 'aks-microsoftfabric-integration'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: oidcIssuer
    subject: 'system:serviceaccount:${serviceAccountNamespace}:${serviceAccountName}'
  }
}

output identityResourceId string = fabricIdentity.id
output clientId string = fabricIdentity.properties.clientId
output principalId string = fabricIdentity.properties.principalId
output federatedCredentialName string = aksFederation.name
