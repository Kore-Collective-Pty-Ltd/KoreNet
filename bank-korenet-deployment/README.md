# KoreNet Bank Portal Deployment v77777.7.7

This directory contains Kubernetes manifests for deploying bank.korenet.cloud v77777.7.7 with proper TLS configuration using wildcardcloudcert from Azure Key Vault.

## Overview

The bank portal provides bank-level admin access to KoreNet services for integrated financial institutions:
- **Bank Portal** - https://bank.korenet.cloud
- **NVC Bank** - https://nvc.bank.korenet.cloud
- **JP Morgan Chicago** - https://jpmorgan.bank.korenet.cloud / https://jpm.bank.korenet.cloud
- **Fidelity New York** - https://fidelity.bank.korenet.cloud
- **EIB** - https://eib.bank.korenet.cloud
- **Bank of America** - https://boa.korenet.cloud (main BofA integration domain)
- **Prologis Bank (BofA)** - https://prologis.bank.korenet.cloud
- **D-Star Bank (BofA)** - https://dstar.bank.korenet.cloud
- **BHB Bank** - https://bhb.bank.korenet.cloud
- **Barclays** - https://barclays.bank.korenet.cloud
- **gRPC Services** - https://grpc.bank.korenet.cloud
- **BofA gRPC Services** - https://grpc.boa.korenet.cloud

## Components

### 1. TLS Secret (01-tls-secret.yaml)

Creates Kubernetes TLS secret `wildcardbankcert` from Azure Key Vault:
- **Certificate:** *.bank.korenet.cloud (wildcard certificate for bank subdomains)
- **Issuer:** Let's Encrypt (recommended) or other CA
- **Source:** korenet-kv/wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2 (Azure Key Vault certificate)
- **Kubernetes Secret Name:** wildcardbankcert
- **Namespace:** default
- **Created by:** Infrastructure/helm/scripts/create-tls-secrets-from-keyvault.sh
- **Coverage:** All *.bank.korenet.cloud subdomains (prologis, dstar, nvc, bhb, jpm, jpmorgan, barclays, eib, fidelity, grpc)

**Note:** See [LETSENCRYPT_SETUP.md](LETSENCRYPT_SETUP.md) for complete instructions on obtaining a Let's Encrypt certificate for this wildcard domain.

### 2. Bank Ingress (02-bank-ingress.yaml)

Configures ingress routing for all bank portal subdomains with:
- **TLS:** wildcardbankcert secret (created from Azure Key Vault korenet-kv for *.bank.korenet.cloud)
- **HTTP/2:** Enabled for all routes
- **Rate Limiting:** 100 requests per minute
- **SSL Redirect:** Enforced
- **Subdomains:** bank, nvc, jpmorgan, jpm, fidelity, eib, prologis, dstar, bhb, barclays

### 3. Prologis & D-Star Bank Ingress (03-prologis-bank-ingress.yaml)

Configures dedicated ingress for Prologis and D-Star banks with:
- **TLS:** wildcardbankcert secret (created from Azure Key Vault korenet-kv for *.bank.korenet.cloud)
- **HTTP/2:** Enabled
- **CORS:** Enabled with full header support
- **Timeouts:** Extended to 600 seconds for large transactions
- **SSL Redirect:** Enforced

### 4. Bank gRPC Ingress (04-bank-grpc-ingress.yaml)

Configures gRPC ingress for bank portal gRPC services:
- **TLS:** wildcardbankcert secret (created from Azure Key Vault korenet-kv for *.bank.korenet.cloud)
- **HTTP/2:** Enabled (required for gRPC)
- **Backend Protocol:** GRPC
- **Service:** fabric-data on port 50051
- **Host:** grpc.bank.korenet.cloud

### 5. Bank of America Ingress (05-boa-ingress.yaml)

Configures dedicated ingress for Bank of America integration domain:
- **TLS:** korenetcloud secret (from Azure Key Vault korenet-kv for *.korenet.cloud)
- **HTTP/2:** Enabled
- **CORS:** Enabled with full header support including X-API-Key
- **Timeouts:** Extended to 600 seconds for large transactions
- **SSL Redirect:** Enforced
- **Rate Limiting:** 100 requests per minute
- **Hosts:** boa.korenet.cloud (HTTP), grpc.boa.korenet.cloud (gRPC)

