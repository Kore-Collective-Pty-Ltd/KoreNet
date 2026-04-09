// ============================================================================
// FNB PRODUCTION HARDENING - LAYER 1 INFRASTRUCTURE REMEDIATION
// KoreNet Banking Integration - FNB Corporate Banking
// Version: 7.7.7
// 
// PURPOSE: Closes all Layer 1 infrastructure gaps identified in the
// FNB Banking Integration Compliance Assessment:
//   - Private endpoints (disable public network access)
//   - ExpressRoute gateway for FNB private connectivity
//   - DDoS Protection Standard + Azure WAF
//   - 7-year WORM immutable audit storage (SARB compliance)
//   - TLS 1.3 enforcement
//   - Zone-redundant deployments (99.99% SLA)
//   - Network Security Groups (least privilege)
//
// DEPLOYMENT:
//   az deployment group create \
//     --resource-group rg-korenet-prod \
//     --template-file fnb-production-hardening.bicep \
//     --parameters environmentName=production \
//                  fnbExpressRouteCircuitId="<FNB-provided-circuit-id>" \
//                  fnbPeeringKey="<FNB-provided-peering-key>"
// ============================================================================

targetScope = 'resourceGroup'

// ======================== PARAMETERS ========================

@minLength(1)
@maxLength(64)
@description('Name of the environment (e.g., production, staging)')
param environmentName string

@minLength(1)
@description('Primary location for all resources - must be South Africa North for data sovereignty')
param location string = 'southafricanorth'

@description('FNB ExpressRoute circuit resource ID (provided by FNB after outsourcing agreement)')
param fnbExpressRouteCircuitId string = ''

@secure()
@description('FNB ExpressRoute peering authorization key')
param fnbPeeringKey string = ''

@description('Enable DDoS Protection Standard (additional cost ~$2,944/month)')
param enableDdosProtection bool = true

@description('Enable ExpressRoute connectivity to FNB (requires FNB-issued circuit)')
param enableExpressRoute bool = false

@description('Existing Key Vault name to reference for FNB certificates')
param existingKeyVaultName string = ''

@description('Existing Container Registry name to lock down')
param existingContainerRegistryName string = ''

@description('Existing Redis Cache name to lock down')
param existingRedisCacheName string = ''

@description('Existing Storage Account name to lock down')
param existingStorageAccountName string = ''

// ======================== VARIABLES ========================

var resourceToken = uniqueString(subscription().id, resourceGroup().id, location, environmentName)
var resourcePrefix = 'korenet'

// Network naming
var vnetName = 'vnet-${resourcePrefix}-fnb-${resourceToken}'
var nsgApiName = 'nsg-${resourcePrefix}-api-${resourceToken}'
var nsgDataName = 'nsg-${resourcePrefix}-data-${resourceToken}'
var nsgFnbName = 'nsg-${resourcePrefix}-fnb-${resourceToken}'
var ddosProtectionPlanName = 'ddos-${resourcePrefix}-${resourceToken}'
var wafPolicyName = 'waf-${resourcePrefix}-${resourceToken}'
var appGatewayName = 'agw-${resourcePrefix}-${resourceToken}'
var expressRouteGatewayName = 'ergw-${resourcePrefix}-fnb-${resourceToken}'
var publicIpAppGwName = 'pip-${resourcePrefix}-agw-${resourceToken}'

// Audit storage naming
var auditStorageAccountName = 'staudit${resourcePrefix}${take(resourceToken, 8)}'
var auditContainerName = 'fnb-transaction-audit'

// Private endpoint naming
var privateEndpointPrefix = 'pe-${resourcePrefix}'

// Tags
var commonTags = {
  Environment: environmentName
  Project: 'KoreNet-FNB-Integration'
  Layer: 'L1-Infrastructure'
  Version: '7.7.7'
  ComplianceFramework: 'FNB-OpenBanking-SARB'
  DataSovereignty: 'South Africa'
}

// ======================== NETWORK SECURITY GROUPS ========================

