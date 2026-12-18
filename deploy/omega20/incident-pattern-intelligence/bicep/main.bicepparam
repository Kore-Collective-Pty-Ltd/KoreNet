using './main.bicep'

param location = 'southafricanorth'
param aksClusterName = 'akskoreneet'
param acrName = 'korenetsacr'
param serviceBusNamespaceName = 'korenet-servicebus-premium'
param keyVaultName = 'korenet-kv'
param k8sNamespace = 'default'
param k8sServiceAccount = 'omega20-ipi'
param tags = {
  platform: 'korenet-omega20'
  component: 'incident-pattern-intelligence'
  tier: 'intelligence'
  managedBy: 'bicep'
}
