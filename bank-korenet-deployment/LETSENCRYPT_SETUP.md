# Let's Encrypt Certificate Setup for *.bank.korenet.cloud

This guide explains how to obtain a Let's Encrypt wildcard certificate for `*.bank.korenet.cloud` and import it into Azure Key Vault for use with KoreNet bank ingresses.

## Prerequisites

- Azure CLI installed and authenticated
- Access to Azure DNS zone for `korenet.cloud` (or `bank.korenet.cloud`)
- Certbot installed (or another ACME client)
- OpenSSL installed
- Access to Azure Key Vault `korenet-kv`

## Overview

The bank ingresses require a wildcard certificate covering `*.bank.korenet.cloud`. The current setup uses a self-signed certificate as a placeholder. This guide shows how to replace it with a Let's Encrypt certificate.

**Important**: Wildcard certificates from Let's Encrypt require DNS-01 challenge validation, which means you need control over the DNS zone for `korenet.cloud`.

## Step 1: Verify DNS Configuration

First, verify that Azure DNS is managing the `korenet.cloud` zone:

```bash
# List Azure DNS zones
az network dns zone list --output table

# Check nameservers for korenet.cloud
dig korenet.cloud NS

# Verify bank.korenet.cloud resolves correctly
dig bank.korenet.cloud A
```

Expected: You should see Azure nameservers and the domain should resolve to `4.236.240.87` (the AKS ingress controller IP).

## Step 2: Obtain Let's Encrypt Certificate

### Option A: Automated with Azure DNS Plugin (Recommended)

Install the Azure DNS plugin for certbot:

```bash
pip install certbot-dns-azure
```

Create Azure credentials file `azure.ini`:

```ini
dns_azure_sp_client_id = YOUR_CLIENT_ID
dns_azure_sp_client_secret = YOUR_CLIENT_SECRET
dns_azure_tenant_id = YOUR_TENANT_ID
dns_azure_subscription_id = YOUR_SUBSCRIPTION_ID
dns_azure_resource_group = YOUR_DNS_RESOURCE_GROUP
```

Set permissions:

```bash
chmod 600 azure.ini
```

Obtain the certificate:

```bash
certbot certonly \
  --dns-azure \
  --dns-azure-credentials azure.ini \
  -d "*.bank.korenet.cloud" \
  -d "bank.korenet.cloud" \
  --email your-email@korenet.cloud \
  --agree-tos \
  --non-interactive
```

### Option B: Manual DNS Challenge

If you prefer manual validation or don't have the Azure DNS plugin:

```bash
certbot certonly \
  --manual \
  --preferred-challenges dns \
  -d "*.bank.korenet.cloud" \
  -d "bank.korenet.cloud" \
  --email your-email@korenet.cloud \
  --agree-tos
```

Certbot will prompt you to create TXT records in your DNS zone. For each challenge:

1. Create a TXT record in Azure DNS:
   ```bash
   az network dns record-set txt add-record \
     --resource-group YOUR_DNS_RESOURCE_GROUP \
     --zone-name korenet.cloud \
     --record-set-name "_acme-challenge.bank" \
     --value "CHALLENGE_VALUE_FROM_CERTBOT"
   ```

2. Wait for DNS propagation (verify with `dig _acme-challenge.bank.korenet.cloud TXT`)

3. Press Enter in certbot to continue validation

After successful validation, certbot will save the certificate files to `/etc/letsencrypt/live/bank.korenet.cloud/`:
- `fullchain.pem` - Full certificate chain
- `privkey.pem` - Private key
- `cert.pem` - Certificate only
- `chain.pem` - Intermediate certificates

## Step 3: Convert to PFX Format