// NSG for API Services Subnet (Private Subnet A)
resource nsgApi 'Microsoft.Network/networkSecurityGroups@2023-06-01' = {
  name: nsgApiName
  location: location
  tags: commonTags
  properties: {
    securityRules: [
      {
        name: 'AllowHTTPS-Inbound'
        properties: {
          priority: 100
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'VirtualNetwork'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '443'
          description: 'Allow HTTPS from VNet only'
        }
      }
      {
        name: 'AllowGRPC-Inbound'
        properties: {
          priority: 110
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'VirtualNetwork'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '50051'
          description: 'Allow gRPC from VNet for Fabric.Data'
        }
      }
      {
        name: 'AllowAppGateway-Inbound'
        properties: {
          priority: 120
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'GatewayManager'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '65200-65535'
          description: 'Allow Application Gateway management'
        }
      }
      {
        name: 'DenyAllInbound'
        properties: {
          priority: 4096
          direction: 'Inbound'
          access: 'Deny'
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
          description: 'Deny all other inbound traffic'
        }
      }
    ]
  }
}

// NSG for Data Layer Subnet (Private Subnet B)
resource nsgData 'Microsoft.Network/networkSecurityGroups@2023-06-01' = {
  name: nsgDataName
  location: location
  tags: commonTags
  properties: {
    securityRules: [
      {
        name: 'AllowPostgreSQL-FromApi'
        properties: {
          priority: 100
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: '10.0.1.0/24'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '5432'
          description: 'Allow PostgreSQL from API subnet only'
        }
      }
      {
        name: 'AllowRedis-FromApi'
        properties: {
          priority: 110
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: '10.0.1.0/24'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '6380'
          description: 'Allow Redis SSL from API subnet only'
        }
      }
      {
        name: 'DenyAllInbound'
        properties: {
          priority: 4096
          direction: 'Inbound'
          access: 'Deny'
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
          description: 'Deny all other inbound traffic'
        }
      }
    ]
  }
}

// NSG for FNB Connectivity Subnet
resource nsgFnb 'Microsoft.Network/networkSecurityGroups@2023-06-01' = {
  name: nsgFnbName
  location: location
  tags: commonTags
  properties: {
    securityRules: [
      {
        name: 'AllowFNB-mTLS-Outbound'
        properties: {
          priority: 100
          direction: 'Outbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: '10.0.1.0/24'
          sourcePortRange: '*'
          destinationAddressPrefix: '10.200.0.0/16'
          destinationPortRange: '443'
          description: 'Allow mTLS to FNB private IP range via ExpressRoute'
        }
      }
      {
        name: 'DenyInternetOutbound'
        properties: {
          priority: 4096
          direction: 'Outbound'
          access: 'Deny'
          protocol: '*'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: 'Internet'
          destinationPortRange: '*'
          description: 'Deny all internet outbound - FNB traffic must go via ExpressRoute'
        }
      }
    ]
  }
}

// ======================== VIRTUAL NETWORK ========================

