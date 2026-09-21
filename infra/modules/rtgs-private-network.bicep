targetScope = 'resourceGroup'

@description('Azure region for the RTGS egress resources.')
param location string

@description('Existing AKS virtual network name.')
param virtualNetworkName string

@description('CIDR for the dedicated RTGS node subnet.')
param rtgsSubnetPrefix string

@description('Name of the dedicated RTGS node subnet.')
param rtgsSubnetName string

@description('Name of the dedicated RTGS static public IP.')
param publicIpName string

@description('Name of the dedicated RTGS NAT Gateway.')
param natGatewayName string

@description('Resource tags applied to dedicated RTGS egress resources.')
param tags object

resource virtualNetwork 'Microsoft.Network/virtualNetworks@2024-05-01' existing = {
  name: virtualNetworkName
}

resource rtgsPublicIp 'Microsoft.Network/publicIPAddresses@2024-05-01' = {
  name: publicIpName
  location: location
  sku: {
    name: 'Standard'
    tier: 'Regional'
  }
  properties: {
    publicIPAddressVersion: 'IPv4'
    publicIPAllocationMethod: 'Static'
    idleTimeoutInMinutes: 30
  }
  tags: tags
}

resource rtgsNatGateway 'Microsoft.Network/natGateways@2024-05-01' = {
  name: natGatewayName
  location: location
  sku: {
    name: 'Standard'
  }
  properties: {
    idleTimeoutInMinutes: 30
    publicIpAddresses: [
      {
        id: rtgsPublicIp.id
      }
    ]
  }
  tags: tags
}

resource rtgsSubnet 'Microsoft.Network/virtualNetworks/subnets@2024-05-01' = {
  parent: virtualNetwork
  name: rtgsSubnetName
  properties: {
    addressPrefix: rtgsSubnetPrefix
    defaultOutboundAccess: false
    natGateway: {
      id: rtgsNatGateway.id
    }
  }
}

output publicIpAddress string = rtgsPublicIp.properties.ipAddress
output subnetResourceId string = rtgsSubnet.id
