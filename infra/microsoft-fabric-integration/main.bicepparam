using './main.bicep'

param location = 'eastus'
param identityName = 'uami-microsoftfabric-integration-korenet-prod'
param oidcIssuer = 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/'
param serviceAccountNamespace = 'default'
param serviceAccountName = 'microsoftfabric-integration-sa'
