targetScope = 'resourceGroup'

resource korenetCloudZone 'Microsoft.Network/dnsZones@2023-07-01-preview' existing = {
  name: 'korenet.cloud'
}

resource eibTenantPortalRecord 'Microsoft.Network/dnsZones/A@2023-07-01-preview' = {
  parent: korenetCloudZone
  name: 'eib'
  properties: {
    TTL: 3600
    ARecords: [
      {
        ipv4Address: '172.191.98.135'
      }
    ]
    metadata: {
      owner: 'korenet-portal'
      purpose: 'emirates-islamic-tenant-portal'
    }
  }
}

output fqdn string = 'eib.korenet.cloud'
output ipv4Address string = eibTenantPortalRecord.properties.ARecords[0].ipv4Address