@description('Azure DNS Zones deployment for korenet.cloud and korenet.vip domains')
param location string = resourceGroup().location
param kubernetesExternalIp string = '10.99.167.98'

resource korenetCloudDnsZone 'Microsoft.Network/dnsZones@2023-07-01-preview' = {
  name: 'korenet.cloud'
  location: 'global'
  properties: {}
  tags: {
    Environment: 'Production'
    Project: 'KoreNet'
    ManagedBy: 'Bicep'
  }
}

resource korenetVipDnsZone 'Microsoft.Network/dnsZones@2023-07-01-preview' = {
  name: 'korenet.vip'
  location: 'global'
  properties: {}
  tags: {
    Environment: 'Production'
    Project: 'KoreNet'
    ManagedBy: 'Bicep'
  }
}

var subdomains = [
  'api'
  'hooks'
  'openbanking'
  'settlement'
  'onboarding'
  'lick'
  'pulse'
  'ids'
  'id'
  'values'
  'rrr'
  'sahara'
  'control'
]

resource korenetCloudARecords 'Microsoft.Network/dnsZones/A@2023-07-01-preview' = [for subdomain in subdomains: {
  parent: korenetCloudDnsZone
  name: subdomain
  properties: {
    TTL: 300
    ARecords: [
      {
        ipv4Address: kubernetesExternalIp
      }
    ]
  }
}]

resource korenetVipWildcardARecord 'Microsoft.Network/dnsZones/A@2023-07-01-preview' = {
  parent: korenetVipDnsZone
  name: '*'
  properties: {
    TTL: 300
    ARecords: [
      {
        ipv4Address: kubernetesExternalIp
      }
    ]
  }
}

resource korenetCloudMxRecord 'Microsoft.Network/dnsZones/MX@2023-07-01-preview' = {
  parent: korenetCloudDnsZone
  name: '@'
  properties: {
    TTL: 300
    MXRecords: [
      {
        preference: 0
        exchange: 'korenet-cloud.mail.protection.outlook.com'
      }
    ]
  }
}

resource korenetCloudSpfRecord 'Microsoft.Network/dnsZones/TXT@2023-07-01-preview' = {
  parent: korenetCloudDnsZone
  name: '@'
  properties: {
    TTL: 300
    TXTRecords: [
      {
        value: [
          'v=spf1 include:spf.protection.outlook.com -all'
        ]
      }
    ]
  }
}

var customerSubdomains = [
  'admin'
  'vault'
  'auth'
  'chain'
  'payments'
  'benjii'
  'command'
]

resource korenetCloudCustomerARecords 'Microsoft.Network/dnsZones/A@2023-07-01-preview' = [for subdomain in customerSubdomains: {
  parent: korenetCloudDnsZone
  name: subdomain
  properties: {
    TTL: 300
    ARecords: [
      {
        ipv4Address: kubernetesExternalIp
      }
    ]
  }
}]

var stagingSubdomains = [
  'staging.api'
  'staging.hooks'
  'staging.openbanking'
]

resource korenetCloudAutodiscoverRecord 'Microsoft.Network/dnsZones/CNAME@2023-07-01-preview' = {
  parent: korenetCloudDnsZone
  name: 'autodiscover'
  properties: {
    TTL: 300
    CNAMERecord: {
      cname: 'autodiscover.outlook.com'
    }
  }
}

resource korenetCloudStagingCnameRecords 'Microsoft.Network/dnsZones/CNAME@2023-07-01-preview' = [for staging in stagingSubdomains: {
  parent: korenetCloudDnsZone
  name: staging
  properties: {
    TTL: 300
    CNAMERecord: {
      cname: '${replace(staging, 'staging.', '')}.korenet.cloud'
    }
  }
}]

output korenetCloudNameServers array = korenetCloudDnsZone.properties.nameServers
output korenetVipNameServers array = korenetVipDnsZone.properties.nameServers
output korenetCloudDnsZoneId string = korenetCloudDnsZone.id
output korenetVipDnsZoneId string = korenetVipDnsZone.id
