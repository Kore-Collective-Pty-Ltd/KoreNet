targetScope = 'resourceGroup'

@description('Existing AKS cluster requiring dedicated universal-core capacity.')
param clusterName string

@description('Dedicated user node pool name.')
param poolName string = 'uvcore'

@description('VM size for the dedicated universal-core pool.')
param vmSize string = 'Standard_D4s_v5'

@minValue(1)
@description('Initial and minimum node count.')
param nodeCount int = 3

@minValue(1)
@description('Maximum autoscale node count.')
param maxCount int = 6

resource cluster 'Microsoft.ContainerService/managedClusters@2024-05-01' existing = {
  name: clusterName
}

resource pool 'Microsoft.ContainerService/managedClusters/agentPools@2024-05-01' = {
  parent: cluster
  name: poolName
  properties: {
    count: nodeCount
    vmSize: vmSize
    osType: 'Linux'
    osSKU: 'Ubuntu'
    mode: 'User'
    type: 'VirtualMachineScaleSets'
    enableAutoScaling: true
    minCount: nodeCount
    maxCount: maxCount
    nodeLabels: {
      'korenet.cloud/workload': 'universal-core'
    }
    nodeTaints: [
      'korenet.cloud/workload=universal-core:NoSchedule'
    ]
    tags: {
      'korenet.cloud/component': 'universal-core-regional'
      'korenet.cloud/governance': 'pnr-runbook-gated'
    }
  }
}

output nodePool object = {
  clusterName: cluster.name
  poolName: pool.name
  resourceId: pool.id
  initialCount: nodeCount
  maximumCount: maxCount
}
