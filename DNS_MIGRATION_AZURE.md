# Azure DNS Configuration for KoreNet

## Overview

**Last Updated:** October 5, 2025  
**Managed by:** Azure Public DNS Zones  
**Requested by:** @Bryankore

This document details the DNS configuration for `korenet.cloud` and `korenet.vip` managed through Azure Public DNS zones.

## Azure DNS Configuration

### Resource Group
- **Name:** korenetprod
- **Location:** eastus

### DNS Zone Type
- **Type:** Public DNS Zones
- **Resolution Scope:** Global internet (public DNS resolution)
- **Status:** Active - nameservers configured at domain registrar

## DNS Records Migrated

### korenet.cloud Records

#### Root Domain
- **A Record:** @ → 4.157.37.241

#### Subdomains (A Records pointing to 4.157.37.241)
- www.korenet.cloud
- mail.korenet.cloud
- api.korenet.cloud
- vault.korenet.cloud
- admin.korenet.cloud
- hooks.korenet.cloud
- sentinel.korenet.cloud
- settlement.korenet.cloud
- openbanking.korenet.cloud
- bastion.korenet.cloud
- one.korenet.cloud
- quest.korenet.cloud
- korehq.korenet.cloud
- benjii.korenet.cloud
- payments.korenet.cloud
- cryptohost.korenet.cloud
- crypto.korenet.cloud
- explorer.korenet.cloud
- korechain.korenet.cloud

#### Mail Exchange (MX)
- **Priority:** 0
- **Exchange:** korenet-cloud.mail.protection.outlook.com

#### Text Records (TXT)
- **SPF Policy:** "v=spf1 include:spf.protection.outlook.com -all"

**Total korenet.cloud Records:** 24 records (including SOA and NS records)

### korenet.vip Records

#### Root Domain
- **A Record:** @ → 4.157.37.241 (changed from 4.236.240.87)

#### Subdomains
- **CNAME:** www → korenet.vip

#### Mail Exchange (MX)
- **Priority:** 0
- **Exchange:** korenet-vip.mail.protection.outlook.com

#### Text Records (TXT)
- **SPF Policy:** "v=spf1 include:spf.protection.outlook.com -all"

**Total korenet.vip Records:** 6 records (including SOA and NS records)

## Key Changes

### IP Address Update
- **korenet.vip root A record** changed from `4.236.240.87` to `4.157.37.241`
- This aligns korenet.vip with korenet.cloud IP addressing

### DNS Records Configuration
- All DNS records are managed through Azure Public DNS zones
- A records point to the AKS ingress controller LoadBalancer IP

## Azure Nameservers

Azure has assigned the following nameservers for the Public DNS zones:

### korenet.cloud Nameservers
```
ns1-06.azure-dns.com
ns2-06.azure-dns.net
ns3-06.azure-dns.org
ns4-06.azure-dns.info
```

### korenet.vip Nameservers
```
ns1-09.azure-dns.com
ns2-09.azure-dns.net
ns3-09.azure-dns.org
ns4-09.azure-dns.info
```

**Note:** These nameservers are configured at the domain registrar and active.

## Important Notes

### Azure DNS Active
✅ **Azure Public DNS zones are active** and serving DNS queries globally.

### Current State
- ✅ Azure Public DNS zones created for korenet.cloud and korenet.vip
- ✅ All DNS records managed through Azure DNS
- ✅ Nameservers configured at domain registrar
- ✅ DNS resolution active via Azure nameservers

### DNS Resolution
- **Current:** DNS queries resolve via Azure nameservers
- **Propagation time:** DNS changes propagate within 5-10 minutes (TTL: 300 seconds)

## Verification Commands

### List Public DNS Zones
```bash
az network dns zone list -g korenetprod -o table
```

### View korenet.cloud Records
```bash
az network dns record-set list -g korenetprod -z korenet.cloud -o table
```

### View korenet.vip Records
```bash
az network dns record-set list -g korenetprod -z korenet.vip -o table
```

### Get Nameserver Information
```bash
# korenet.cloud nameservers
az network dns zone show -g korenetprod -n korenet.cloud --query nameServers -o tsv

# korenet.vip nameservers
az network dns zone show -g korenetprod -n korenet.vip --query nameServers -o tsv
```

### Test DNS Resolution
```bash
# Test root domains
dig korenet.cloud
dig korenet.vip

# Test subdomains
dig api.korenet.cloud
dig www.korenet.vip

# Test MX records
dig MX korenet.cloud
dig MX korenet.vip

# Test TXT records (SPF)
dig TXT korenet.cloud
dig TXT korenet.vip
```

## Security Considerations

- Public DNS zones are managed by Azure and protected by Azure infrastructure
- DNS records are publicly queryable (normal behavior for public DNS)
- DNSSEC can be enabled for additional security if needed
- Azure DNS provides 100% SLA for DNS query availability
- All DNS management operations are logged in Azure Activity Log

## Support

For issues or questions about this migration:
- **Devin Session:** https://app.devin.ai/sessions/e69e292666a34750a5af1c0825602fea
- **Requested by:** @Bryankore
- **Resource Group:** korenetprod
- **Region:** eastus

---

*Last updated: October 5, 2025*
*DNS managed through: Azure Public DNS Zones*
*Documentation maintained by: Devin AI*