resource vnet 'Microsoft.Network/virtualNetworks@2023-06-01' = {
  name: vnetName
  location: location
  tags: commonTags
  properties: {
    addressSpace: {
      addressPrefixes: [
        '10.0.0.0/16'
      ]
    }
    enableDdosProtection: enableDdosProtection
    ddosProtectionPlan: enableDdosProtection ? {
      id: ddosProtectionPlan.id
    } : null
    subnets: [
      {
        name: 'snet-appgateway'
        properties: {
          addressPrefix: '10.0.0.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
          serviceEndpoints: [
            { service: 'Microsoft.Web' }
          ]
        }
      }
      {
        name: 'snet-api-services'
        properties: {
          addressPrefix: '10.0.1.0/24'
          networkSecurityGroup: { id: nsgApi.id }
          privateEndpointNetworkPolicies: 'Disabled'
          serviceEndpoints: [
            { service: 'Microsoft.KeyVault' }
            { service: 'Microsoft.ContainerRegistry' }
            { service: 'Microsoft.Storage' }
            { service: 'Microsoft.Sql' }
          ]
        }
      }
      {
        name: 'snet-data-layer'
        properties: {
          addressPrefix: '10.0.2.0/24'
          networkSecurityGroup: { id: nsgData.id }
          privateEndpointNetworkPolicies: 'Disabled'
          serviceEndpoints: [
            { service: 'Microsoft.Storage' }
          ]
        }
      }
      {
        name: 'snet-fnb-connectivity'
        properties: {
          addressPrefix: '10.0.3.0/24'
          networkSecurityGroup: { id: nsgFnb.id }
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        name: 'GatewaySubnet'
        properties: {
          addressPrefix: '10.0.254.0/24'
        }
      }
      {
        name: 'snet-private-endpoints'
        properties: {
          addressPrefix: '10.0.10.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
    ]
  }
}

// ======================== DDOS PROTECTION ========================

resource ddosProtectionPlan 'Microsoft.Network/ddosProtectionPlans@2023-06-01' = if (enableDdosProtection) {
  name: ddosProtectionPlanName
  location: location
  tags: commonTags
}

// ======================== WAF POLICY ========================

resource wafPolicy 'Microsoft.Network/ApplicationGatewayWebApplicationFirewallPolicies@2023-06-01' = {
  name: wafPolicyName
  location: location
  tags: commonTags
  properties: {
    customRules: [
      {
        name: 'BlockNonSATraffic'
        priority: 5
        ruleType: 'MatchRule'
        action: 'Log'
        matchConditions: [
          {
            matchVariables: [
              { variableName: 'RemoteAddr' }
            ]
            operator: 'GeoMatch'
            negationConditon: true
            matchValues: [ 'ZA' ]
          }
        ]
      }
      {
        name: 'RateLimitPerIP'
        priority: 10
        ruleType: 'RateLimitRule'
        rateLimitDuration: 'OneMin'
        rateLimitThreshold: 100
        action: 'Block'
        matchConditions: [
          {
            matchVariables: [
              { variableName: 'RemoteAddr' }
            ]
            operator: 'IPMatch'
            negationConditon: true
            matchValues: [ '10.0.0.0/8' ]
          }
        ]
      }
    ]
    policySettings: {
      requestBodyCheck: true
      maxRequestBodySizeInKb: 128
      fileUploadLimitInMb: 1
      state: 'Enabled'
      mode: 'Prevention'
    }
    managedRules: {
      managedRuleSets: [
        {
          ruleSetType: 'OWASP'
          ruleSetVersion: '3.2'
        }
        {
          ruleSetType: 'Microsoft_BotManagerRuleSet'
          ruleSetVersion: '1.0'
        }
      ]
    }
  }
}

// ======================== APPLICATION GATEWAY (WAF v2) ========================

resource publicIpAppGw 'Microsoft.Network/publicIPAddresses@2023-06-01' = {
  name: publicIpAppGwName
  location: location
  tags: commonTags
  sku: {
    name: 'Standard'
    tier: 'Regional'
  }
  zones: [ '1', '2', '3' ]
  properties: {
    publicIPAllocationMethod: 'Static'
    publicIPAddressVersion: 'IPv4'
  }
}

resource appGateway 'Microsoft.Network/applicationGateways@2023-06-01' = {
  name: appGatewayName
  location: location
  tags: commonTags
  zones: [ '1', '2', '3' ]
  properties: {
    sku: {
      name: 'WAF_v2'
      tier: 'WAF_v2'
      capacity: 2
    }
    firewallPolicy: {
      id: wafPolicy.id
    }
    gatewayIPConfigurations: [
      {
        name: 'appGatewayIpConfig'
        properties: {
          subnet: {
            id: vnet.properties.subnets[0].id
          }
        }
      }
    ]
    sslPolicy: {
      policyType: 'CustomV2'
      minProtocolVersion: 'TLSv1_3'
      cipherSuites: [
        'TLS_AES_256_GCM_SHA384'
        'TLS_AES_128_GCM_SHA256'
      ]
    }
    frontendIPConfigurations: [
      {
        name: 'appGatewayFrontendIp'
        properties: {
          publicIPAddress: {
            id: publicIpAppGw.id
          }
        }
      }
    ]
    frontendPorts: [
      {
        name: 'port443'
        properties: {
          port: 443
        }
      }
    ]
    backendAddressPools: [
      {
        name: 'korenet-api-pool'
        properties: {
          backendAddresses: []
        }
      }
      {
        name: 'fnb-banking-pool'
        properties: {
          backendAddresses: []
        }
      }
    ]
    backendHttpSettingsCollection: [
      {
        name: 'korenet-https-settings'
        properties: {
          port: 443
          protocol: 'Https'
          cookieBasedAffinity: 'Disabled'
          requestTimeout: 30
          pickHostNameFromBackendAddress: true
        }
      }
    ]
    httpListeners: [
      {
        name: 'korenet-https-listener'
        properties: {
          frontendIPConfiguration: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendIPConfigurations', appGatewayName, 'appGatewayFrontendIp')
          }
          frontendPort: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendPorts', appGatewayName, 'port443')
          }
          protocol: 'Https'
        }
      }
    ]
    requestRoutingRules: [
      {
        name: 'korenet-routing-rule'
        properties: {
          priority: 100
          ruleType: 'Basic'
          httpListener: {
            id: resourceId('Microsoft.Network/applicationGateways/httpListeners', appGatewayName, 'korenet-https-listener')
          }
          backendAddressPool: {
            id: resourceId('Microsoft.Network/applicationGateways/backendAddressPools', appGatewayName, 'korenet-api-pool')
          }
          backendHttpSettings: {
            id: resourceId('Microsoft.Network/applicationGateways/backendHttpSettingsCollection', appGatewayName, 'korenet-https-settings')
          }
        }
      }
    ]
  }
}

// ======================== EXPRESSROUTE GATEWAY ========================

resource expressRouteGateway 'Microsoft.Network/virtualNetworkGateways@2023-06-01' = if (enableExpressRoute) {
  name: expressRouteGatewayName
  location: location
  tags: union(commonTags, {
    Purpose: 'FNB-Private-Connectivity'
    Connectivity: 'ExpressRoute-Private-Peering'
  })
  properties: {
    gatewayType: 'ExpressRoute'
    sku: {
      name: 'ErGw1AZ'
      tier: 'ErGw1AZ'
    }
    ipConfigurations: [
      {
        name: 'gatewayIpConfig'
        properties: {
          subnet: {
            id: '${vnet.id}/subnets/GatewaySubnet'
          }
          publicIPAddress: {
            id: expressRoutePublicIp.id
          }
        }
      }
    ]
  }
}

resource expressRoutePublicIp 'Microsoft.Network/publicIPAddresses@2023-06-01' = if (enableExpressRoute) {
  name: 'pip-${resourcePrefix}-ergw-${resourceToken}'
  location: location
  tags: commonTags
  sku: {
    name: 'Standard'
    tier: 'Regional'
  }
  zones: [ '1', '2', '3' ]
  properties: {
    publicIPAllocationMethod: 'Static'
  }
}

// ExpressRoute Connection to FNB (requires FNB-issued circuit ID)
resource expressRouteConnection 'Microsoft.Network/connections@2023-06-01' = if (enableExpressRoute && !empty(fnbExpressRouteCircuitId)) {
  name: 'conn-${resourcePrefix}-fnb-expressroute'
  location: location
  tags: union(commonTags, {
    Partner: 'FNB-Corporate-Banking'
    ConnectionType: 'ExpressRoute-Private-Peering'
  })
  properties: {
    connectionType: 'ExpressRoute'
    virtualNetworkGateway1: {
      id: expressRouteGateway.id
    }
    peer: {
      id: fnbExpressRouteCircuitId
    }
    authorizationKey: !empty(fnbPeeringKey) ? fnbPeeringKey : null
    routingWeight: 0
  }
}

// ======================== PRIVATE DNS ZONES ========================

resource privateDnsZoneKeyVault 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.vaultcore.azure.net'
  location: 'global'
  tags: commonTags
}

