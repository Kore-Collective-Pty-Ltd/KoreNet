targetScope = 'resourceGroup'

type FederatedBinding = {
  issuer: string
  namespace: string
  serviceAccount: string
  cluster: string
}

param location string
param identityName string
param federatedBindings FederatedBinding[]

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: identityName
  location: location
  tags: {
    'korenet.cloud/component': 'universal-node-mesh'
    'korenet.cloud/governance': 'pnr-runbook-gated'
    'korenet.cloud/financial-authority': 'false'
  }
}

resource federatedCredentials 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2023-01-31' = [for binding in federatedBindings: {
  parent: identity
  name: guid(identity.id, binding.cluster, binding.namespace, binding.serviceAccount, binding.issuer)
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: binding.issuer
    subject: 'system:serviceaccount:${binding.namespace}:${binding.serviceAccount}'
  }
}]

output clientId string = identity.properties.clientId
output principalId string = identity.properties.principalId
output resourceId string = identity.id
output identity object = {
  clientId: identity.properties.clientId
  principalId: identity.properties.principalId
  resourceId: identity.id
  federatedCredentialCount: length(federatedCredentials)
}
