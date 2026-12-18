// KoreNet Sovereign Cloud — AKS cluster (Workload Identity, OIDC, Azure RBAC).
@description('Region for the cluster.')
param location string
@description('Cluster name.')
param clusterName string
@description('DNS prefix.')
param dnsPrefix string
@description('Environment tag.')
param environment string
@description('Log Analytics workspace id for Container Insights.')
param logAnalyticsWorkspaceId string
@description('System node pool VM size.')
param systemNodeVmSize string = 'Standard_D4s_v5'
@description('User node pool VM size.')
param userNodeVmSize string = 'Standard_D4s_v5'
@description('User node pool autoscale min/max.')
param userNodeMin int = 2
param userNodeMax int = 10

resource aks 'Microsoft.ContainerService/managedClusters@2024-02-01' = {
  name: clusterName
  location: location
  tags: { environment: environment, platform: 'korenet-sovereign' }
  identity: { type: 'SystemAssigned' }
  properties: {
    dnsPrefix: dnsPrefix
    enableRBAC: true
    disableLocalAccounts: true // Entra-integrated only — no local kubeconfig admin
    oidcIssuerProfile: { enabled: true }
    securityProfile: { workloadIdentity: { enabled: true } }
    aadProfile: { managed: true, enableAzureRBAC: true }
    autoUpgradeProfile: { upgradeChannel: 'stable' }
    addonProfiles: {
      omsagent: {
        enabled: true
        config: { logAnalyticsWorkspaceResourceID: logAnalyticsWorkspaceId }
      }
      azurepolicy: { enabled: true }
    }
    networkProfile: {
      networkPlugin: 'azure'
      networkPolicy: 'cilium'
      networkPluginMode: 'overlay'
      loadBalancerSku: 'standard'
    }
    agentPoolProfiles: [
      {
        name: 'system'
        mode: 'System'
        count: 3
        vmSize: systemNodeVmSize
        osType: 'Linux'
        osSKU: 'AzureLinux'
        availabilityZones: ['1', '2', '3']
        nodeTaints: ['CriticalAddonsOnly=true:NoSchedule'] // reserve system pool
        type: 'VirtualMachineScaleSets'
      }
      {
        name: 'user'
        mode: 'User'
        vmSize: userNodeVmSize
        osType: 'Linux'
        osSKU: 'AzureLinux'
        availabilityZones: ['1', '2', '3']
        enableAutoScaling: true
        minCount: userNodeMin
        maxCount: userNodeMax
        type: 'VirtualMachineScaleSets'
      }
    ]
  }
}

output clusterId string = aks.id
output oidcIssuerUrl string = aks.properties.oidcIssuerProfile.issuerURL