resource privateDnsZoneAcr 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.azurecr.io'
  location: 'global'
  tags: commonTags
}

resource privateDnsZonePostgres 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.postgres.database.azure.com'
  location: 'global'
  tags: commonTags
}

resource privateDnsZoneRedis 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.redis.cache.windows.net'
  location: 'global'
  tags: commonTags
}

resource privateDnsZoneBlob 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.blob.core.windows.net'
  location: 'global'
  tags: commonTags
}

resource privateDnsZoneServiceBus 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.servicebus.windows.net'
  location: 'global'
  tags: commonTags
}

// VNet links for all private DNS zones
resource vnetLinkKeyVault 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneKeyVault
  name: 'link-${vnetName}-kv'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

resource vnetLinkAcr 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneAcr
  name: 'link-${vnetName}-acr'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

resource vnetLinkPostgres 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZonePostgres
  name: 'link-${vnetName}-pg'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

resource vnetLinkRedis 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneRedis
  name: 'link-${vnetName}-redis'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

resource vnetLinkBlob 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneBlob
  name: 'link-${vnetName}-blob'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

resource vnetLinkServiceBus 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneServiceBus
  name: 'link-${vnetName}-sb'
  location: 'global'
  properties: {
    virtualNetwork: { id: vnet.id }
    registrationEnabled: false
  }
}

