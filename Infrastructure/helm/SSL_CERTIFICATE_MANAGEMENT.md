# SSL Certificate Management - KoreNet Infrastructure

## Overview
KoreNet uses a hybrid SSL certificate management approach that supports both Azure Key Vault automation and manual certificate deployment. This document explains the current configuration and management procedures.

## Current SSL Certificate Status ✅
- **Certificate Type**: GoDaddy wildcard certificates for *.korenet.cloud (leaf + Go Daddy Secure Certificate Authority - G2 intermediate)
- **Validity**: August 19, 2025 to August 19, 2026
- **Deployment Method**: Manual import to Kubernetes TLS secrets
- **Canonical ingress TLS secret**: `wildcardcloudcert-fullchain` (`tls.crt` = `complete_chain.crt` PEM, leaf first)
- **Legacy secret** (leaf-only, do not use for new ingresses): `wildcardcloudcert`
- **Ingress Configuration**: All `*.korenet.cloud` ingresses must reference `wildcardcloudcert-fullchain`
- **CRM / NCD / API hosts**: `crm.korenet.cloud`, `ncd.korenet.cloud`, and `api.korenet.cloud` use `ops/ingress/*.yaml` manifests and `wildcardcloudcert-fullchain` (never `letsencrypt-prod` or leaf-only `wildcardcloudcert`)

### Browser shows "Not secure" on CRM / NCD

**Cause:** Ingress still references `wildcard-korenet-cloud-tls` (or `korenetcloud`) containing a **Kore Collective Root CA** (private) certificate. Browsers only trust public CAs (GoDaddy).

**Fix (AKS):**

```bash
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
bash Infrastructure/scripts/fix-insecure-crm-ncd-tls.sh
```

**Lock-in:** Kyverno policy `Infrastructure/k8s/policies/ingress-godaddy-tls-enforce.yaml`, CI `Scripts/lint-ingress-tls-godaddy.sh`.

### Sync full chain to all namespaces
```bash
# Requires kubectl + repo-root complete_chain.crt + key from KV/cache
bash Infrastructure/scripts/sync-godaddy-wildcard-fullchain-tls.sh

# Patch live ingresses still on legacy secret names
pwsh k8s/Patch-AllIngressesTlsCert.ps1
```

## Certificate Deployment Methods

### Method 1: Azure Key Vault (Automated)
**Key Vault**: korenet-kv
**Certificates**: wildcardcloudcert, wildcardvipcert
**Script**: `Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh`

```bash
# Deploy certificates from Key Vault
export TLS_PFX_PASSWORD=""  # Empty password for KoreNet wildcard certificates
bash Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh korenet-kv wildcardcloudcert wildcardvipcert "" korenet korenet-api-tls paylockx-monitor-tls
```

### Method 2: Manual Certificate Import (Current)
**Status**: Currently active and functional
**TLS Secrets**: Manually created Kubernetes secrets
**Certificates**: Valid GoDaddy wildcard certificates

```bash
# Check current certificate status
kubectl get secret korenet-api-tls -n korenet -o yaml
kubectl get secret korenet-api-tls -n korenet -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -text
```

## SSL Certificate Status Verification

### Quick Status Check
```bash
# Run comprehensive SSL status check
bash Infrastructure/helm/scripts/ssl-certificate-manager.sh korenet korenet-kv
```

### Manual Verification Commands
```bash
# Check TLS secrets
kubectl get secrets -n korenet | grep tls

# Verify certificate validity
kubectl get secret korenet-api-tls -n korenet -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -dates

# Test SSL functionality via LoadBalancer IP
LB_IP=$(kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}')
curl -k -H "Host: api.korenet.cloud" https://$LB_IP -I
```

## Ingress Configuration
All KoreNet services use the following TLS configuration:

```yaml
spec:
  tls:
  - hosts:
    - api.korenet.cloud
    - vault.korenet.cloud
    - admin.korenet.cloud
    - monitor.korenet.cloud
    secretName: korenet-api-tls
```

**LoadBalancer IP**: 4.236.240.87 (current production IP)

## DNS and SSL Relationship

### Current Status
- **SSL Certificates**: ✅ Working correctly
- **DNS Resolution**: ⚠️ Incomplete migration from Azure to GoDaddy
- **Direct IP Access**: ✅ SSL functional via LoadBalancer IP with Host headers
- **Domain Access**: ❌ Blocked by DNS resolution failures

### DNS Migration Impact
The DNS migration from Azure to GoDaddy (August 15, 2025) affects domain resolution but not SSL certificate functionality. SSL certificates work correctly when accessed via direct IP with proper Host headers.

## Certificate Renewal Process

### Automated Renewal (Key Vault)
1. Import new certificates to korenet-kv Key Vault
2. Set TLS_PFX_PASSWORD environment variable
3. Run production deployment script
4. Verify certificate deployment

### Manual Renewal
1. Obtain new wildcard certificates from GoDaddy
2. Create Kubernetes TLS secrets manually
3. Verify ingress configurations reference correct secrets
4. Test SSL functionality

## Troubleshooting

### Common Issues
1. **DNS Resolution Failures**: Not an SSL issue - wait for DNS propagation
2. **Certificate Expiration**: Monitor expiry dates and renew before August 19, 2026
3. **Key Vault Access**: Ensure Azure authentication and proper permissions
4. **TLS Secret Missing**: Deploy using either Key Vault or manual method

### Verification Steps
1. Check TLS secret existence: `kubectl get secret korenet-api-tls -n korenet`
2. Verify certificate validity: Check expiration dates and domain coverage
3. Test SSL via IP: Use LoadBalancer IP with Host headers
4. Monitor ingress status: Ensure proper TLS configuration

## Security Considerations
- **Certificate Storage**: Certificates stored securely in Kubernetes secrets
- **Key Vault Integration**: Automated deployment with proper authentication
- **Password Management**: Empty password for current KoreNet certificates
- **Access Control**: Proper RBAC for certificate management operations

## Monitoring and Maintenance
- **Certificate Expiry**: Monitor expiration dates (current: August 19, 2026)
- **TLS Secret Status**: Regular verification of Kubernetes secrets
- **Ingress Health**: Monitor SSL termination functionality
- **DNS Resolution**: Track DNS propagation progress for domain access

## Contact and Support
For SSL certificate issues:
1. Run ssl-certificate-manager.sh for comprehensive status
2. Check DNS migration status if domains are inaccessible
3. Verify Azure Key Vault access for automated deployment
4. Review ingress configurations for proper TLS setup
