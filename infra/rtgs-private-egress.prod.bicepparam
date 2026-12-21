using './rtgs-private-egress.bicep'

param location = 'eastus'
param clusterResourceGroupName = 'korenetprod'
param clusterName = 'akskoreneet'
param oidcIssuerUrl = 'https://eastus.oic.prod-aks.azure.com/c44685be-fd01-4433-a3b6-c46d3e11b82c/8bed9bfc-568e-4ab7-b0f1-566e87288a6d/'
param keyVaultName = 'koreconfigsa'
param workloadIdentityName = 'uami-rtgs-connector-korenet-prod'
param networkResourceGroupName = 'MC_korenetprod_akskoreneet_eastus'
param virtualNetworkName = 'aks-vnet-39606280'
param rtgsSubnetPrefix = '10.225.0.0/24'
param rtgsSubnetName = 'snet-aks-rtgs-egress'
param publicIpName = 'pip-aks-rtgs-egress'
param natGatewayName = 'nat-aks-rtgs-egress'
param nodePoolName = 'rtgsegress'
param nodeVmSize = 'Standard_D2s_v5'
param nodeCount = 2
param tags = {
  environment: 'production'
  workload: 'rtgs-connector'
  securityBoundary: 'private-rtgs-egress'
  managedBy: 'bicep'
}