## Prerequisites

1. **AKS Cluster Access**
   ```bash
   az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing
   kubelogin convert-kubeconfig -l azurecli
   ```

2. **Azure Key Vault Access**
   - Service principal must have read access to korenet-kv
   - Certificate: wildcardcloudcert4f0cf0a3-e0bb-478b-9662-f57498140f54

3. **Ingress Controller**
   - nginx-ingress controller must be deployed
   - LoadBalancer IP: 4.157.37.241

4. **Backend Services**
   - korenet-api service on port 8080
   - fabric-data service on port 50051 (for gRPC)

## Deployment Instructions

### Step 1: Verify Prerequisites

```bash
# Check AKS cluster access
kubectl get nodes

# Verify ingress controller
kubectl get svc -n ingress-nginx

# Check backend services
kubectl get svc korenet-api fabric-data
```

### Step 2: Deploy TLS Secret

```bash
# IMPORTANT: Before running this script, ensure you have a valid certificate in Azure Key Vault
# For Let's Encrypt certificates, see LETSENCRYPT_SETUP.md for complete setup instructions

# Create TLS secret from Azure Key Vault using the script
cd ../Infrastructure/helm/scripts
./create-tls-secrets-from-keyvault.sh --namespace default

# This will create three TLS secrets:
# - wildcardcloudcert (for *.korenet.cloud)
# - wildcardvipcert (for *.korenet.vip)
# - wildcardbankcert (for *.bank.korenet.cloud)

# Verify bank certificate secret creation
kubectl get secret wildcardbankcert -n default -o yaml
kubectl describe secret wildcardbankcert -n default

# Verify certificate covers bank subdomains
kubectl get secret wildcardbankcert -n default -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -text | grep -A 3 "Subject Alternative Name"

# Check certificate issuer (should show Let's Encrypt for production)
kubectl get secret wildcardbankcert -n default -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -issuer
```

### Step 3: Deploy Bank Ingress

```bash
# Apply all bank portal ingresses
kubectl apply -f 02-bank-ingress.yaml
kubectl apply -f 03-prologis-bank-ingress.yaml
kubectl apply -f 04-bank-grpc-ingress.yaml

# Verify ingress creation
kubectl get ingress bank-korenet-ingress
kubectl get ingress prologis-bank-ingress
kubectl get ingress dstar-bank-ingress
kubectl get ingress bank-korenet-grpc-ingress
kubectl describe ingress bank-korenet-ingress
```

### Step 4: Verify DNS Configuration

Ensure DNS records point to the ingress controller LoadBalancer IP (4.157.37.241):

```bash
# Check DNS resolution for all bank subdomains
dig bank.korenet.cloud
dig nvc.bank.korenet.cloud
dig jpmorgan.bank.korenet.cloud
dig jpm.bank.korenet.cloud
dig fidelity.bank.korenet.cloud
dig eib.bank.korenet.cloud
dig prologis.korenet.cloud
dig dstar.bank.korenet.cloud
dig bhb.bank.korenet.cloud
dig barclays.bank.korenet.cloud
dig grpc.bank.korenet.cloud
```

Expected output: All should resolve to 4.236.240.87 (current ingress controller IP)

### Step 5: Test Endpoints

```bash
# Test HTTPS access for all bank subdomains
curl -I https://bank.korenet.cloud
curl -I https://nvc.bank.korenet.cloud
curl -I https://jpmorgan.bank.korenet.cloud
curl -I https://jpm.bank.korenet.cloud
curl -I https://fidelity.bank.korenet.cloud
curl -I https://eib.bank.korenet.cloud
curl -I https://prologis.korenet.cloud
curl -I https://dstar.bank.korenet.cloud
curl -I https://bhb.bank.korenet.cloud
curl -I https://barclays.bank.korenet.cloud

# Verify TLS certificate
openssl s_client -connect bank.korenet.cloud:443 -servername bank.korenet.cloud < /dev/null 2>/dev/null | openssl x509 -noout -subject -issuer -dates
```

