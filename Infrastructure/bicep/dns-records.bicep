// =============================================================================
// Infrastructure/bicep/dns-records.bicep
// KoreNet DNS A-record repoint for public app ingress.
// Verified public front door for api/rrr/sahara/korenation: 52.226.139.55
// Verified public wildcard ingress IP: 52.226.139.55.
//
// Deploy:
//   az deployment group create \
//     --resource-group <DNS_RG> \
//     --template-file Infrastructure/bicep/dns-records.bicep \
//     --parameters dnsZoneResourceGroup=<DNS_RG>
// =============================================================================

@description('New external IP for all A-records (previously 4.157.37.241)')
param newExternalIp string = '52.226.139.55'

@description('Verified public front door for api, korenation, rrr, sahara, and similar named service hosts')
param serviceFrontDoorIp string = '52.226.139.55'

@description('Nginx ingress static LoadBalancer IP for wildcard *.korenet.cloud')
param ingressStaticIp string = '52.226.139.55'

@description('TTL for all records (seconds)')
param ttl int = 300

// Reference the existing DNS zone
resource dnsZone 'Microsoft.Network/dnsZones@2018-05-01' existing = {
  name: 'korenet.cloud'
}

// ---------------------------------------------------------------------------
// Wildcard — *.korenet.cloud → nginx-ingress static IP
// ---------------------------------------------------------------------------
resource wildcardRecord 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZone
  name: '*'
  properties: {
    TTL: ttl
    ARecords: [
      { ipv4Address: ingressStaticIp }
    ]
  }
}

// ---------------------------------------------------------------------------
// Apex — korenet.cloud → nginx-ingress static IP
// ---------------------------------------------------------------------------
resource apexRecord 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZone
  name: '@'
  properties: {
    TTL: ttl
    ARecords: [
      { ipv4Address: ingressStaticIp }
    ]
  }
}

// ---------------------------------------------------------------------------
// Named subdomains that previously pointed to 4.157.37.241
// Now point to 52.226.139.55 (new external IP)
// ---------------------------------------------------------------------------
var namedSubdomains = [
  'api'
  'rpc'
  'explorer'
  'vault'
  'arming'
  'sentinel'
  'gbcc'
  'governance'
  'blockscout'
  'admin'
  'portal'
  'koreid'
  'payments'
  'settlement'
  'treasury'
  'lick'
  'korechain'
  'korebtc'
  'korenet'
  'docs'
  'health'
  'metrics'
  'ws'
  'wss'
  'zerotrust'
  'mesh'
  'gateway'
  'identity'
  'audit'
  'ledger'
  'oracle'
  'bridge'
  'exchange'
  'compliance'
  'custody'
  'issuer'
  'processor'
  'router'
  'relay'
  'node'
  'p2p'
  'zmq'
  'monitor'
  'alert'
  'log'
  'trace'
  'kafka'
  'redis'
  'postgres'
  'signalr'
  'cdn'
  'static'
  'assets'
  'img'
]

// Named application hosts that must land on the verified public front door
// instead of inheriting stale one-off DNS records.
var serviceFrontDoorSubdomains = [
  'api'
  'korenation'
  'rrr'
  'sahara'
  'credential-lifecycle'
]

resource namedARecords 'Microsoft.Network/dnsZones/A@2018-05-01' = [for subdomain in namedSubdomains: {
  parent: dnsZone
  name: subdomain
  properties: {
    TTL: ttl
    ARecords: [
      { ipv4Address: newExternalIp }
    ]
  }
}]

resource serviceFrontDoorRecords 'Microsoft.Network/dnsZones/A@2018-05-01' = [for subdomain in serviceFrontDoorSubdomains: {
  parent: dnsZone
  name: subdomain
  properties: {
    TTL: ttl
    ARecords: [
      { ipv4Address: serviceFrontDoorIp }
    ]
  }
}]

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------
output dnsZoneName string = dnsZone.name
output wildcardTarget string = ingressStaticIp
output subdomainTarget string = newExternalIp
output serviceFrontDoorTarget string = serviceFrontDoorIp
output recordsUpdated int = length(namedSubdomains)
