# GoDaddy DNS Setup Guide for KoreNet

## Overview
This guide provides step-by-step instructions for configuring DNS A records in GoDaddy for all KoreNet subdomains.

## Required DNS A Records
All subdomains must point to the Kubernetes ingress controller IP: **4.236.240.87**

### Core Services (Priority 1)
- api.korenet.cloud → 4.236.240.87 ✅ (Already working)
- vault.korenet.cloud → 4.236.240.87 ❌ (Missing)
- admin.korenet.cloud → 4.236.240.87 ❌ (Missing)
- monitor.korenet.cloud → 4.236.240.87 ❌ (Missing)

### Payment & Banking Services (Priority 2)
- hooks.korenet.cloud → 4.236.240.87 ✅ (Already working)
- openbanking.korenet.cloud → 4.236.240.87 ❌ (Missing)
- settlement.korenet.cloud → 4.236.240.87 ❌ (Missing)
- payments.korenet.cloud → 4.236.240.87 ❌ (Missing)
- auth.korenet.cloud → 4.236.240.87 ❌ (Missing)

### Infrastructure Services (Priority 3)
- control.korenet.cloud → 4.236.240.87 ❌ (Missing)
- command.korenet.cloud → 4.236.240.87 ❌ (Missing)
- globalmesh.korenet.cloud → 4.236.240.87 ❌ (Missing)
- btc.korenet.cloud → 4.236.240.87 ❌ (Missing)
- ledger.korenet.cloud → 4.236.240.87 ❌ (Missing)

### Additional Services (Priority 4)
- korenow.korenet.cloud → 4.236.240.87 ❌ (Missing)
- cryptohost.korenet.cloud → 4.236.240.87 ❌ (Missing)
- stripe.korenet.cloud → 4.236.240.87 ❌ (Missing)
- koretreasury.korenet.cloud → 4.236.240.87 ❌ (Missing)
- korevault.korenet.cloud → 4.236.240.87 ❌ (Missing)

## Step-by-Step GoDaddy Configuration

### 1. Access GoDaddy DNS Management
1. Log in to your GoDaddy account
2. Navigate to "My Products"
3. Find "korenet.cloud" domain
4. Click "DNS" or "Manage DNS"

### 2. Add A Records
For each missing subdomain:

1. Click "Add" button
2. Select record type: **A**
3. Enter subdomain name (e.g., "vault" for vault.korenet.cloud)
4. Enter IP address: **4.236.240.87**
5. Set TTL: **600** (10 minutes for faster propagation)
6. Click "Save"

### 3. Batch Configuration Template
Copy and paste this configuration for quick setup:

```
Record Type: A
Name: vault
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: admin
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: monitor
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: openbanking
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: settlement
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: payments
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: auth
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: control
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: command
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: globalmesh
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: btc
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: ledger
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: korenow
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: cryptohost
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: stripe
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: koretreasury
Value: 4.236.240.87
TTL: 600

Record Type: A
Name: korevault
Value: 4.236.240.87
TTL: 600
```

## Verification Commands

After adding DNS records, wait 10-60 minutes for propagation, then test:

```bash
# Test critical services first
dig +short api.korenet.cloud
dig +short vault.korenet.cloud
dig +short admin.korenet.cloud
dig +short monitor.korenet.cloud

# Test all services
for subdomain in api vault admin monitor openbanking settlement payments auth control command globalmesh btc ledger korenow cryptohost stripe koretreasury korevault hooks; do
  echo "Testing $subdomain.korenet.cloud..."
  dig +short $subdomain.korenet.cloud
done
```

All should return: **4.236.240.87**

## Automated Monitoring

Use the DNS monitoring script to verify configuration:

```bash
cd /home/ubuntu/repos/KoreNet
python3 Scripts/monitor-dns-resolution.py
```

## Troubleshooting

### DNS Not Propagating
- Wait up to 48 hours for full global propagation
- Clear local DNS cache: `sudo systemctl flush-dns` (Linux)
- Test from different networks/locations

### Wrong IP Address
- Verify the A record value is exactly: 4.236.240.87
- Check for conflicting CNAME records
- Ensure no Azure DNS zones exist for korenet.cloud

### SSL Certificate Issues
- DNS must resolve before SSL certificates work
- Wildcard certificates from Azure Key Vault cover all subdomains
- Verify ingress controller is using correct TLS secrets

## Important Notes

- **Do NOT create Azure DNS zones** - they will conflict with GoDaddy
- All subdomains must use the same IP (4.236.240.87)
- TTL of 600 seconds allows faster updates during setup
- Consider increasing TTL to 3600 after stable operation
- Monitor DNS resolution regularly using the provided script

## Support

If DNS issues persist after following this guide:
1. Run the monitoring script for detailed diagnostics
2. Check Kubernetes ingress controller status
3. Verify Azure Load Balancer configuration
4. Contact GoDaddy support for DNS propagation issues
