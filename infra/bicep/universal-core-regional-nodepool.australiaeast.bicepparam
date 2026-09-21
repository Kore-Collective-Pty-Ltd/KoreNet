using './universal-core-regional-nodepool.bicep'

param clusterName = 'akskoreneet-australiaeast'
param poolName = 'uvcore'
param vmSize = 'Standard_D4s_v5'
param nodeCount = 3
param maxCount = 6
