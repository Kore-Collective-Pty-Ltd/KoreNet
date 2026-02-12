// DNS management for korenet.cloud and korenet.vip domains
// Azure DNS is the authoritative DNS provider for these domains

// LOCKED STATIC IP: 4.157.37.241
// This is the permanent static load balancer IP for all korenet.cloud and korenet.vip domains
// DO NOT CHANGE THIS IP without explicit authorization

@description('Resource group location')
param location string = resourceGroup().location

@description('Static load balancer IP - LOCKED')
var staticLoadBalancerIP = '4.157.37.241'

// Azure DNS Zone for korenet.cloud
resource dnsZoneCloud 'Microsoft.Network/dnsZones@2018-05-01' = {
  name: 'korenet.cloud'
  location: 'global'
  properties: {
    zoneType: 'Public'
  }
}

// Azure DNS Zone for korenet.vip
resource dnsZoneVip 'Microsoft.Network/dnsZones@2018-05-01' = {
  name: 'korenet.vip'
  location: 'global'
  properties: {
    zoneType: 'Public'
  }
}

// Root A record for korenet.cloud pointing to static IP
resource rootRecordCloud 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZoneCloud
  name: '@'
  properties: {
    TTL: 3600
    ARecords: [
      {
        ipv4Address: staticLoadBalancerIP
      }
    ]
  }
}

// Wildcard A record for *.korenet.cloud pointing to static IP
resource wildcardRecordCloud 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZoneCloud
  name: '*'
  properties: {
    TTL: 3600
    ARecords: [
      {
        ipv4Address: staticLoadBalancerIP
      }
    ]
  }
}

// Root A record for korenet.vip pointing to static IP
resource rootRecordVip 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZoneVip
  name: '@'
  properties: {
    TTL: 3600
    ARecords: [
      {
        ipv4Address: staticLoadBalancerIP
      }
    ]
  }
}

// Wildcard A record for *.korenet.vip pointing to static IP
resource wildcardRecordVip 'Microsoft.Network/dnsZones/A@2018-05-01' = {
  parent: dnsZoneVip
  name: '*'
  properties: {
    TTL: 3600
    ARecords: [
      {
        ipv4Address: staticLoadBalancerIP
      }
    ]
  }
}

// Output the static IP for reference
output staticIP string = staticLoadBalancerIP
output dnsZoneCloudId string = dnsZoneCloud.id
output dnsZoneVipId string = dnsZoneVip.id
