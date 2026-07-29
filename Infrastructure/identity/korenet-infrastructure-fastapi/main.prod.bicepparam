<<<<<<< HEAD
using './main.bicep'

param location = 'eastus'
param identityResourceGroupName = 'korenetprod'
param identityName = 'id-korenet-infrastructure-fastapi'
param aksOidcIssuerUrl = 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/'
param aiServicesAccountResourceId = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/AI/providers/Microsoft.CognitiveServices/accounts/KoreHubServices'
param kubernetesNamespaces = [
  'default'
  'korenet'
]
=======
using './main.bicep'

param location = 'eastus'
param identityResourceGroupName = 'korenetprod'
param identityName = 'id-korenet-infrastructure-fastapi'
param aksOidcIssuerUrl = 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/'
param aiServicesAccountResourceId = '/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/AI/providers/Microsoft.CognitiveServices/accounts/KoreHubServices'
param kubernetesNamespaces = [
  'default'
  'korenet'
]
>>>>>>> origin/main
