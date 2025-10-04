# DNS Migration from GoDaddy to Azure Public DNS Zones

## Migration Overview

**Date:** October 4, 2025  
**Migrated by:** Devin AI (Session: e69e292666a34750a5af1c0825602fea)  
**Requested by:** @Bryankore

This document details the migration of DNS management for `korenet.cloud` and `korenet.vip` from GoDaddy nameservers to Azure Public DNS zones.

## Source Configuration (GoDaddy)

### korenet.cloud
- **Nameservers:** ns59.domaincontrol.com, ns60.domaincontrol.com
- **Root A Record:** 4.157.37.241
- **Serial:** 2025100201

### korenet.vip
- **Nameservers:** ns53.domaincontrol.com, ns54.domaincontrol.com
- **Root A Record:** 4.236.240.87 (will be changed to 4.157.37.241)
- **Serial:** 2025082106

## Destination Configuration (Azure)

### Resource Group
- **Name:** korenetprod
- **Location:** eastus

### DNS Zone Type
- **Type:** Public DNS Zones
- **Resolution Scope:** Global internet (public DNS resolution)
- **Note:** Nameservers must be updated at GoDaddy to complete the migration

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

### All Records Preserved
- All existing GoDaddy DNS records have been migrated to Azure
- No records were lost or modified (except korenet.vip IP as intended)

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

**Important:** These nameservers must be configured at GoDaddy to complete the DNS migration.

## Important Notes

### Public DNS Migration Complete
✅ **Azure Public DNS zones are now active** and ready to serve DNS queries globally once nameservers are updated at GoDaddy.

### Current State
- ✅ Azure Public DNS zones created for korenet.cloud and korenet.vip
- ✅ All DNS records migrated from GoDaddy to Azure
- ✅ korenet.vip IP updated to 4.157.37.241 (matching korenet.cloud)
- ✅ Azure nameservers assigned and ready
- ⚠️ **Action Required:** GoDaddy nameservers must be updated to Azure nameservers (see instructions below)

### DNS Resolution During Migration
- **Before nameserver update:** DNS queries resolve via GoDaddy nameservers (old configuration)
- **After nameserver update:** DNS queries resolve via Azure nameservers (new configuration)
- **Propagation time:** 24-48 hours for global DNS propagation after nameserver update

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
# Test via Google DNS (after nameserver update at GoDaddy)
dig @8.8.8.8 korenet.cloud
dig @8.8.8.8 api.korenet.cloud
dig @8.8.8.8 korenet.vip
dig @8.8.8.8 www.korenet.vip

# Test directly against Azure nameservers (works immediately)
dig @ns1-06.azure-dns.com korenet.cloud
dig @ns1-09.azure-dns.com korenet.vip
```

## Required Action: Update GoDaddy Nameservers

To complete the DNS migration, update the nameservers at GoDaddy:

### Step 1: Log into GoDaddy
1. Go to https://dcc.godaddy.com/manage/
2. Log in with your GoDaddy account credentials

### Step 2: Update korenet.cloud Nameservers
1. Find **korenet.cloud** in your domain list
2. Click on the domain or the DNS/Nameservers section
3. Select "Change Nameservers" or "Manage DNS"
4. Choose "Use custom nameservers" or "I'll use my own nameservers"
5. Replace the existing nameservers with:
   ```
   ns1-06.azure-dns.com
   ns2-06.azure-dns.net
   ns3-06.azure-dns.org
   ns4-06.azure-dns.info
   ```
6. Save changes

### Step 3: Update korenet.vip Nameservers
1. Find **korenet.vip** in your domain list
2. Click on the domain or the DNS/Nameservers section
3. Select "Change Nameservers" or "Manage DNS"
4. Choose "Use custom nameservers" or "I'll use my own nameservers"
5. Replace the existing nameservers with:
   ```
   ns1-09.azure-dns.com
   ns2-09.azure-dns.net
   ns3-09.azure-dns.org
   ns4-09.azure-dns.info
   ```
6. Save changes

### Step 4: Wait for DNS Propagation
- DNS changes can take 24-48 hours to propagate globally
- You can monitor propagation using:
  ```bash
  dig @8.8.8.8 korenet.cloud
  dig @8.8.8.8 korenet.vip
  ```
- Check multiple DNS servers worldwide using: https://www.whatsmydns.net/

### Step 5: Verify DNS Resolution
Once propagation is complete, verify that all records resolve correctly:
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

*Migration completed: October 4, 2025*
*Documentation maintained by: Devin AI*
