using './universal-node-mesh-identity.bicep'

param location = 'eastus'
param identityResourceGroupName = 'korenetprod'
param identityName = 'uami-universal-node-mesh-prod'
param federatedBindings = []
param acrResourceGroupName = 'KoreNet'
param acrName = 'korenetsacr'
param eventingResourceGroupName = 'korenetprod'
param serviceBusNamespaceName = 'korenet-servicebus-premium'
param eventHubsNamespaceName = 'korenet-eventhub-ns'
param eventGridTopicName = 'egt-benjii-prime'
