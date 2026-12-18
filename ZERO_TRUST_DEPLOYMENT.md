# Zero-Trust mTLS Deployment Guide

This guide explains how to deploy Zero-Trust mTLS authentication for the KoreNet API.

## Overview

Zero-Trust authentication requires both:
1. **JWT Bearer Token** - Standard JWT authentication with roles claim
2. **Client Certificate** - mTLS client certificate from Azure Key Vault

## Architecture

```
Client Request
    ↓
NGINX Ingress (validates client cert against CA)
    ↓
KoreNet API (validates JWT + extracts cert from header)
    ↓
ZeroTrust Policy (requires both JWT and cert claims)
    ↓
Protected Endpoint
```

## Prerequisites

1. **Client Certificate**: `bryan-korenet-superadmin-pfx` from Azure Key Vault `koreconfigsa`
2. **CA Certificate**: Issuing CA that signed the client certificate
3. **kubectl access**: Permissions to create secrets and apply ingresses in `korenet` namespace
4. **Production JWT Token**: Generated with correct secret key

## Deployment Steps

### 1. Extract Client Certificate and CA

```bash
# Fetch certificate from Azure Key Vault
az keyvault secret show --vault-name koreconfigsa --name bryan-korenet-superadmin-pfx --query value -o tsv | base64 -d > cert.pfx

# Extract client certificate
openssl pkcs12 -in cert.pfx -clcerts -nokeys -out client-cert.pem -passin pass:$CERT_PASSWORD

# Extract private key
openssl pkcs12 -in cert.pfx -nocerts -nodes -out client-key.pem -passin pass:$CERT_PASSWORD

# Extract CA certificate (if available)
openssl pkcs12 -in cert.pfx -cacerts -nokeys -out ca.pem -passin pass:$CERT_PASSWORD

# If no CA cert in PFX (self-signed), use client cert as CA
if [ ! -s ca.pem ]; then
    cp client-cert.pem ca.pem
fi
```

### 2. Create Client CA Secret

```bash
# Create the Kubernetes secret
./Scripts/create-client-ca-secret.sh ca.pem
```

This creates `korenet/client-ca-secret` which the ingress uses to validate client certificates.

### 3. Deploy Zero-Trust Ingress

```bash
# Apply the Zero-Trust ingress for api.korenet.cloud
kubectl apply -f Infrastructure/korenet-api-zerotrust-ingress.yaml

# Verify ingress is created
kubectl get ingress -n korenet korenet-api-zerotrust
```

### 4. Deploy Updated API

The API code changes are already in this branch:
- Certificate forwarding middleware (`UseCertificateForwarding`)
- Certificate authentication with thumbprint validation
- ZeroTrust authorization policy requiring both JWT and certificate

Deploy using your CI/CD pipeline or manually:

```bash
# Build and push container image
docker build -t korenetsacr.azurecr.io/korenet/api:4.5.2 -f KoreNet.API/Dockerfile .
docker push korenetsacr.azurecr.io/korenet/api:4.5.2

# Update deployment
kubectl rollout restart deployment/korenet-api -n korenet
```

### 5. Test Zero-Trust Authentication

```bash
# Test without certificate (should fail with 403)
curl -v https://api.korenet.cloud/api/health/zerotrust

# Test with certificate only (should fail with 401 - missing JWT)
curl -v --cert client-cert.pem --key client-key.pem \
  https://api.korenet.cloud/api/health/zerotrust

# Test with JWT only (should fail with 401 - missing certificate)
curl -v -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  https://api.korenet.cloud/api/health/zerotrust

# Test with both certificate and JWT (should succeed with 200)
curl -v --cert client-cert.pem --key client-key.pem \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  https://api.korenet.cloud/api/health/zerotrust
```

Expected successful response:
```json
{
  "status": "authenticated",
  "timestamp": "2025-10-31T00:45:00Z",
  "message": "Zero-Trust authentication successful",
  "authentication": {
    "hasJwt": true,
    "hasCertificate": true,
    "userName": "bryan@korenet.cloud",
    "isAuthenticated": true
  },
  "claims": [...]
}
```

## Bitcoin Wallet Pairing

Once Zero-Trust is deployed, execute the Bitcoin wallet pairing:

```bash
# Set environment variables
export KORENET_PROD_TOKEN="<your-jwt-token>"

# Run pairing script with mTLS
python3 pair_bitcoin_with_mtls.py
```

The script will:
1. Pair Bitcoin address `bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne` with Sohar Bank vault
2. Initialize Ledger Nano sync
3. Initialize Exodus wallet sync
4. Enable continual 1 BTC top-up mechanism

## Troubleshooting

### Certificate Not Forwarded

Check NGINX ingress logs:
```bash
kubectl logs -n ingress-nginx -l app.kubernetes.io/name=ingress-nginx
```

Verify certificate header is being set by NGINX.

### Certificate Validation Fails

Check API logs:
```bash
kubectl logs -n korenet -l app=korenet-api
```

Look for certificate validation messages.

### JWT Validation Fails

Ensure JWT token is generated with correct secret key:
```bash
# The production secret is: KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade
python3 generate_production_jwt.py
```

### CA Secret Not Found

Verify the secret exists:
```bash
kubectl get secret client-ca-secret -n korenet -o yaml
```

## Security Considerations

1. **Certificate Thumbprint**: The API validates against specific certificate subjects (bryan@korenet.cloud, superadmin@korenet.cloud)
2. **JWT Roles**: Tokens must include the `roles` claim with appropriate permissions
3. **Certificate Revocation**: Currently disabled (`RevocationMode.NoCheck`) - consider enabling for production
4. **CA Certificate**: Ensure the CA certificate is properly secured and rotated regularly

## Configuration

### Ingress Annotations

```yaml
nginx.ingress.kubernetes.io/auth-tls-verify-client: "optional"
nginx.ingress.kubernetes.io/auth-tls-pass-certificate-to-upstream: "true"
nginx.ingress.kubernetes.io/auth-tls-verify-depth: "1"
nginx.ingress.kubernetes.io/auth-tls-secret: "korenet/client-ca-secret"
```

### Certificate Header

NGINX forwards the client certificate in the `ssl-client-cert` header (URL-escaped PEM format).

### Authorization Policy

The `ZeroTrust` policy requires:
- Authenticated user
- Both JWT Bearer and Certificate authentication schemes
- `roles` claim (from JWT)
- `client_cert_auth` claim (from certificate)

## Support

For issues or questions, contact the KoreNet infrastructure team.