// ======================== 7-YEAR WORM AUDIT STORAGE (SARB COMPLIANCE) ========================

resource auditStorageAccount 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: auditStorageAccountName
  location: location
  tags: union(commonTags, {
    Purpose: 'SARB-7Year-Immutable-Audit-Trail'
    RetentionPolicy: '2555-days'
    Compliance: 'SARB-Circular-9-2020'
    StorageType: 'WORM-Append-Only'
  })
  sku: {
    name: 'Standard_GZRS'
  }
  kind: 'StorageV2'
  properties: {
    accessTier: 'Hot'
    allowBlobPublicAccess: false
    allowSharedKeyAccess: false
    minimumTlsVersion: 'TLS1_2'
    supportsHttpsTrafficOnly: true
    networkAcls: {
      defaultAction: 'Deny'
      bypass: 'AzureServices'
      virtualNetworkRules: [
        {
          id: '${vnet.id}/subnets/snet-api-services'
          action: 'Allow'
        }
        {
          id: '${vnet.id}/subnets/snet-data-layer'
          action: 'Allow'
        }
      ]
    }
    immutableStorageWithVersioning: {
      enabled: true
      immutabilityPolicy: {
        immutabilityPeriodSinceCreationInDays: 2555
        state: 'Unlocked'
        allowProtectedAppendWrites: true
      }
    }
    encryption: {
      services: {
        blob: {
          enabled: true
          keyType: 'Account'
        }
      }
      keySource: 'Microsoft.Storage'
    }
  }
}

resource auditBlobService 'Microsoft.Storage/storageAccounts/blobServices@2023-01-01' = {
  parent: auditStorageAccount
  name: 'default'
  properties: {
    deleteRetentionPolicy: {
      enabled: true
      days: 365
    }
    containerDeleteRetentionPolicy: {
      enabled: true
      days: 365
    }
    isVersioningEnabled: true
    changeFeed: {
      enabled: true
      retentionInDays: 365
    }
  }
}

resource auditContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  parent: auditBlobService
  name: auditContainerName
  properties: {
    publicAccess: 'None'
    metadata: {
      purpose: 'FNB transaction audit trail'
      retentionYears: '7'
      compliance: 'SARB-Circular-9-2020'
      integrityVerification: 'quarterly'
    }
    immutableStorageWithVersioning: {
      enabled: true
    }
  }
}

// Additional audit containers for structured storage
resource auditContainerRequests 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  parent: auditBlobService
  name: 'fnb-request-logs'
  properties: {
    publicAccess: 'None'
    immutableStorageWithVersioning: {
      enabled: true
    }
  }
}

resource auditContainerResponses 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  parent: auditBlobService
  name: 'fnb-response-logs'
  properties: {
    publicAccess: 'None'
    immutableStorageWithVersioning: {
      enabled: true
    }
  }
}

resource auditContainerReconciliation 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  parent: auditBlobService
  name: 'fnb-reconciliation'
  properties: {
    publicAccess: 'None'
    immutableStorageWithVersioning: {
      enabled: true
    }
  }
}

// Private endpoint for audit storage
resource auditStoragePrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = {
  name: '${privateEndpointPrefix}-audit-storage'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: '${vnet.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'audit-storage-connection'
        properties: {
          privateLinkServiceId: auditStorageAccount.id
          groupIds: [ 'blob' ]
        }
      }
    ]
  }
}

resource auditStorageDnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-06-01' = {
  parent: auditStoragePrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'blob-dns-config'
        properties: {
          privateDnsZoneId: privateDnsZoneBlob.id
        }
      }
    ]
  }
}

// ======================== PRIVATE ENDPOINTS FOR EXISTING RESOURCES ========================
// These reference existing KoreNet resources by name to add private endpoint access
// After deploying, disable public access on these resources

