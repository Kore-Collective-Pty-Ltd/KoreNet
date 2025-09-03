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
- hooks.korenet.cloud → 4.236.240.87
- control.korenet.cloud → 4.236.240.87
- command.korenet.cloud → 4.236.240.87
- payments.korenet.cloud → 4.236.240.87
- auth.korenet.cloud → 4.236.240.87
- koretreasury.korenet.cloud → 4.236.240.87
- watchdog.korenet.cloud → 4.236.240.87
- doctor.korenet.cloud → 4.236.240.87
- explorer.korenet.cloud → 4.236.240.87
- bridge.korenet.cloud → 4.236.240.87
- chain.korenet.cloud → 4.236.240.87
- governance.korenet.cloud → 4.236.240.87
- compliance.korenet.cloud → 4.236.240.87
- btc.korenet.cloud → 4.236.240.87

## Verification Commands
After updating DNS records, verify resolution:
```bash
dig +short api.korenet.cloud
dig +short vault.korenet.cloud  
dig +short admin.korenet.cloud
dig +short monitor.korenet.cloud
```

All should return: 4.236.240.87

## Troubleshooting
- DNS propagation can take up to 48 hours
- Use `nslookup` or `dig` to verify changes
- Clear local DNS cache if needed

## Important Notes
- DNS records are managed exclusively through GoDaddy
- Do not create Azure DNS zones as they will conflict with GoDaddy
- The IP 4.156.27.147 shown in older documentation is outdated
- All korenet.cloud subdomains must use the same IP for proper ingress routing
