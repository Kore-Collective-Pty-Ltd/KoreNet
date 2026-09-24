targetScope = 'resourceGroup'

@description('Existing AKS cluster name.')
param clusterName string

@description('Name of the dedicated RTGS user node pool.')
param nodePoolName string

@description('VM size for the dedicated RTGS node pool.')
param nodeVmSize string

@description('Fixed node count for the dedicated RTGS node pool.')
param nodeCount int

@description('Resource ID of the dedicated RTGS subnet with its NAT Gateway attached.')
param subnetResourceId string

resource cluster 'Microsoft.ContainerService/managedClusters@2024-02-01' existing = {
  name: clusterName
}

resource rtgsNodePool 'Microsoft.ContainerService/managedClusters/agentPools@2024-02-01' = {
  parent: cluster
  name: nodePoolName
  properties: {
    count: nodeCount
    vmSize: nodeVmSize
    osType: 'Linux'
    osSKU: 'Ubuntu'
    mode: 'User'
    type: 'VirtualMachineScaleSets'
    vnetSubnetID: subnetResourceId
    enableNodePublicIP: false
    nodeLabels: {
      'korenet.io/egress': 'rtgs'
    }
    nodeTaints: [
      'korenet.io/egress=rtgs:NoSchedule'
    ]
    upgradeSettings: {
      maxSurge: '1'
      drainTimeoutInMinutes: 30
      nodeSoakDurationInMinutes: 5
    }
  }
}

output nodePoolResourceId string = rtgsNodePool.id