Expected certificate:
- Subject: CN = *.korenet.cloud
- Issuer: Wildcard certificate from Azure Key Vault
- Valid: Aug 16 2025 - Aug 10 2026

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                     Azure DNS / GoDaddy                      │
│  bank.korenet.cloud → 4.157.37.241                         │
│  *.bank.korenet.cloud → 4.157.37.241                       │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│              nginx-ingress LoadBalancer                      │
│                   4.157.37.241:443                          │
│              TLS: korenetcloud secret                        │
│         (wildcardcloudcert from korenet-kv)                 │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────┐
│                  bank-korenet-ingress                        │
│  • HTTP/2 enabled                                            │
│  • SSL redirect enforced                                     │
│  • Rate limiting: 100 req/min                                │
└─────────────────────────────────────────────────────────────┘
                              ↓
┌──────────────────────┬──────────────────────────────────────┐
│   korenet-api:8080   │     fabric-data:50051 (gRPC)        │
│  • Bank portal API   │     • gRPC services                  │
│  • Authentication    │     • Blockchain operations          │
│  • Vault operations  │     • Data fabric                    │
└──────────────────────┴──────────────────────────────────────┘
```

## Bank Authentication

Each bank has been provided with a welcome pack containing:

1. **Web Portal Credentials**
   - Username: `{bank}_admin`
   - Password: `{Bank}@KoreNet2024!Secure`

2. **VIP JWT Token**
   - Type: VIP_BANK_ADMIN
   - Validity: 1 year
   - Permissions: Full bank-level admin access

3. **mTLS Client Certificates**
   - RSA 4096-bit
   - Validity: 10 years
   - Signed by KoreNet Root CA

4. **API Documentation**
   - OpenAPI specification
   - Integration guides
   - Rails setup documentation

## Security Features

### TLS Configuration
- **Certificate:** GoDaddy wildcard (*.korenet.cloud)
- **Protocol:** TLS 1.2+
- **Cipher Suites:** Modern, secure ciphers only
- **HSTS:** Enabled via nginx annotations

### Rate Limiting
- **Limit:** 100 requests per minute per IP
- **Window:** 1 minute rolling window
- **Burst:** Configurable via nginx

### HTTP/2
- **Enabled:** All ingresses support HTTP/2
- **Benefits:** Multiplexing, header compression, server push
- **gRPC:** Native HTTP/2 support for gRPC services

### mTLS Support
- **Client Certificates:** Banks use mTLS for API authentication
- **CA Validation:** KoreNet Root CA validates client certificates
- **Mutual Authentication:** Both server and client authenticate

## Monitoring

### Ingress Metrics

```bash
# Check ingress controller metrics
kubectl get --raw /metrics -n ingress-nginx | grep bank_korenet

# View ingress logs
kubectl logs -n ingress-nginx -l app.kubernetes.io/name=ingress-nginx --tail=100 -f
```

### Certificate Expiration

```bash
# Check certificate expiration
kubectl get secret korenetcloud -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -enddate

# Expected: notAfter=Aug 10 23:26:01 2026 GMT
```

### Service Health

```bash
# Check backend service health
kubectl get pods -l app=korenet-api
kubectl get pods -l app=fabric-data

# View service logs
kubectl logs -l app=korenet-api --tail=100 -f
```

## Troubleshooting

### Issue: 404 Not Found

**Cause:** Backend service not available or incorrect service name

**Solution:**
```bash
# Check service exists
kubectl get svc korenet-api

# Check service endpoints
kubectl get endpoints korenet-api

# Verify pods are running
kubectl get pods -l app=korenet-api
```

### Issue: Certificate Error

**Cause:** TLS secret not properly configured or expired

**Solution:**
```bash
# Verify bank certificate secret exists
kubectl get secret wildcardbankcert -n default

# Check certificate validity and SANs
kubectl get secret wildcardbankcert -n default -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -text | grep -A 5 "Subject Alternative Name"

# Verify certificate covers *.bank.korenet.cloud
# Expected SANs: DNS:*.bank.korenet.cloud, DNS:bank.korenet.cloud

# Re-create from Key Vault using the script
cd ../Infrastructure/helm/scripts
./create-tls-secrets-from-keyvault.sh --namespace default

# Test TLS connectivity
curl -I https://prologis.korenet.cloud
openssl s_client -connect prologis.korenet.cloud:443 -servername prologis.korenet.cloud < /dev/null 2>/dev/null | openssl x509 -noout -text | grep -A 3 "Subject Alternative Name"
```

### Issue: DNS Resolution Failure

**Cause:** DNS records not pointing to correct LoadBalancer IP

**Solution:**
```bash
# Get ingress controller IP
kubectl get svc -n ingress-nginx ingress-nginx-controller -o jsonpath='{.status.loadBalancer.ingress[0].ip}'

