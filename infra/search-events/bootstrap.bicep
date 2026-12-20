@description('Existing Service Bus namespace that receives search events.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Existing user-assigned identity that already has Service Bus Data Sender.')
param identityName string = 'uami-korenet-default-sb'

@description('AKS OIDC issuer for the search-events service account federation.')
param aksOidcIssuerUrl string

@description('Fixed Service Bus topic for Pipeline Project search activity.')
param searchTopicName string = 'search-events'

@description('Fixed federated credential name for default/search-events.')
param federatedCredentialName string = 'fc-default-search-events'

var serviceAccountSubject = 'system:serviceaccount:default:search-events'

resource serviceBusNamespace 'Microsoft.ServiceBus/namespaces@2024-01-01' existing = {
  name: serviceBusNamespaceName
}

resource searchTopic 'Microsoft.ServiceBus/namespaces/topics@2024-01-01' = {
  parent: serviceBusNamespace
  name: searchTopicName
  properties: {
    enableBatchedOperations: true
    enableExpress: false
    enablePartitioning: false
    maxSizeInMegabytes: 1024
    requiresDuplicateDetection: true
    duplicateDetectionHistoryTimeWindow: 'PT10M'
    supportOrdering: true
    status: 'Active'
  }
}

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2024-11-30' existing = {
  name: identityName
}

resource searchFederation 'Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2024-11-30' = {
  parent: identity
  name: federatedCredentialName
  properties: {
    audiences: [
      'api://AzureADTokenExchange'
    ]
    issuer: aksOidcIssuerUrl
    subject: serviceAccountSubject
  }
}

output identityClientId string = identity.properties.clientId
output identityPrincipalId string = identity.properties.principalId
output searchTopicId string = searchTopic.id
output serviceAccountSubject string = serviceAccountSubject
output federatedCredentialName string = searchFederation.name
