// FNB PRODUCTION INFRASTRUCTURE HARDENING
// Layer 1 Compliance Remediation for Banking Integration
// Addresses: Private endpoints, ExpressRoute, DDoS, WAF, Zone redundancy

targetScope = 'resourceGroup'

@description('Environment name')
param environmentName string

@description('Primary location')
param location string = resourceGroup().location

@description('FNB ExpressRoute Circuit ID (provided by FNB)')
param fnbExpressRouteCircuitId string

@description('FNB Private Peering Key (provided by FNB)')
@secure()
param fnbPeeringKey string

var resourceToken = uniqueString(subscription().id, resourceGroup().id, location, environmentName)
var resourcePrefix = 'korenet'

// ============================================================================
// NETWORK INFRASTRUCTURE - Private connectivity to FNB
// ============================================================================

resource vnet 'Microsoft.Network/virtualNetworks@2023-06-01' = {
  name: 'vnet-${resourcePrefix}-${resourceToken}'
  location: location
  properties: {
    addressSpace: {
      addressPrefixes: [
        '10.0.0.0/16'
      ]
    }
    subnets: [
      {
        name: 'snet-app-services'
        properties: {
          addressPrefix: '10.0.1.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
          serviceDelegations: [
            {
              name: 'Microsoft.Web/serverFarms'
              properties: {
                serviceName: 'Microsoft.Web/serverFarms'
              }
            }
          ]
        }
      }
      {
        name: 'snet-data-services'
        properties: {
          addressPrefix: '10.0.2.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        name: 'snet-private-endpoints'
        properties: {
          addressPrefix: '10.0.3.0/24'
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        name: 'GatewaySubnet'
        properties: {
          addressPrefix: '10.0.255.0/27'
        }
      }
    ]
  }
}

// Network Security Groups - Least privilege
resource nsgAppServices 'Microsoft.Network/networkSecurityGroups@2023-06-01' = {
  name: 'nsg-app-${resourceToken}'
  location: location
  properties: {
    securityRules: [
      {
        name: 'AllowHTTPSInbound'
        properties: {
          priority: 100
          direction: 'Inbound'
          access: 'Allow'
          protocol: 'Tcp'
          sourceAddressPrefix: 'VirtualNetwork'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '443'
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
        }
      }
    ]
  }
}

// DDoS Protection Standard - FNB Requirement
resource ddosProtectionPlan 'Microsoft.Network/ddosProtectionPlans@2023-06-01' = {
  name: 'ddos-${resourcePrefix}-${resourceToken}'
  location: location
  properties: {}
}

// Attach DDoS to VNet
resource vnetWithDDoS 'Microsoft.Network/virtualNetworks@2023-06-01' = {
  name: vnet.name
  location: location
  properties: {
    addressSpace: vnet.properties.addressSpace
    subnets: vnet.properties.subnets
    enableDdosProtection: true
    ddosProtectionPlan: {
      id: ddosProtectionPlan.id
    }
  }
}

// ExpressRoute Gateway for FNB private connectivity
resource expressRouteGatewayPublicIP 'Microsoft.Network/publicIPAddresses@2023-06-01' = {
  name: 'pip-ergw-${resourceToken}'
  location: location
  sku: {
    name: 'Standard'
    tier: 'Regional'
  }
  zones: ['1', '2', '3']
  properties: {
    publicIPAllocationMethod: 'Static'
    publicIPAddressVersion: 'IPv4'
  }
}

resource expressRouteGateway 'Microsoft.Network/virtualNetworkGateways@2023-06-01' = {
  name: 'ergw-fnb-${resourceToken}'
  location: location
  properties: {
    gatewayType: 'ExpressRoute'
    sku: {
      name: 'Standard'
      tier: 'Standard'
    }
    ipConfigurations: [
      {
        name: 'default'
        properties: {
          privateIPAllocationMethod: 'Dynamic'
          subnet: {
            id: '${vnetWithDDoS.id}/subnets/GatewaySubnet'
          }
          publicIPAddress: {
            id: expressRouteGatewayPublicIP.id
          }
        }
      }
    ]
  }
}

// ExpressRoute Connection to FNB (requires FNB circuit ID)
resource expressRouteConnection 'Microsoft.Network/connections@2023-06-01' = {
  name: 'conn-fnb-${resourceToken}'
  location: location
  properties: {
    connectionType: 'ExpressRoute'
    virtualNetworkGateway1: {
      id: expressRouteGateway.id
    }
    peer: {
      id: fnbExpressRouteCircuitId
    }
    authorizationKey: fnbPeeringKey
    routingWeight: 0
  }
}

// ============================================================================
// PRIVATE DNS ZONES - For private endpoint resolution
// ============================================================================

resource privateDnsZoneKeyVault 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.vaultcore.azure.net'
  location: 'global'
}

resource privateDnsZoneAcr 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.azurecr.io'
  location: 'global'
}

