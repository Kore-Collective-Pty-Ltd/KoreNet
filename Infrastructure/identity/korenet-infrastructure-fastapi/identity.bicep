<<<<<<< HEAD
targetScope = 'resourceGroup'

@description('Azure region for the user-assigned managed identity.')
param location string

@description('Name of the dedicated user-assigned managed identity.')
param identityName string

@description('AKS OIDC issuer URL, including the trailing slash.')
param aksOidcIssuerUrl string

@description('Kubernetes namespaces whose FastAPI service account may federate to this identity.')
param kubernetesNamespaces array

var serviceAccountName = 'korenet-infrastructure-fastapi'

resource fastApiIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
}

resource federatedCredentials 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [for namespace in kubernetesNamespaces: {
  parent: fastApiIdentity
  name: 'aks-${namespace}-${serviceAccountName}'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${namespace}:${serviceAccountName}'
  }
}]

output clientId string = fastApiIdentity.properties.clientId
output principalId string = fastApiIdentity.properties.principalId
output serviceAccountSubjects array = [for namespace in kubernetesNamespaces: 'system:serviceaccount:${namespace}:${serviceAccountName}']
=======
targetScope = 'resourceGroup'

@description('Azure region for the user-assigned managed identity.')
param location string

@description('Name of the dedicated user-assigned managed identity.')
param identityName string

@description('AKS OIDC issuer URL, including the trailing slash.')
param aksOidcIssuerUrl string

@description('Kubernetes namespaces whose FastAPI service account may federate to this identity.')
param kubernetesNamespaces array

var serviceAccountName = 'korenet-infrastructure-fastapi'

resource fastApiIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
}

resource federatedCredentials 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [for namespace in kubernetesNamespaces: {
  parent: fastApiIdentity
  name: 'aks-${namespace}-${serviceAccountName}'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: aksOidcIssuerUrl
    subject: 'system:serviceaccount:${namespace}:${serviceAccountName}'
  }
}]

output clientId string = fastApiIdentity.properties.clientId
output principalId string = fastApiIdentity.properties.principalId
output serviceAccountSubjects array = [for namespace in kubernetesNamespaces: 'system:serviceaccount:${namespace}:${serviceAccountName}']
>>>>>>> origin/main
