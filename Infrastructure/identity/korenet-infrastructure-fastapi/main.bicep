<<<<<<< HEAD
targetScope = 'subscription'

@description('Azure region for the user-assigned managed identity.')
param location string

@description('Resource group where the dedicated managed identity is created.')
param identityResourceGroupName string

@description('Name of the dedicated user-assigned managed identity.')
param identityName string = 'id-korenet-infrastructure-fastapi'

@description('AKS OIDC issuer URL, including the trailing slash.')
param aksOidcIssuerUrl string

@description('Resource ID of the Azure AI Services account hosting the chat model deployment.')
param aiServicesAccountResourceId string

@description('Kubernetes namespaces whose FastAPI service account may federate to this identity.')
param kubernetesNamespaces array = [
  'default'
  'korenet'
]

module identity './identity.bicep' = {
  scope: resourceGroup(identityResourceGroupName)
  params: {
    location: location
    identityName: identityName
    aksOidcIssuerUrl: aksOidcIssuerUrl
    kubernetesNamespaces: kubernetesNamespaces
  }
}

module rbac './rbac.bicep' = {
  scope: resourceGroup(
    split(aiServicesAccountResourceId, '/')[2],
    split(aiServicesAccountResourceId, '/')[4]
  )
  params: {
    aiServicesAccountName: split(aiServicesAccountResourceId, '/')[8]
    principalId: identity.outputs.principalId
  }
}

output clientId string = identity.outputs.clientId
output principalId string = identity.outputs.principalId
output serviceAccountSubjects array = identity.outputs.serviceAccountSubjects
=======
targetScope = 'subscription'

@description('Azure region for the user-assigned managed identity.')
param location string

@description('Resource group where the dedicated managed identity is created.')
param identityResourceGroupName string

@description('Name of the dedicated user-assigned managed identity.')
param identityName string = 'id-korenet-infrastructure-fastapi'

@description('AKS OIDC issuer URL, including the trailing slash.')
param aksOidcIssuerUrl string

@description('Resource ID of the Azure AI Services account hosting the chat model deployment.')
param aiServicesAccountResourceId string

@description('Kubernetes namespaces whose FastAPI service account may federate to this identity.')
param kubernetesNamespaces array = [
  'default'
  'korenet'
]

module identity './identity.bicep' = {
  scope: resourceGroup(identityResourceGroupName)
  params: {
    location: location
    identityName: identityName
    aksOidcIssuerUrl: aksOidcIssuerUrl
    kubernetesNamespaces: kubernetesNamespaces
  }
}

module rbac './rbac.bicep' = {
  scope: resourceGroup(
    split(aiServicesAccountResourceId, '/')[2],
    split(aiServicesAccountResourceId, '/')[4]
  )
  params: {
    aiServicesAccountName: split(aiServicesAccountResourceId, '/')[8]
    principalId: identity.outputs.principalId
  }
}

output clientId string = identity.outputs.clientId
output principalId string = identity.outputs.principalId
output serviceAccountSubjects array = identity.outputs.serviceAccountSubjects
>>>>>>> origin/main