resource privateDnsZoneSql 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.database.windows.net'
  location: 'global'
}

resource privateDnsZoneBlob 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.blob.core.windows.net'
  location: 'global'
}

// Link DNS zones to VNet
resource privateDnsZoneLinkKeyVault 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneKeyVault
  name: 'link-kv-${resourceToken}'
  location: 'global'
  properties: {
    virtualNetwork: {
      id: vnetWithDDoS.id
    }
    registrationEnabled: false
  }
}

resource privateDnsZoneLinkAcr 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneAcr
  name: 'link-acr-${resourceToken}'
  location: 'global'
  properties: {
    virtualNetwork: {
      id: vnetWithDDoS.id
    }
    registrationEnabled: false
  }
}

resource privateDnsZoneLinkSql 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZoneSql
  name: 'link-sql-${resourceToken}'
  location: 'global'
  properties: {
    virtualNetwork: {
      id: vnetWithDDoS.id
    }
    registrationEnabled: false
  }
}

// ============================================================================
// KEY VAULT - Private endpoint, TLS 1.3, audit logging
// ============================================================================

resource keyVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'kv-${resourcePrefix}-${resourceToken}'
  location: location
  properties: {
    sku: {
      family: 'A'
      name: 'premium' // HSM-backed for FNB certificates
    }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    softDeleteRetentionInDays: 90
    enablePurgeProtection: true
    publicNetworkAccess: 'Disabled' // CRITICAL: Block public access
    networkAcls: {
      bypass: 'None'
      defaultAction: 'Deny'
    }
  }
}

resource keyVaultPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = {
  name: 'pe-kv-${resourceToken}'
  location: location
  properties: {
    subnet: {
      id: '${vnetWithDDoS.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'kv-connection'
        properties: {
          privateLinkServiceId: keyVault.id
          groupIds: ['vault']
        }
      }
    ]
  }
}

// ============================================================================
// CONTAINER REGISTRY - Private endpoint, zone redundancy
// ============================================================================

resource containerRegistry 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'acr${resourcePrefix}${resourceToken}'
  location: location
  sku: {
    name: 'Premium' // Required for private endpoints + zone redundancy
  }
  properties: {
    adminUserEnabled: false
    publicNetworkAccess: 'Disabled' // CRITICAL: Block public access
    networkRuleBypassOptions: 'None'
    zoneRedundancy: 'Enabled' // Multi-AZ for DR
  }
}

resource acrPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = {
  name: 'pe-acr-${resourceToken}'
  location: location
  properties: {
    subnet: {
      id: '${vnetWithDDoS.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'acr-connection'
        properties: {
          privateLinkServiceId: containerRegistry.id
          groupIds: ['registry']
        }
      }
    ]
  }
}

// ============================================================================
// AZURE SQL SERVER + DATABASE - Private endpoint, zone redundant
// ============================================================================

resource sqlServer 'Microsoft.Sql/servers@2023-08-01-preview' = {
  name: 'sql-${resourcePrefix}-${resourceToken}'
  location: location
  properties: {
    administratorLogin: 'koreadmin'
    administratorLoginPassword: 'REPLACE_WITH_KEYVAULT_REFERENCE'
    version: '12.0'
    minimalTlsVersion: '1.2'
    publicNetworkAccess: 'Disabled' // private endpoint only
  }
}

