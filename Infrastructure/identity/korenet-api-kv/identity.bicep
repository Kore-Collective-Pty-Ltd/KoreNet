targetScope = 'resourceGroup'

@description('Existing dedicated KoreNet API Key Vault managed identity name.')
param identityName string = 'id-korenet-api-kv'

@description('AKS OIDC issuer URL, including the trailing slash.')
param aksOidcIssuerUrl string

@description('Kubernetes service-account subjects allowed to use this identity.')
param serviceAccountSubjects array = [
  'system:serviceaccount:default:korenet-korenet-api'
  'system:serviceaccount:korenet:korenet-akskoreneet-korenet-api'
]

resource apiKeyVaultIdentity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: identityName
}

resource federatedCredentials 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [for (subject, index) in serviceAccountSubjects: {
  parent: apiKeyVaultIdentity
  name: 'aks-korenet-api-${index}'
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: aksOidcIssuerUrl
    subject: subject
  }
}]

output clientId string = apiKeyVaultIdentity.properties.clientId
output principalId string = apiKeyVaultIdentity.properties.principalId
output federatedSubjects array = serviceAccountSubjects
