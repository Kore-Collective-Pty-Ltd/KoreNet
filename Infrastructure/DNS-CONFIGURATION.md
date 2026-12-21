# KoreNet DNS Configuration Guide

## Overview
KoreNet DNS is managed through Azure Public DNS zones. All korenet.cloud subdomains point to the production Kubernetes ingress controller IP.

## Current Production IPs
**Verified public app front door: 52.226.139.55**

This is the currently verified public endpoint for:
- api.korenet.cloud
- korenation.korenet.cloud
- rrr.korenet.cloud
- sahara.korenet.cloud

**Stale DNS target observed in live resolution: 20.36.34.132**

That address currently returns `503` for `api.korenet.cloud` and `404` for the named app hosts above, so it should not remain the authoritative A-record target for those services.

> **IMPORTANT**: Do not treat a single historic IP as authoritative for every public host.
> The verified working public front door for the app hosts above is `52.226.139.55`.

## DNS A Records (Azure DNS)
The following A records are configured in Azure DNS (resource group: korenetprod, zone: korenet.cloud):

### Verified Public App Hosts
- api.korenet.cloud → 52.226.139.55
- korenation.korenet.cloud → 52.226.139.55
- rrr.korenet.cloud → 52.226.139.55
- sahara.korenet.cloud → 52.226.139.55

### Pending Verification / Redeploy
- credential-lifecycle.korenet.cloud → ingress host should be maintained in Azure DNS, but current public probes return `404` across all known candidate front doors. Apply the Helm chart fix and redeploy before treating this host as live.

### Historical / Other Records
- @ (root) → managed separately
- vault.korenet.cloud → managed separately
- admin.korenet.cloud → managed separately
- monitor.korenet.cloud → managed separately
- settlement.korenet.cloud → managed separately
- openbanking.korenet.cloud → managed separately

### Additional Services
- hooks.korenet.cloud → verify before update
- control.korenet.cloud → verify before update
- command.korenet.cloud → verify before update
- payments.korenet.cloud → verify before update
- quest.korenet.cloud → verify before update
- koretreasury.korenet.cloud → verify before update
- sentinel.korenet.cloud → verify before update
- governance.korenet.cloud → verify before update
- compliance.korenet.cloud → verify before update
- bitcoin.korenet.cloud → verify before update
- btc.korenet.cloud → verify before update
- globalmesh.korenet.cloud → verify before update
- korehq.korenet.cloud → verify before update
- one.korenet.cloud → verify before update
- bastion.korenet.cloud → verify before update
- benjii.korenet.cloud → verify before update
- crypto.korenet.cloud → verify before update
- cryptohost.korenet.cloud → verify before update
- explorer.korenet.cloud → verify before update
- korechain.korenet.cloud → verify before update
- mail.korenet.cloud → verify before update
- www.korenet.cloud → verify before update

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

Verified app hosts should return: 52.226.139.55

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