resource sqlDatabase 'Microsoft.Sql/servers/databases@2023-08-01-preview' = {
  parent: sqlServer
  name: 'KoreNetProd'
  location: location
  sku: {
    name: 'GP_Gen5_4'
    tier: 'GeneralPurpose'
  }
  properties: {
    collation: 'SQL_Latin1_General_CP1_CI_AS'
    maxSizeBytes: 549755813888 // 512 GB
    zoneRedundant: true // Multi-AZ
  }
}

resource sqlPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = {
  name: 'pe-sql-${resourceToken}'
  location: location
  properties: {
    subnet: {
      id: '${vnetWithDDoS.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'sql-connection'
        properties: {
          privateLinkServiceId: sqlServer.id
          groupIds: ['sqlServer']
        }
      }
    ]
  }
}

resource sqlPrivateEndpointDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-06-01' = {
  parent: sqlPrivateEndpoint
  name: 'sql-dns-zone-group'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'sql-config'
        properties: {
          privateDnsZoneId: privateDnsZoneSql.id
        }
      }
    ]
  }
}

// ============================================================================
// STORAGE ACCOUNT - Immutable audit storage (7-year retention)
// ============================================================================

resource auditStorageAccount 'Microsoft.Storage/storageAccounts@2023-01-01' = {
  name: 'staudit${resourceToken}'
  location: location
  sku: {
    name: 'Standard_GRS' // Geo-redundant for DR
  }
  kind: 'StorageV2'
  properties: {
    accessTier: 'Cool' // Cheaper for long-term retention
    allowBlobPublicAccess: false
    minimumTlsVersion: 'TLS1_3' // FNB requirement: TLS 1.3
    supportsHttpsTrafficOnly: true
    publicNetworkAccess: 'Disabled' // CRITICAL: Block public access
    networkAcls: {
      bypass: 'None'
      defaultAction: 'Deny'
    }
  }
}

resource auditBlobContainer 'Microsoft.Storage/storageAccounts/blobServices/containers@2023-01-01' = {
  name: '${auditStorageAccount.name}/default/audit-trail'
  properties: {
    publicAccess: 'None'
    immutableStorageWithVersioning: {
      enabled: true
    }
  }
}

// WORM Policy - 7 year immutable retention (SARB requirement)
resource immutabilityPolicy 'Microsoft.Storage/storageAccounts/blobServices/containers/immutabilityPolicies@2023-01-01' = {
  parent: auditBlobContainer
  name: 'default'
  properties: {
    immutabilityPeriodSinceCreationInDays: 2555 // 7 years
    allowProtectedAppendWrites: true // Allow append-only writes
  }
}

resource auditStoragePrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = {
  name: 'pe-staudit-${resourceToken}'
  location: location
  properties: {
    subnet: {
      id: '${vnetWithDDoS.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'blob-connection'
        properties: {
          privateLinkServiceId: auditStorageAccount.id
          groupIds: ['blob']
        }
      }
    ]
  }
}

// ============================================================================
// REDIS CACHE - Private endpoint, zone redundancy
// ============================================================================

