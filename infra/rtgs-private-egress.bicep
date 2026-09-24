targetScope = 'subscription'

@description('Azure region shared by the AKS cluster, VNet, public IP, and NAT Gateway.')
param location string

@description('Resource group containing the AKS cluster.')
param clusterResourceGroupName string

@description('Existing AKS cluster name.')
param clusterName string

@description('AKS OIDC issuer URL used for the RTGS ServiceAccount federation.')
param oidcIssuerUrl string

@description('Existing Key Vault containing the private RTGS peer secrets.')
param keyVaultName string

@description('Name of the dedicated RTGS user-assigned managed identity.')
param workloadIdentityName string = 'uami-rtgs-connector-korenet-prod'

@description('Resource group containing the existing AKS virtual network.')
param networkResourceGroupName string

@description('Existing AKS virtual network name.')
param virtualNetworkName string

@description('CIDR for the dedicated RTGS node subnet. It must not overlap existing VNet subnets.')
param rtgsSubnetPrefix string

@description('Name of the dedicated RTGS node subnet.')
param rtgsSubnetName string = 'snet-aks-rtgs-egress'

@description('Name of the dedicated RTGS static public IP.')
param publicIpName string = 'pip-aks-rtgs-egress'

@description('Name of the dedicated RTGS NAT Gateway.')
param natGatewayName string = 'nat-aks-rtgs-egress'

@description('Name of the tainted AKS user node pool. Maximum 12 lowercase alphanumeric characters.')
param nodePoolName string = 'rtgsegress'

@description('VM size for the dedicated RTGS node pool.')
param nodeVmSize string = 'Standard_D2s_v5'

@minValue(1)
@maxValue(10)
@description('Fixed node count for the dedicated RTGS node pool.')
param nodeCount int = 2

@description('Resource tags applied to dedicated RTGS egress resources.')
param tags object = {
  workload: 'rtgs-connector'
  securityBoundary: 'private-rtgs-egress'
  managedBy: 'bicep'
}

module network './modules/rtgs-private-network.bicep' = {
  name: 'rtgs-private-network'
  scope: resourceGroup(networkResourceGroupName)
  params: {
    location: location
    virtualNetworkName: virtualNetworkName
    rtgsSubnetPrefix: rtgsSubnetPrefix
    rtgsSubnetName: rtgsSubnetName
    publicIpName: publicIpName
    natGatewayName: natGatewayName
    tags: tags
  }
}

module identity './modules/rtgs-private-identity.bicep' = {
  name: 'rtgs-private-identity'
  scope: resourceGroup(clusterResourceGroupName)
  params: {
    location: location
    identityName: workloadIdentityName
    oidcIssuerUrl: oidcIssuerUrl
    keyVaultName: keyVaultName
  }
}

module nodePool './modules/rtgs-private-nodepool.bicep' = {
  name: 'rtgs-private-nodepool'
  scope: resourceGroup(clusterResourceGroupName)
  params: {
    clusterName: clusterName
    nodePoolName: nodePoolName
    nodeVmSize: nodeVmSize
    nodeCount: nodeCount
    subnetResourceId: network.outputs.subnetResourceId
  }
}

output rtgsOutboundPublicIpAddress string = network.outputs.publicIpAddress
output rtgsSubnetResourceId string = network.outputs.subnetResourceId
output rtgsNodePoolResourceId string = nodePool.outputs.nodePoolResourceId
output rtgsWorkloadIdentityClientId string = identity.outputs.clientId
output rtgsWorkloadIdentityPrincipalId string = identity.outputs.principalId
output rtgsKeyVaultRoleAssignmentId string = identity.outputs.keyVaultRoleAssignmentId
