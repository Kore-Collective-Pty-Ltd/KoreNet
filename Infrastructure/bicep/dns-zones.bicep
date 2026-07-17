// DNS management for korenet.cloud and korenet.vip domains
// Azure DNS is the authoritative DNS provider for these domains

// LOCKED STATIC IP: 52.226.139.55
// This is the permanent static load balancer IP for all korenet.cloud and korenet.vip domains
// DO NOT CHANGE THIS IP without explicit authorization

@description('Resource group location')
param location string = resourceGroup().location

@description('Static load balancer IP - LOCKED')
var staticLoadBalancerIP = '52.226.139.55'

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

// ============================================================
// Microsoft 365 DNS Records for korenet.cloud
// Exchange Online, Teams, DKIM, DMARC, Autodiscover
// ============================================================

// MX Record for Exchange Online
resource mxRecord 'Microsoft.Network/dnsZones/MX@2018-05-01' = {
  parent: dnsZoneCloud
  name: '@'
  properties: {
    TTL: 3600
    MXRecords: [
      {
        preference: 0
        exchange: 'korenet-cloud.mail.protection.outlook.com.'
      }
    ]
  }
}

// SPF TXT Record for email authentication
resource spfRecord 'Microsoft.Network/dnsZones/TXT@2018-05-01' = {
  parent: dnsZoneCloud
  name: '@'
  properties: {
    TTL: 3600
    TXTRecords: [
      {
        value: [
          'v=spf1 include:spf.protection.outlook.com -all'
        ]
      }
    ]
  }
}

// DMARC Policy
resource dmarcRecord 'Microsoft.Network/dnsZones/TXT@2018-05-01' = {
  parent: dnsZoneCloud
  name: '_dmarc'
  properties: {
    TTL: 3600
    TXTRecords: [
      {
        value: [
          'v=DMARC1; p=quarantine; rua=mailto:dmarc@korenet.cloud; ruf=mailto:dmarc@korenet.cloud; pct=100'
        ]
      }
    ]
  }
}

// DKIM CNAME Records for Exchange Online
resource dkimSelector1 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'selector1._domainkey'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'selector1-korenet-cloud._domainkey.korenetcloud.onmicrosoft.com.'
    }
  }
}

resource dkimSelector2 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'selector2._domainkey'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'selector2-korenet-cloud._domainkey.korenetcloud.onmicrosoft.com.'
    }
  }
}

// Autodiscover CNAME for Outlook client configuration
resource autodiscoverRecord 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'autodiscover'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'autodiscover.outlook.com.'
    }
  }
}

// Microsoft Teams & Skype for Business SRV Records
resource sipFederationSrv 'Microsoft.Network/dnsZones/SRV@2018-05-01' = {
  parent: dnsZoneCloud
  name: '_sipfederationtls._tcp'
  properties: {
    TTL: 3600
    SRVRecords: [
      {
        priority: 100
        weight: 1
        port: 5061
        target: 'sipfed.online.lync.com.'
      }
    ]
  }
}

resource sipSrv 'Microsoft.Network/dnsZones/SRV@2018-05-01' = {
  parent: dnsZoneCloud
  name: '_sip._tls'
  properties: {
    TTL: 3600
    SRVRecords: [
      {
        priority: 100
        weight: 1
        port: 443
        target: 'sipdir.online.lync.com.'
      }
    ]
  }
}

// Skype for Business / Teams CNAME Records
resource lyncdiscoverRecord 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'lyncdiscover'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'webdir.online.lync.com.'
    }
  }
}

resource sipRecord 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'sip'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'sipdir.online.lync.com.'
    }
  }
}

// Enterprise Enrollment and Registration for Intune/MDM (optional)
resource enterpriseRegistration 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'enterpriseregistration'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'enterpriseregistration.windows.net.'
    }
  }
}

resource enterpriseEnrollment 'Microsoft.Network/dnsZones/CNAME@2018-05-01' = {
  parent: dnsZoneCloud
  name: 'enterpriseenrollment'
  properties: {
    TTL: 3600
    CNAMERecord: {
      cname: 'enterpriseenrollment.manage.microsoft.com.'
    }
  }
}

// Output the static IP for reference
output staticIP string = staticLoadBalancerIP
output dnsZoneCloudId string = dnsZoneCloud.id
output dnsZoneVipId string = dnsZoneVip.id