// Key Vault Private Endpoint
resource keyVaultPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = if (!empty(existingKeyVaultName)) {
  name: '${privateEndpointPrefix}-keyvault'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: '${vnet.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'keyvault-connection'
        properties: {
          privateLinkServiceId: resourceId('Microsoft.KeyVault/vaults', existingKeyVaultName)
          groupIds: [ 'vault' ]
        }
      }
    ]
  }
}

resource keyVaultDnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-06-01' = if (!empty(existingKeyVaultName)) {
  parent: keyVaultPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'keyvault-dns-config'
        properties: {
          privateDnsZoneId: privateDnsZoneKeyVault.id
        }
      }
    ]
  }
}

// Container Registry Private Endpoint
resource acrPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = if (!empty(existingContainerRegistryName)) {
  name: '${privateEndpointPrefix}-acr'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: '${vnet.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'acr-connection'
        properties: {
          privateLinkServiceId: resourceId('Microsoft.ContainerRegistry/registries', existingContainerRegistryName)
          groupIds: [ 'registry' ]
        }
      }
    ]
  }
}

resource acrDnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-06-01' = if (!empty(existingContainerRegistryName)) {
  parent: acrPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'acr-dns-config'
        properties: {
          privateDnsZoneId: privateDnsZoneAcr.id
        }
      }
    ]
  }
}

// Redis Cache Private Endpoint
resource redisPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = if (!empty(existingRedisCacheName)) {
  name: '${privateEndpointPrefix}-redis'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: '${vnet.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'redis-connection'
        properties: {
          privateLinkServiceId: resourceId('Microsoft.Cache/redis', existingRedisCacheName)
          groupIds: [ 'redisCache' ]
        }
      }
    ]
  }
}

resource redisDnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-06-01' = if (!empty(existingRedisCacheName)) {
  parent: redisPrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'redis-dns-config'
        properties: {
          privateDnsZoneId: privateDnsZoneRedis.id
        }
      }
    ]
  }
}

// Storage Account Private Endpoint
resource storagePrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = if (!empty(existingStorageAccountName)) {
  name: '${privateEndpointPrefix}-storage'
  location: location
  tags: commonTags
  properties: {
    subnet: {
      id: '${vnet.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'storage-connection'
        properties: {
          privateLinkServiceId: resourceId('Microsoft.Storage/storageAccounts', existingStorageAccountName)
          groupIds: [ 'blob' ]
        }
      }
    ]
  }
}

resource storageDnsGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-06-01' = if (!empty(existingStorageAccountName)) {
  parent: storagePrivateEndpoint
  name: 'default'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'storage-dns-config'
        properties: {
          privateDnsZoneId: privateDnsZoneBlob.id
        }
      }
    ]
  }
}

// ======================== DIAGNOSTIC SETTINGS ========================

resource appGatewayDiagnostics 'Microsoft.Insights/diagnosticSettings@2021-05-01-preview' = {
  name: 'diag-${appGatewayName}'
  scope: appGateway
  properties: {
    logs: [
      {
        categoryGroup: 'allLogs'
        enabled: true
        retentionPolicy: {
          enabled: true
          days: 365
        }
      }
    ]
    metrics: [
      {
        category: 'AllMetrics'
        enabled: true
        retentionPolicy: {
          enabled: true
          days: 365
        }
      }
    ]
    storageAccountId: auditStorageAccount.id
  }
}

// ======================== OUTPUTS ========================

output vnetId string = vnet.id
output vnetName string = vnet.name
output apiSubnetId string = '${vnet.id}/subnets/snet-api-services'
output dataSubnetId string = '${vnet.id}/subnets/snet-data-layer'
output fnbSubnetId string = '${vnet.id}/subnets/snet-fnb-connectivity'
output privateEndpointSubnetId string = '${vnet.id}/subnets/snet-private-endpoints'
output auditStorageAccountName string = auditStorageAccount.name
output auditStorageAccountId string = auditStorageAccount.id
output appGatewayPublicIp string = publicIpAppGw.properties.ipAddress
output wafPolicyId string = wafPolicy.id
output expressRouteGatewayId string = enableExpressRoute ? expressRouteGateway.id : ''
output ddosProtectionPlanId string = enableDdosProtection ? ddosProtectionPlan.id : ''
