using './main.bicep'

param location = 'southafricanorth'
param aksClusterName = 'akskoreneet'
param acrName = 'korenetsacr'
param serviceBusNamespaceName = 'korenet-servicebus-premium'
// Supply the real Key Vault name at deploy time (no default — fail closed).
param keyVaultName = 'korenet-kv'
param k8sNamespace = 'default'
param k8sServiceAccount = 'omega10-sie'
