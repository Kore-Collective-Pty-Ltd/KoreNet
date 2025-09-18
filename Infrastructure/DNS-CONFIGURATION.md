# KoreNet DNS Configuration Guide

## Overview
KoreNet DNS is managed through GoDaddy (not Azure DNS) to prevent conflicts. All korenet.cloud subdomains must point to the production Kubernetes ingress controller IP.

## Current Production IP
**Ingress Controller IP: 4.236.240.87**

## Required DNS A Records (GoDaddy)
Configure the following A records in GoDaddy DNS management:

### Core Services
- api.korenet.cloud → 4.236.240.87
- vault.korenet.cloud → 4.236.240.87  
- admin.korenet.cloud → 4.236.240.87
- monitor.korenet.cloud → 4.236.240.87
- settlement.korenet.cloud → 4.236.240.87
- openbanking.korenet.cloud → 4.236.240.87

### Additional Services
- hooks.korenet.cloud → 4.236.240.87 ✅ (WORKING)
- control.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- command.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- payments.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- auth.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- koretreasury.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- watchdog.korenet.cloud → 4.236.240.87
- doctor.korenet.cloud → 4.236.240.87
- explorer.korenet.cloud → 4.236.240.87
- bridge.korenet.cloud → 4.236.240.87
- chain.korenet.cloud → 4.236.240.87
- governance.korenet.cloud → 4.236.240.87
- compliance.korenet.cloud → 4.236.240.87
- btc.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)

### Critical Missing DNS Records (NXDOMAIN)
The following subdomains are configured in Kubernetes ingress but missing DNS A records:
- vault.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- admin.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- monitor.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- globalmesh.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- ledger.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- korenow.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- cryptohost.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- stripe.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- korevault.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- openbanking.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)
- settlement.korenet.cloud → 4.236.240.87 ❌ (MISSING DNS RECORD)

## Verification Commands
After updating DNS records, verify resolution:
```bash
# Test working records
dig +short api.korenet.cloud
dig +short hooks.korenet.cloud

# Test missing records (should return 4.236.240.87 after adding)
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

All should return: 4.236.240.87

## Comprehensive DNS Testing Script
Use the monitoring script: `/home/ubuntu/repos/KoreNet/scripts/monitor-dns-resolution.py`

## Troubleshooting
- DNS propagation can take up to 48 hours
- Use `nslookup` or `dig` to verify changes
- Clear local DNS cache if needed

## Important Notes
- DNS records are managed exclusively through GoDaddy
- Do not create Azure DNS zones as they will conflict with GoDaddy
- The IP 4.156.27.147 shown in older documentation is outdated
- All korenet.cloud subdomains must use the same IP for proper ingress routing
