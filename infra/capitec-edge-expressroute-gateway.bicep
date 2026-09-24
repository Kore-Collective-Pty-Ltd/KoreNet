// Capitec edge ExpressRoute gateway - PREPARED, NOT DEPLOYED.
//
// Capitec is the only bank edge with a vnet, key vault, credentials and a
// connector but no gateway. This closes that gap when it is wanted.
//
// Deliberately NOT deployed yet: an ExpressRoute gateway with no circuit bills
// monthly and carries no traffic. Five such gateways already run in this estate
// against zero circuits. Deploy this once Capitec confirms either a circuit
// authorization key or a peering location - see the two-question onboarding
// request in docs/bank-onboarding.
//
// Creating this gateway does NOT create connectivity. A circuit and a
// connection are separate, and the connection is intentionally absent here.
//
// BEFORE DEPLOYING, resolve one ownership question. The existing Capitec edge
// resources are tagged ManagedBy=Terraform, but no Terraform in this repository
// declares vnet-korenet-edge-capitec - Infrastructure/edge-nodes/terraform only
// declares vnet-korenet-edge-postgres-sa, a different vnet in a different group.
// The managing state therefore lives elsewhere. That matters because
// GatewaySubnet is a CHILD of that vnet: if the out-of-repo Terraform declares
// the vnet with inline subnet blocks, it is authoritative for the subnet list
// and a later apply would delete this subnet and orphan the gateway. If it uses
// discrete azurerm_subnet resources, it will not. Confirm which, and prefer
// adding GatewaySubnet to that Terraform if it is inline.

targetScope = 'resourceGroup'

@description('Location of the existing Capitec edge network.')
param location string = 'southafricanorth'

@description('Existing Capitec edge virtual network. Must already exist.')
param vnetName string = 'vnet-korenet-edge-capitec'

@description('Gateway name, matching the gw-edge-<bank> convention.')
param gatewayName string = 'gw-edge-capitec'

@description('GatewaySubnet prefix. Third /24 of the vnet, matching the other bank edges.')
param gatewaySubnetPrefix string = '10.100.18.0/24'

@description('SKU. ErGw2AZ matches the five gateways already deployed.')
@allowed([
  'ErGw1AZ'
  'ErGw2AZ'
  'ErGw3AZ'
])
param gatewaySku string = 'ErGw2AZ'

// Referenced, never redeclared: redeclaring the vnet with a subnets array would
// remove snet-edge-compute and snet-edge-data.
resource vnet 'Microsoft.Network/virtualNetworks@2023-06-01' existing = {
  name: vnetName
}

resource gatewaySubnet 'Microsoft.Network/virtualNetworks/subnets@2023-06-01' = {
  parent: vnet
  name: 'GatewaySubnet'
  properties: {
    addressPrefix: gatewaySubnetPrefix
  }
}

// No public IP: the five existing bank edge gateways have none, and an
// ExpressRoute gateway does not require one.
resource gateway 'Microsoft.Network/virtualNetworkGateways@2023-06-01' = {
  name: gatewayName
  location: location
  properties: {
    gatewayType: 'ExpressRoute'
    vpnType: 'RouteBased'
    activeActive: false
    enableBgp: false
    sku: {
      name: gatewaySku
      tier: gatewaySku
    }
    ipConfigurations: [
      {
        name: 'default'
        properties: {
          privateIPAllocationMethod: 'Dynamic'
          subnet: {
            id: gatewaySubnet.id
          }
        }
      }
    ]
  }
}

output gatewayId string = gateway.id
output gatewayName string = gateway.name

// Next step, once Capitec answers, is ONE of:
//   a) they issue an authorization key for their circuit ->
//      Microsoft.Network/connections with connectionType 'ExpressRoute',
//      peer.id = their circuit resource id, authorizationKey = their key
//      (the shape already used by infra/fnb-production-hardening.bicep)
//   b) we order our own circuit at their peering location and carrier
// Neither is included here: both are commercial commitments.
