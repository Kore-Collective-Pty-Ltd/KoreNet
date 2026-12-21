targetScope = 'subscription'

type FederatedBinding = {
  @description('Measured AKS OIDC issuer URL.')
  issuer: string
  @description('Kubernetes namespace containing the service account.')
  namespace: string
  @description('Kubernetes service account name.')
  serviceAccount: string
  @description('Cluster name used only for deterministic naming and audit.')
  cluster: string
}

@description('Azure region for the user-assigned managed identity.')
param location string = deployment().location

@description('Resource group where the user-assigned managed identity is deployed.')
param identityResourceGroupName string = 'korenetprod'

@description('Name of the universal node mesh user-assigned managed identity.')
param identityName string = 'uami-universal-node-mesh-prod'

@description('Measured AKS OIDC bindings. Keep empty until OIDC and Workload Identity are enabled and re-read from Azure.')
param federatedBindings FederatedBinding[] = []

@description('Resource group containing the KoreNet ACR.')
param acrResourceGroupName string = 'KoreNet'

@description('KoreNet ACR name.')
param acrName string = 'korenetsacr'

@description('Resource group containing Service Bus, Event Hubs, and Event Grid.')
param eventingResourceGroupName string = 'korenetprod'

@description('Service Bus namespace used for canonical events.')
param serviceBusNamespaceName string = 'korenet-servicebus-premium'

@description('Event Hubs namespace used for mirrored events.')
param eventHubsNamespaceName string = 'korenet-eventhub-ns'

@description('Event Grid topic used for Benjii Prime ecosystem fan-out.')
param eventGridTopicName string = 'egt-benjii-prime'

module identity './modules/universal-node-identity.bicep' = {
  scope: resourceGroup(identityResourceGroupName)
  params: {
    location: location
    identityName: identityName
    federatedBindings: federatedBindings
  }
}

module acrRole './modules/universal-node-acr-role.bicep' = {
  scope: resourceGroup(acrResourceGroupName)
  params: {
    acrName: acrName
    principalId: identity.outputs.principalId
    identityResourceId: identity.outputs.resourceId
  }
}

module eventingRoles './modules/universal-node-eventing-roles.bicep' = {
  scope: resourceGroup(eventingResourceGroupName)
  params: {
    serviceBusNamespaceName: serviceBusNamespaceName
    eventHubsNamespaceName: eventHubsNamespaceName
    eventGridTopicName: eventGridTopicName
    principalId: identity.outputs.principalId
    identityResourceId: identity.outputs.resourceId
  }
}

output identity object = identity.outputs.identity