Azure Key Vault requires certificates in PFX (PKCS#12) format. The KoreNet deployment scripts expect an **empty password**.

```bash
# Navigate to the certificate directory
cd /etc/letsencrypt/live/bank.korenet.cloud/

# Convert to PFX with empty password
openssl pkcs12 -export \
  -out bank-letsencrypt.pfx \
  -inkey privkey.pem \
  -in fullchain.pem \
  -passout pass:
```

**Important**: The `-passout pass:` (with nothing after the colon) creates a PFX with an empty password, which matches the script's expectation of `PFX_PASSWORD=""`.

Verify the PFX was created correctly:

```bash
# Check PFX contents (should prompt for empty password - just press Enter)
openssl pkcs12 -in bank-letsencrypt.pfx -noout -info -passin pass:

# Verify certificate SANs
openssl pkcs12 -in bank-letsencrypt.pfx -clcerts -nokeys -passin pass: | openssl x509 -noout -text | grep -A 3 "Subject Alternative Name"
```

Expected output should show:
```
DNS:*.bank.korenet.cloud, DNS:bank.korenet.cloud
```

## Step 4: Import to Azure Key Vault

Import the Let's Encrypt certificate into Azure Key Vault, **replacing the existing self-signed certificate**:

```bash
# Authenticate to Azure (if not already authenticated)
az login

# Import certificate (this will create a new version of the existing certificate)
az keyvault certificate import \
  --vault-name korenet-kv \
  --name wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2 \
  --file bank-letsencrypt.pfx \
  --password ""
```

**Note**: We're using the same certificate name (`wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2`) that's already referenced in the deployment scripts and ingress configurations. This avoids needing to update code.

Verify the import:

```bash
# Check certificate in Key Vault
az keyvault certificate show \
  --vault-name korenet-kv \
  --name wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2 \
  --query "policy.x509CertificateProperties.subjectAlternativeNames.dnsNames" \
  -o json

# Expected output:
# [
#   "*.bank.korenet.cloud",
#   "bank.korenet.cloud"
# ]
```

## Step 5: Deploy to Kubernetes

Now that the Let's Encrypt certificate is in Key Vault, deploy it to the Kubernetes cluster:

```bash
# Authenticate to AKS cluster
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing

# Run the TLS secret creation script
cd Infrastructure/helm/scripts
./create-tls-secrets-from-keyvault.sh --namespace default
```

The script will:
1. Download the PFX from Key Vault (now containing the Let's Encrypt certificate)
2. Extract the certificate and private key using OpenSSL
3. Create/update the `wildcardbankcert` Kubernetes TLS secret in the `default` namespace

Verify the secret was created:

```bash
# Check secret exists
kubectl get secret wildcardbankcert -n default

# Verify certificate SANs in the secret
kubectl get secret wildcardbankcert -n default -o jsonpath='{.data.tls\.crt}' | \
  base64 -d | \
  openssl x509 -noout -text | \
  grep -A 3 "Subject Alternative Name"

# Check certificate issuer (should show Let's Encrypt)
kubectl get secret wildcardbankcert -n default -o jsonpath='{.data.tls\.crt}' | \
  base64 -d | \
  openssl x509 -noout -issuer
```

Expected issuer: `issuer=C = US, O = Let's Encrypt, CN = ...`

## Step 6: Verify TLS Connectivity

Test that all bank subdomains now have valid Let's Encrypt certificates:

```bash
# Test a few subdomains
curl -I https://prologis.korenet.cloud
curl -I https://nvc.bank.korenet.cloud
curl -I https://grpc.bank.korenet.cloud

# Verify certificate details
openssl s_client -connect prologis.korenet.cloud:443 -servername prologis.korenet.cloud < /dev/null 2>/dev/null | \
  openssl x509 -noout -text | \
  grep -A 5 "Subject Alternative Name"

# Check certificate issuer
openssl s_client -connect prologis.korenet.cloud:443 -servername prologis.korenet.cloud < /dev/null 2>/dev/null | \
  openssl x509 -noout -issuer
```

All subdomains should now show:
- Valid TLS connection (no certificate errors)
- Issuer: Let's Encrypt
- SANs: `DNS:*.bank.korenet.cloud, DNS:bank.korenet.cloud`

## Certificate Renewal

Let's Encrypt certificates are valid for 90 days. You should renew them before expiration.

### Automated Renewal (Recommended)

Set up a cron job or Azure Automation runbook to renew the certificate automatically:

```bash
# Test renewal (dry run)
certbot renew --dry-run --dns-azure --dns-azure-credentials azure.ini

# Actual renewal (run this monthly via cron)
certbot renew --dns-azure --dns-azure-credentials azure.ini
```

After renewal, re-run steps 3-5 to convert to PFX and import to Key Vault.

### Manual Renewal

When the certificate is close to expiration (60 days or less):

1. Run certbot renewal:
   ```bash
   certbot renew --dns-azure --dns-azure-credentials azure.ini
   # OR for manual: certbot renew --manual --preferred-challenges dns
   ```

2. Convert renewed certificate to PFX (Step 3)

3. Import to Key Vault (Step 4)

4. Deploy to Kubernetes (Step 5)

## Troubleshooting

### DNS-01 Challenge Fails

**Problem**: Certbot cannot validate DNS ownership

**Solutions**:
- Verify Azure DNS zone exists: `az network dns zone show --name korenet.cloud --resource-group YOUR_RG`
- Check DNS propagation: `dig _acme-challenge.bank.korenet.cloud TXT`
- Ensure Azure credentials have permission to modify DNS records
- Wait longer for DNS propagation (can take up to 10 minutes)

### PFX Import Fails

**Problem**: `az keyvault certificate import` returns an error

**Solutions**:
- Verify PFX password is empty: `openssl pkcs12 -in bank-letsencrypt.pfx -noout -info -passin pass:`
- Check Key Vault permissions: `az keyvault show --name korenet-kv --query properties.accessPolicies`
- Ensure you have `certificates import` permission
- Verify PFX file is valid: `openssl pkcs12 -in bank-letsencrypt.pfx -clcerts -nokeys -passin pass: | openssl x509 -noout -text`

### Script Fails to Create Secret

**Problem**: `create-tls-secrets-from-keyvault.sh` fails

**Solutions**:
- Verify AKS authentication: `kubectl get nodes`
- Check Key Vault access: `az keyvault secret show --vault-name korenet-kv --name wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2`
- Ensure namespace exists: `kubectl get namespace default`
- Check script has correct certificate name in `BANK_CERT_NAME` variable

### TLS Still Shows Errors

**Problem**: Bank subdomains still show certificate errors after deployment

**Solutions**:
- Verify ingress is using correct secret: `kubectl get ingress -n default -o yaml | grep -A 5 "tls:"`
- Check secret exists in correct namespace: `kubectl get secret wildcardbankcert -n default`
- Restart ingress controller pods: `kubectl rollout restart deployment -n ingress-nginx nginx-ingress-controller`
- Clear browser cache and test with `curl -I https://prologis.korenet.cloud`
- Verify DNS points to correct IP: `dig prologis.korenet.cloud A` (should be 4.236.240.87)

## Summary

After completing these steps:

1. ✅ Let's Encrypt wildcard certificate obtained for `*.bank.korenet.cloud`
2. ✅ Certificate imported to Azure Key Vault `korenet-kv`
3. ✅ Kubernetes TLS secret `wildcardbankcert` created in `default` namespace
4. ✅ All bank ingresses using the Let's Encrypt certificate
5. ✅ All 10 bank subdomains have valid, CA-signed TLS certificates

**Certificate Details**:
- **Issuer**: Let's Encrypt
- **Subject**: CN=*.bank.korenet.cloud
- **SANs**: DNS:*.bank.korenet.cloud, DNS:bank.korenet.cloud
- **Validity**: 90 days (renewable)
- **Key Vault Name**: wildcardbankcertf0e1b16f-18f8-4158-a34c-f6db5649d0e2
- **Kubernetes Secret**: wildcardbankcert (namespace: default)

**Affected Subdomains** (all now have Let's Encrypt TLS):
- bank.korenet.cloud
- prologis.korenet.cloud
- dstar.bank.korenet.cloud
- nvc.bank.korenet.cloud
- bhb.bank.korenet.cloud
- jpm.bank.korenet.cloud
- jpmorgan.bank.korenet.cloud
- barclays.bank.korenet.cloud
- eib.bank.korenet.cloud
- fidelity.bank.korenet.cloud
- grpc.bank.korenet.cloud
