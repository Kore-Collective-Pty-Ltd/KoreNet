// =====================================================================
// KoreNet Digital Twin — Isolated Provisioning Scaffold (INERT)
//
// Provisions the twin's isolated data/control-plane primitives in a SEPARATE
// subscription/resource group. This template is applied ONLY by
// RB-TWIN-ACTIVATE-001 after all gates pass. It is INERT until then.
//
// Doctrine (docs/architecture/enhancements/100-digital-twin-environment.md):
//   §H Full network isolation from prod; no prod credentials/endpoints.
//   §I Provisioning gated (cost + isolation verification); no prod secrets.
//   §O Separate subscription + no prod peering + synthetic data only.
//
// This scaffold deliberately declares NO peering to prod and references NO
// prod Key Vault / connection string. All secret material is twin-local and
// synthetic.
// =====================================================================

targetScope = 'resourceGroup'

@description('Data profile for the twin. MUST be synthetic or anonymized — never a prod copy.')
@allowed([
  'synthetic'
  'anonymized'
])
param dataProfile string = 'synthetic'

@description('Deployment location for the isolated twin resources.')
param location string = resourceGroup().location

@description('Stable name prefix for twin resources.')
param namePrefix string = 'korenet-twin'

@description('SHA of the source prod topology this twin mirrors (config only, no data).')
param sourceTopologySha string

@description('Deterministic twin identifier (UUID) recorded in ops.digital_twin.')
param twinId string

// Guard: refuse anything but synthetic/anonymized data at deployment time.
var dataProfileIsSafe = (dataProfile == 'synthetic' || dataProfile == 'anonymized')

// Isolated VNet — NO peering blocks are declared anywhere in this file.
resource twinVnet 'Microsoft.Network/virtualNetworks@2023-11-01' = {
  name: '${namePrefix}-vnet'
  location: location
  tags: {
    'korenet.io/environment': 'digital-twin'
    'korenet.io/isolation': 'hard'
    'korenet.io/data-profile': dataProfile
    'korenet.io/prod-peering': 'forbidden'
  }
  properties: {
    addressSpace: {
      // Non-overlapping RFC1918 range reserved for the twin only.
      addressPrefixes: [
        '10.240.0.0/16'
      ]
    }
    subnets: [
      {
        name: 'twin-workloads'
        properties: {
          addressPrefix: '10.240.0.0/20'
          // No service endpoints / no delegations to prod resources.
        }
      }
    ]
  }
}

// Twin-local Key Vault. Holds ONLY synthetic key material — never prod secrets.
resource twinVault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: '${namePrefix}-kv'
  location: location
  tags: {
    'korenet.io/environment': 'digital-twin'
    'korenet.io/secret-origin': 'twin-local-synthetic'
  }
  properties: {
    sku: {
      family: 'A'
      name: 'standard'
    }
    tenantId: subscription().tenantId
    enableRbacAuthorization: true
    enableSoftDelete: true
    // Default-deny network ACLs: nothing may reach this vault by default.
    networkAcls: {
      defaultAction: 'Deny'
      bypass: 'None'
    }
  }
}

output twinIdOut string = twinId
output dataProfileOut string = dataProfile
output sourceTopologyShaOut string = sourceTopologySha
output isolationSafe bool = dataProfileIsSafe
output vnetId string = twinVnet.id
output vaultId string = twinVault.id

// ---------------------------------------------------------------------
// ops.digital_twin (doctrine §G) — recorded by the runbook post-deploy:
//   CREATE TABLE ops.digital_twin (
//     twin_id UUID PRIMARY KEY, source_topology_sha TEXT, data_profile TEXT,
//     state TEXT, provisioned_at TIMESTAMPTZ, torn_down_at TIMESTAMPTZ);
// ---------------------------------------------------------------------