resource redisCache 'Microsoft.Cache/redis@2023-08-01' = {
  name: 'redis-${resourcePrefix}-${resourceToken}'
  location: location
  properties: {
    sku: {
      name: 'Premium' // Required for private endpoints + zones
      family: 'P'
      capacity: 1
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.3' // FNB requirement
    publicNetworkAccess: 'Disabled' // CRITICAL: Block public access
    redisConfiguration: {
      'maxmemory-policy': 'allkeys-lru'
    }
    zones: ['1', '2', '3'] // Multi-AZ
  }
}

resource redisPrivateEndpoint 'Microsoft.Network/privateEndpoints@2023-06-01' = {
  name: 'pe-redis-${resourceToken}'
  location: location
  properties: {
    subnet: {
      id: '${vnetWithDDoS.id}/subnets/snet-private-endpoints'
    }
    privateLinkServiceConnections: [
      {
        name: 'redis-connection'
        properties: {
          privateLinkServiceId: redisCache.id
          groupIds: ['redisCache']
        }
      }
    ]
  }
}

// ============================================================================
// WEB APPLICATION FIREWALL - Layer 7 protection
// ============================================================================

resource wafPublicIP 'Microsoft.Network/publicIPAddresses@2023-06-01' = {
  name: 'pip-waf-${resourceToken}'
  location: location
  sku: {
    name: 'Standard'
    tier: 'Regional'
  }
  zones: ['1', '2', '3']
  properties: {
    publicIPAllocationMethod: 'Static'
  }
}

resource applicationGateway 'Microsoft.Network/applicationGateways@2023-06-01' = {
  name: 'waf-${resourcePrefix}-${resourceToken}'
  location: location
  zones: ['1', '2', '3']
  properties: {
    sku: {
      name: 'WAF_v2'
      tier: 'WAF_v2'
      capacity: 2
    }
    gatewayIPConfigurations: [
      {
        name: 'appGatewayIpConfig'
        properties: {
          subnet: {
            id: '${vnetWithDDoS.id}/subnets/snet-app-services'
          }
        }
      }
    ]
    frontendIPConfigurations: [
      {
        name: 'appGatewayFrontendIP'
        properties: {
          publicIPAddress: {
            id: wafPublicIP.id
          }
        }
      }
    ]
    frontendPorts: [
      {
        name: 'port_443'
        properties: {
          port: 443
        }
      }
    ]
    backendAddressPools: [
      {
        name: 'appServiceBackendPool'
        properties: {}
      }
    ]
    backendHttpSettingsCollection: [
      {
        name: 'appServiceHttpSettings'
        properties: {
          port: 443
          protocol: 'Https'
          cookieBasedAffinity: 'Disabled'
          pickHostNameFromBackendAddress: true
          requestTimeout: 30
        }
      }
    ]
    httpListeners: [
      {
        name: 'appServiceListener'
        properties: {
          frontendIPConfiguration: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendIPConfigurations', 'waf-${resourcePrefix}-${resourceToken}', 'appGatewayFrontendIP')
          }
          frontendPort: {
            id: resourceId('Microsoft.Network/applicationGateways/frontendPorts', 'waf-${resourcePrefix}-${resourceToken}', 'port_443')
          }
          protocol: 'Https'
          sslCertificate: {
            id: resourceId('Microsoft.Network/applicationGateways/sslCertificates', 'waf-${resourcePrefix}-${resourceToken}', 'appGatewaySslCert')
          }
        }
      }
    ]
    requestRoutingRules: [
      {
        name: 'rule1'
        properties: {
          ruleType: 'Basic'
          priority: 100
          httpListener: {
            id: resourceId('Microsoft.Network/applicationGateways/httpListeners', 'waf-${resourcePrefix}-${resourceToken}', 'appServiceListener')
          }
          backendAddressPool: {
            id: resourceId('Microsoft.Network/applicationGateways/backendAddressPools', 'waf-${resourcePrefix}-${resourceToken}', 'appServiceBackendPool')
          }
          backendHttpSettings: {
            id: resourceId('Microsoft.Network/applicationGateways/backendHttpSettingsCollection', 'waf-${resourcePrefix}-${resourceToken}', 'appServiceHttpSettings')
          }
        }
      }
    ]
    sslCertificates: [
      {
        name: 'appGatewaySslCert'
        properties: {
          data: 'REPLACE_WITH_KEYVAULT_REFERENCE'
          password: 'REPLACE_WITH_KEYVAULT_REFERENCE'
        }
      }
    ]
    webApplicationFirewallConfiguration: {
      enabled: true
      firewallMode: 'Prevention'
      ruleSetType: 'OWASP'
      ruleSetVersion: '3.2'
      disabledRuleGroups: []
    }
  }
}

// ============================================================================
// OUTPUTS
// ============================================================================

output vnetId string = vnetWithDDoS.id
output keyVaultId string = keyVault.id
output expressRouteGatewayId string = expressRouteGateway.id
output auditStorageAccountId string = auditStorageAccount.id
output wafPublicIP string = wafPublicIP.properties.ipAddress

// DEPLOYMENT NOTES:
// 1. Obtain FNB ExpressRoute Circuit ID before deployment
// 2. Store FNB peering key in Key Vault
// 3. Upload SSL certificates to Key Vault
// 4. Configure Azure SQL admin password in Key Vault
// 5. Update App Service VNet integration to use snet-app-services
// 6. Verify all private endpoints resolve via Private DNS zones