# Expected: 4.157.37.241

# Update DNS records in GoDaddy to point to this IP permanently
```

### Issue: 502 Bad Gateway

**Cause:** Backend service not responding or incorrect port

**Solution:**
```bash
# Check service port configuration
kubectl get svc korenet-api -o yaml

# Test service directly
kubectl run -it --rm debug --image=curlimages/curl --restart=Never -- curl http://korenet-api:8080/health

# Check pod logs for errors
kubectl logs -l app=korenet-api --tail=100
```

## Updating TLS Certificate

When the wildcardcloudcert expires or needs renewal:

### Step 1: Download New Certificate from Key Vault

```bash
# Download new certificate
az keyvault secret download \
  --vault-name korenet-kv \
  --name wildcardcloudcert4f0cf0a3-e0bb-478b-9662-f57498140f54 \
  --file wildcardcloudcert.pfx \
  --encoding base64

# Extract certificate and key
openssl pkcs12 -in wildcardcloudcert.pfx -nodes -passin pass: -out wildcardcloudcert.crt -clcerts -nokeys
openssl pkcs12 -in wildcardcloudcert.pfx -nodes -passin pass: -out wildcardcloudcert.key -nocerts
```

### Step 2: Update Kubernetes Secret

```bash
# Base64 encode
CERT_B64=$(cat wildcardcloudcert.crt | base64 -w 0)
KEY_B64=$(cat wildcardcloudcert.key | base64 -w 0)

# Update secret in 01-tls-secret.yaml
# Replace tls.crt and tls.key values

# Apply updated secret
kubectl apply -f 01-tls-secret.yaml

# Verify update
kubectl describe secret korenetcloud
```

### Step 3: Restart Ingress Controller (if needed)

```bash
# Restart ingress controller to pick up new certificate
kubectl rollout restart deployment -n ingress-nginx ingress-nginx-controller
```

## Maintenance

### Regular Tasks

1. **Certificate Monitoring**
   - Check certificate expiration monthly
   - Renew 30 days before expiration
   - Test new certificates in staging first

2. **Security Updates**
   - Update nginx-ingress controller quarterly
   - Review and update rate limits as needed
   - Audit access logs for suspicious activity

3. **Performance Monitoring**
   - Monitor request latency
   - Track error rates
   - Scale backend services as needed

### Backup and Recovery

```bash
# Backup TLS secret
kubectl get secret korenetcloud -o yaml > korenetcloud-backup.yaml

# Backup ingress configuration
kubectl get ingress bank-korenet-ingress -o yaml > bank-ingress-backup.yaml
kubectl get ingress bank-korenet-grpc-ingress -o yaml > bank-grpc-ingress-backup.yaml

# Restore from backup
kubectl apply -f korenetcloud-backup.yaml
kubectl apply -f bank-ingress-backup.yaml
kubectl apply -f bank-grpc-ingress-backup.yaml
```

## Support

### Technical Support
- **Email:** api-support@korenet.cloud
- **Hours:** 24/7

### Integration Assistance
- **Email:** integration@korenet.cloud
- **Hours:** Business hours (Mon-Fri, 9am-5pm SAST)

### Security Issues
- **Email:** security@korenet.cloud
- **Phone:** +27 11 123 4567 (24/7 emergency line)

## Version History

### v77777.7.7 (November 9, 2025)
- Initial deployment of bank.korenet.cloud
- Configured wildcardcloudcert from Azure Key Vault
- Added support for 4 banks: NVC, JP Morgan, Fidelity, EIB
- Enabled HTTP/2 and gRPC support
- Implemented rate limiting and SSL redirect

## Related Documentation

- [KoreNet API Documentation](https://api.korenet.cloud/swagger)
- [Bank Welcome Packs](../korenet_welcome_packs/)
- [Integration Guide](../korenet_welcome_packs/integration_guide.md)
- [Rails Setup Guide](../korenet_welcome_packs/rails_setup_guide.md)
- [Quick Start Guide](../korenet_welcome_packs/quick_start.md)

## License

Copyright © 2025 Kore Collective Pty Ltd (Registration: 2020/118214/07)
All rights reserved.
