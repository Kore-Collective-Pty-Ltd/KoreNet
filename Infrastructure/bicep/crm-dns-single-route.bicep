// CRM deterministic route guardrail.
// Canonical CRM path:
//   crm.korenet.cloud -> 172.191.98.135 -> ingress-nginx-controller -> default/crm-portal:8080

@description('Canonical CRM ingress IP. Must match ingress-nginx-controller LoadBalancer IP.')
param canonicalCrmIp string = '172.191.98.135'

@description('CRM DNS TTL in seconds.')
param ttl int = 300

resource dnsZone 'Microsoft.Network/dnsZones@2018-05-01' existing = {
  name: 'korenet.cloud'
}

resource crmRecord 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZone
  name: 'crm'
  properties: {
    TTL: ttl
    ARecords: [
      {
        ipv4Address: canonicalCrmIp
      }
    ]
  }
}

output crmHost string = 'crm.korenet.cloud'
output canonicalCrmIngressIp string = canonicalCrmIp
