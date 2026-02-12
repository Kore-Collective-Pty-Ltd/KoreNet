# KoreNet DNS Configuration Guide

## Overview
KoreNet DNS is managed through Azure Public DNS zones. All korenet.cloud subdomains point to the production Kubernetes ingress controller IP.

## Current Production IP
**Ingress Controller IP: 4.157.37.241** (LOCKED - DO NOT CHANGE)

> **IMPORTANT**: This static IP is permanently locked for all korenet.cloud and korenet.vip domains.
> Any changes to this IP require explicit authorization from infrastructure administrators.

## DNS A Records (Azure DNS)
The following A records are configured in Azure DNS (resource group: korenetprod, zone: korenet.cloud):

### Core Services
- @ (root) → 4.157.37.241
- api.korenet.cloud → 4.157.37.241
- vault.korenet.cloud → 4.157.37.241
- admin.korenet.cloud → 4.157.37.241
- monitor.korenet.cloud → 4.157.37.241
- settlement.korenet.cloud → 4.157.37.241
- openbanking.korenet.cloud → 4.157.37.241

### Additional Services
- hooks.korenet.cloud → 4.157.37.241
- control.korenet.cloud → 4.157.37.241
- command.korenet.cloud → 4.157.37.241
- payments.korenet.cloud → 4.157.37.241
- quest.korenet.cloud → 4.157.37.241
- koretreasury.korenet.cloud → 4.157.37.241
- sentinel.korenet.cloud → 4.157.37.241
- governance.korenet.cloud → 4.157.37.241
- compliance.korenet.cloud → 4.157.37.241
- bitcoin.korenet.cloud → 4.157.37.241
- btc.korenet.cloud → 4.157.37.241
- globalmesh.korenet.cloud → 4.157.37.241
- sahara.korenet.cloud → 4.157.37.241
- rrr.korenet.cloud → 4.157.37.241
- korehq.korenet.cloud → 4.157.37.241
- one.korenet.cloud → 4.157.37.241
- bastion.korenet.cloud → 4.157.37.241
- benjii.korenet.cloud → 4.157.37.241
- crypto.korenet.cloud → 4.157.37.241
- cryptohost.korenet.cloud → 4.157.37.241
- explorer.korenet.cloud → 4.157.37.241
- korechain.korenet.cloud → 4.157.37.241
- mail.korenet.cloud → 4.157.37.241
- www.korenet.cloud → 4.157.37.241

## Verification Commands
Verify DNS resolution using Azure or Google DNS:
```bash
# Test via Google DNS
dig @8.8.8.8 +short api.korenet.cloud
dig @8.8.8.8 +short vault.korenet.cloud
dig @8.8.8.8 +short admin.korenet.cloud

# Test via Azure DNS directly
dig @ns1-06.azure-dns.com +short korenet.cloud
dig @ns1-06.azure-dns.com +short api.korenet.cloud

# List all A records in Azure
az network dns record-set a list \
  --resource-group korenetprod \
  --zone-name korenet.cloud \
  --output table
```

All should return: 4.157.37.241

## Comprehensive DNS Testing Script
Use the monitoring script: `/home/ubuntu/repos/KoreNet/scripts/monitor-dns-resolution.py`

## Troubleshooting
- DNS propagation can take up to 48 hours
- Use `nslookup` or `dig` to verify changes
- Clear local DNS cache if needed

## Important Notes
- DNS records are managed exclusively through Azure Public DNS zones
- Resource Group: korenetprod
- DNS Zone: korenet.cloud (Public)
- Nameservers configured at domain registrar: ns1-06.azure-dns.com, ns2-06.azure-dns.net, ns3-06.azure-dns.org, ns4-06.azure-dns.info
- TTL: 300 seconds (5 minutes)
- All korenet.cloud subdomains use the same IP for proper ingress routing
