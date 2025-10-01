# KoreNet DNS Configuration Guide

## Overview
KoreNet DNS is managed through GoDaddy (not Azure DNS) to prevent conflicts. All korenet.cloud subdomains must point to the production Kubernetes ingress controller IP.

## Current Production Static IPs
**Primary Ingress Controller IP: 4.157.37.241** (Static, Standard SKU)
**Secondary App Routing IP: 4.246.237.205** (Static, Standard SKU)

**Azure Resource Details:**
- Node Resource Group: MC_korenetprod_akskoreneet_eastus
- IP Allocation Method: Static (Standard SKU - always static by Azure design)
- Verified: 2025-10-01

## Required DNS A Records (GoDaddy)
Configure the following A records in GoDaddy DNS management:

### Core Services
- api.korenet.cloud → 4.157.37.241
- vault.korenet.cloud → 4.157.37.241  
- admin.korenet.cloud → 4.157.37.241
- monitor.korenet.cloud → 4.157.37.241
- settlement.korenet.cloud → 4.157.37.241
- openbanking.korenet.cloud → 4.157.37.241

### Additional Services
- hooks.korenet.cloud → 4.157.37.241 ✅ (WORKING)
- control.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- command.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- payments.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- auth.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- koretreasury.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- watchdog.korenet.cloud → 4.157.37.241
- doctor.korenet.cloud → 4.157.37.241
- explorer.korenet.cloud → 4.157.37.241
- bridge.korenet.cloud → 4.157.37.241
- chain.korenet.cloud → 4.157.37.241
- governance.korenet.cloud → 4.157.37.241
- compliance.korenet.cloud → 4.157.37.241
- btc.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)

### Critical Missing DNS Records (NXDOMAIN)
The following subdomains are configured in Kubernetes ingress but missing DNS A records:
- vault.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- admin.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- monitor.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- globalmesh.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- ledger.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- korenow.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- cryptohost.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- stripe.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- korevault.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- openbanking.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)
- settlement.korenet.cloud → 4.157.37.241 ❌ (MISSING DNS RECORD)

## Verification Commands
After updating DNS records, verify resolution:
```bash
# Test working records
dig +short api.korenet.cloud
dig +short hooks.korenet.cloud

# Test missing records (should return 4.157.37.241 after adding)
dig +short vault.korenet.cloud  
dig +short admin.korenet.cloud
dig +short monitor.korenet.cloud
dig +short globalmesh.korenet.cloud
dig +short btc.korenet.cloud
dig +short ledger.korenet.cloud
dig +short korenow.korenet.cloud
dig +short cryptohost.korenet.cloud
dig +short payments.korenet.cloud
dig +short control.korenet.cloud
dig +short command.korenet.cloud
dig +short stripe.korenet.cloud
dig +short koretreasury.korenet.cloud
dig +short openbanking.korenet.cloud
dig +short settlement.korenet.cloud
dig +short auth.korenet.cloud
dig +short korevault.korenet.cloud
```

All should return: 4.157.37.241

## Azure Static IP Verification
Verify static IP configuration in Azure:
```bash
# List all static public IPs in AKS node resource group
az network public-ip list \
  --resource-group MC_korenetprod_akskoreneet_eastus \
  --query "[].{Name:name, IP:ipAddress, AllocationMethod:publicIpAllocationMethod, SKU:sku.name}" \
  --output table

# Check specific ingress IP details
az network public-ip show \
  --resource-group MC_korenetprod_akskoreneet_eastus \
  --name kubernetes-a07dfc8c0d11c43da8ed04bbeb5c4338 \
  --query "{IP:ipAddress, AllocationMethod:publicIpAllocationMethod, SKU:sku.name}"
```

## Comprehensive DNS Testing Script
Use the monitoring script: `/home/ubuntu/repos/KoreNet/scripts/monitor-dns-resolution.py`

## Troubleshooting
- DNS propagation can take up to 48 hours
- Use `nslookup` or `dig` to verify changes
- Clear local DNS cache if needed

## Important Notes
- DNS records are managed exclusively through GoDaddy
- Do not create Azure DNS zones as they will conflict with GoDaddy
- The IP 4.236.240.87 shown in older documentation is outdated (replaced by 4.157.37.241)
- All korenet.cloud subdomains must use the same IP for proper ingress routing
- All Azure Standard SKU public IPs are static by default and cannot be changed to dynamic
- Primary ingress IP is managed by ingress-nginx LoadBalancer service in AKS
- IP resource name in Azure: kubernetes-a07dfc8c0d11c43da8ed04bbeb5c4338
