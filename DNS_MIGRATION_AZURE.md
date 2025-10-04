# DNS Migration from GoDaddy to Azure Private DNS Zones

## Migration Overview

**Date:** October 4, 2025  
**Migrated by:** Devin AI (Session: e69e292666a34750a5af1c0825602fea)  
**Requested by:** @Bryankore

This document details the migration of DNS management for `korenet.cloud` and `korenet.vip` from GoDaddy nameservers to Azure Private DNS zones.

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
- **Type:** Private DNS Zones
- **Resolution Scope:** Internal Azure VNets only
- **Note:** External internet clients will continue using GoDaddy nameservers until nameserver delegation is updated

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

**Total korenet.cloud Records:** ~21 records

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

**Total korenet.vip Records:** 4 records

## Key Changes

### IP Address Update
- **korenet.vip root A record** changed from `4.236.240.87` to `4.157.37.241`
- This aligns korenet.vip with korenet.cloud IP addressing

### All Records Preserved
- All existing GoDaddy DNS records have been migrated to Azure
- No records were lost or modified (except korenet.vip IP as intended)

## VNet Linking

The Private DNS zones are linked to the following Azure Virtual Networks for internal resolution:

### Linked VNets
- MC_korenetprod_akskoreneet-eastus_eastus (AKS cluster managed VNet)
- MC_korenetprod_akskoreneet_eastus (AKS cluster managed VNet)

### Registration
- **Auto-registration:** Disabled
- **Resolution:** Enabled for linked VNets

## Important Notes

### Private DNS Behavior
⚠️ **Critical:** Azure Private DNS zones only resolve within linked Azure VNets. External internet clients will NOT be able to resolve these domains through Azure Private DNS.

### Public Internet Access
For public internet DNS resolution, one of the following is required:
1. **Keep GoDaddy as authoritative:** Continue using GoDaddy nameservers for public resolution
2. **Migrate to Azure Public DNS:** Convert to Azure Public DNS zones and update GoDaddy nameservers to point to Azure
3. **Hybrid approach:** Use Private DNS for internal Azure resolution, GoDaddy for public internet resolution

### Current State
- ✅ Azure Private DNS zones created
- ✅ All DNS records migrated
- ✅ VNet links established
- ⚠️ GoDaddy nameservers remain authoritative for public internet
- ⚠️ Nameserver updates NOT performed (requires manual GoDaddy configuration)

## Verification Commands

### List Private DNS Zones
```bash
az network private-dns zone list -g korenetprod -o table
```

### View korenet.cloud Records
```bash
az network private-dns record-set list -g korenetprod -z korenet.cloud -o table
```

### View korenet.vip Records
```bash
az network private-dns record-set list -g korenetprod -z korenet.vip -o table
```

### Test Internal Resolution (from within linked VNet)
```bash
# From a pod/VM in the linked VNet
nslookup api.korenet.cloud
nslookup www.korenet.vip
```

## Next Steps

To complete full DNS migration to Azure (optional):

1. **Convert to Public DNS** (if public internet access required)
   ```bash
   # Create public DNS zones
   az network dns zone create -g korenetprod -n korenet.cloud
   az network dns zone create -g korenetprod -n korenet.vip
   
   # Import all records to public zones
   # ... (similar commands with 'dns' instead of 'private-dns')
   ```

2. **Update Nameservers at GoDaddy**
   - Log into GoDaddy domain management
   - Update nameservers for korenet.cloud to Azure DNS nameservers
   - Update nameservers for korenet.vip to Azure DNS nameservers
   - Azure will provide nameserver addresses when public zones are created

3. **Wait for DNS Propagation**
   - DNS changes can take 24-48 hours to propagate globally
   - Monitor using `dig @8.8.8.8 korenet.cloud` to verify public resolution

## Security Considerations

- Private DNS zones provide internal DNS resolution without exposing records publicly
- All DNS queries remain within Azure infrastructure
- No external DNS lookups required for internal services
- VNet isolation ensures DNS resolution is controlled

## Support

For issues or questions about this migration:
- **Devin Session:** https://app.devin.ai/sessions/e69e292666a34750a5af1c0825602fea
- **Requested by:** @Bryankore
- **Resource Group:** korenetprod
- **Region:** eastus

---

*Migration completed: October 4, 2025*
*Documentation maintained by: Devin AI*
