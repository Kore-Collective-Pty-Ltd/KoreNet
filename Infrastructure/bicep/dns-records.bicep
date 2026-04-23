// =============================================================================
// Infrastructure/bicep/dns-records.bicep
// KoreNet DNS A-record repoint: 4.157.37.241 → 52.226.139.55
// Wildcard *.korenet.cloud → nginx-ingress static IP 172.191.137.241
//
// Deploy:
//   az deployment group create \
//     --resource-group <DNS_RG> \
//     --template-file Infrastructure/bicep/dns-records.bicep \
//     --parameters dnsZoneResourceGroup=<DNS_RG>
// =============================================================================

@description('Resource group containing the korenet.cloud DNS zone')
param dnsZoneResourceGroup string = resourceGroup().name

@description('New external IP for all A-records (previously 4.157.37.241)')
param newExternalIp string = '52.226.139.55'

@description('Nginx ingress static LoadBalancer IP for wildcard *.korenet.cloud')
param ingressStaticIp string = '172.191.137.241'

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

// ---------------------------------------------------------------------------
// Outputs
// ---------------------------------------------------------------------------
output dnsZoneName string = dnsZone.name
output wildcardTarget string = ingressStaticIp
output subdomainTarget string = newExternalIp
output recordsUpdated int = length(namedSubdomains)
