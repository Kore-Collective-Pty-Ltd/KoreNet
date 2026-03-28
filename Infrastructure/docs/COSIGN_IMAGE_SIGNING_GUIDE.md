# Cosign Container Image Signing Guide

## Overview

This guide documents the container image signing implementation for KoreNet production infrastructure using Sigstore Cosign. All critical container images are cryptographically signed to ensure integrity and authenticity.

## Deployment Status

**Deployment Date**: 2025-10-16  
**Cosign Version**: 3.0.2  
**Key Location**: Azure Key Vault `koreconfigsa`  
**Registry**: korenetsacr.azurecr.io

## Signed Container Images

The following critical KoreNet container images have been signed and verified:

### Core Infrastructure (9 Images)

| Image | Tag | Registry Path | Status |
|-------|-----|---------------|--------|
| API Gateway | 77777.7.7 | korenetsacr.azurecr.io/api:77777.7.7 | ✅ Signed & Verified |
| Fabric Data Layer | 4.5.1 | korenetsacr.azurecr.io/fabric-data:4.5.1 | ✅ Signed & Verified |
| KoreID Service | 77777.7.7 | korenetsacr.azurecr.io/koreid:77777.7.7 | ✅ Signed & Verified |
| KoreDoctor | 77777.7.7 | korenetsacr.azurecr.io/koredoctor:77777.7.7 | ✅ Signed & Verified |
| KorePulse Monitoring | 77777.7.7 | korenetsacr.azurecr.io/korepulse:77777.7.7 | ✅ Signed & Verified |
| Bitcoin Service | 77777.7.7 | korenetsacr.azurecr.io/bitcoin-service:77777.7.7 | ✅ Signed & Verified |
| KoreBridge | 77777.7.7 | korenetsacr.azurecr.io/korebridge:77777.7.7 | ✅ Signed & Verified |
| KoreMesh | 77777.7.7 | korenetsacr.azurecr.io/koremesh:77777.7.7 | ✅ Signed & Verified |
| KoreSettlement | 77777.7.7 | korenetsacr.azurecr.io/koresettlement:77777.7.7 | ✅ Signed & Verified |

## Key Management

### Key Storage

Cosign keys are securely stored in Azure Key Vault:

- **Vault Name**: koreconfigsa
- **Private Key Secret**: COSIGN-PRIVATE-KEY
- **Public Key Secret**: COSIGN-PUBLIC-KEY
- **Key Location (VM)**: ~/.cosign/

### Key Retrieval

To retrieve keys from Azure Key Vault:

```bash
# Retrieve private key
az keyvault secret show --vault-name koreconfigsa --name COSIGN-PRIVATE-KEY --query value -o tsv > cosign.key

# Retrieve public key
az keyvault secret show --vault-name koreconfigsa --name COSIGN-PUBLIC-KEY --query value -o tsv > cosign.pub
```

## Image Signing Procedures

### Prerequisites

1. Azure Container Registry login:
```bash
az acr login --name korenetsacr
```

2. Cosign installation (v3.0.2+):
```bash
curl -LO https://github.com/sigstore/cosign/releases/download/v3.0.2/cosign-linux-amd64
sudo mv cosign-linux-amd64 /usr/local/bin/cosign
sudo chmod +x /usr/local/bin/cosign
```

3. Retrieve cosign keys from Azure Key Vault (see Key Retrieval section)

### Signing a New Image

```bash
# Sign with private key (empty password for automated workflows)
COSIGN_PASSWORD="" cosign sign --key ~/.cosign/cosign.key \
  korenetsacr.azurecr.io/<image-name>:<tag> --yes

# Verify signature
cosign verify --key ~/.cosign/cosign.pub \
  korenetsacr.azurecr.io/<image-name>:<tag>
```

### Signing Multiple Images (Batch)

```bash
#!/bin/bash
IMAGES=(
  "api:77777.7.7"
  "fabric-data:4.5.1"
  "koreid:77777.7.7"
)

for image in "${IMAGES[@]}"; do
  echo "Signing korenetsacr.azurecr.io/$image"
  COSIGN_PASSWORD="" cosign sign --key ~/.cosign/cosign.key \
    korenetsacr.azurecr.io/$image --yes
done
```

## Verification Procedures

### Verify Single Image

```bash
cosign verify --key ~/.cosign/cosign.pub \
  korenetsacr.azurecr.io/api:77777.7.7
```

### Verify All Signed Images

```bash
#!/bin/bash
IMAGES=(
  "api:77777.7.7"
  "fabric-data:4.5.1"
  "koreid:77777.7.7"
  "koredoctor:77777.7.7"
  "korepulse:77777.7.7"
  "bitcoin-service:77777.7.7"
  "korebridge:77777.7.7"
  "koremesh:77777.7.7"
  "koresettlement:77777.7.7"
)

echo "=== Verifying All Signed Images ==="
for image in "${IMAGES[@]}"; do
  echo ""
  echo "Verifying korenetsacr.azurecr.io/$image"
  if cosign verify --key ~/.cosign/cosign.pub korenetsacr.azurecr.io/$image 2>&1 | grep -q "Verification for"; then
    echo "✅ VERIFIED"
  else
    echo "❌ VERIFICATION FAILED"
  fi
done
```

### Expected Verification Output

Successful verification should show:

```
Verification for korenetsacr.azurecr.io/api:77777.7.7 --
The following checks were performed on each of these signatures:
  - The cosign claims were validated
  - Existence of the claims in the transparency log was verified offline
  - The signatures were verified against the specified public key

[{"critical":{"identity":{"docker-reference":"korenetsacr.azurecr.io/api:77777.7.7"},"image":{"docker-manifest-digest":"sha256:1e73f985872ae026f990205296e3f5ce222614d794e443b81d8b673cb31d0fba"},"type":"https://sigstore.dev/cosign/sign/v1"},"optional":null}]
```

## CI/CD Integration

### GitHub Actions Workflow

Add image signing to your CI/CD pipeline:

```yaml
name: Build, Sign, and Push Image

on:
  push:
    branches: [main]

jobs:
  build-and-sign:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v3
      
      - name: Login to ACR
        run: az acr login --name korenetsacr
        env:
          AZURE_CREDENTIALS: ${{ secrets.AZURE_CREDENTIALS }}
      
      - name: Build image
        run: docker build -t korenetsacr.azurecr.io/myservice:${{ github.sha }} .
      
      - name: Push image
        run: docker push korenetsacr.azurecr.io/myservice:${{ github.sha }}
      
      - name: Retrieve cosign key
        run: |
          az keyvault secret show --vault-name koreconfigsa \
            --name COSIGN-PRIVATE-KEY --query value -o tsv > cosign.key
      
      - name: Sign image
        run: |
          COSIGN_PASSWORD="" cosign sign --key cosign.key \
            korenetsacr.azurecr.io/myservice:${{ github.sha }} --yes
      
      - name: Verify signature
        run: |
          az keyvault secret show --vault-name koreconfigsa \
            --name COSIGN-PUBLIC-KEY --query value -o tsv > cosign.pub
          cosign verify --key cosign.pub \
            korenetsacr.azurecr.io/myservice:${{ github.sha }}
```

## Kubernetes Admission Control (Future Enhancement)

To enforce signed images in Kubernetes, consider implementing:

### Policy Enforcement Options

1. **Sigstore Policy Controller** (Recommended)
2. **Kyverno** with Cosign verification
3. **OPA Gatekeeper** with custom Cosign policies

### Example Kyverno Policy

```yaml
apiVersion: kyverno.io/v1
kind: ClusterPolicy
metadata:
  name: verify-image-signatures
spec:
  validationFailureAction: enforce
  background: false
  webhookTimeoutSeconds: 30
  rules:
    - name: verify-korenet-images
      match:
        any:
        - resources:
            kinds:
            - Pod
      verifyImages:
      - imageReferences:
        - "korenetsacr.azurecr.io/*"
        attestors:
        - count: 1
          entries:
          - keys:
              publicKeys: |-
                -----BEGIN PUBLIC KEY-----
                <INSERT COSIGN PUBLIC KEY>
                -----END PUBLIC KEY-----
```

## Security Best Practices

### Key Rotation

Cosign keys should be rotated annually or when:
- Key compromise is suspected
- Team member with key access leaves
- Compliance requirements mandate rotation

**Key Rotation Procedure**:

```bash
# 1. Generate new key pair
COSIGN_PASSWORD="" cosign generate-key-pair --output-key-prefix cosign-new

# 2. Re-sign all images with new key
for image in $(az acr repository list --name korenetsacr -o tsv); do
  for tag in $(az acr repository show-tags --name korenetsacr --repository $image -o tsv); do
    COSIGN_PASSWORD="" cosign sign --key cosign-new.key \
      korenetsacr.azurecr.io/$image:$tag --yes
  done
done

# 3. Update keys in Azure Key Vault
az keyvault secret set --vault-name koreconfigsa --name COSIGN-PRIVATE-KEY --file cosign-new.key
az keyvault secret set --vault-name koreconfigsa --name COSIGN-PUBLIC-KEY --file cosign-new.pub

# 4. Update Kubernetes admission policies
# 5. Remove old keys securely
```

### Access Control

- Private key access: DevOps engineers, CI/CD service principals only
- Public key access: All Kubernetes admission controllers, verification services
- Key Vault RBAC: Separate read permissions for public vs private keys

### Audit Trail

Cosign signatures are stored in the transparency log (Rekor). Query signature history:

```bash
# Get all signatures for an image
rekor-cli search --artifact korenetsacr.azurecr.io/api:77777.7.7

# Get signature details
rekor-cli get --uuid <UUID>
```

## Troubleshooting

### Issue: "manifest unknown" error

**Symptom**: `MANIFEST_UNKNOWN: manifest tagged by "X.X.X" is not found`

**Solution**: 
1. Verify image exists: `az acr repository show-tags --name korenetsacr --repository <image>`
2. Check correct tag is used
3. Ensure ACR login is active: `az acr login --name korenetsacr`

### Issue: Verification fails

**Symptom**: Cosign verify returns non-zero exit code

**Solution**:
1. Ensure correct public key is used
2. Check image hasn't been retagged (signatures are digest-based)
3. Verify transparency log access: `export COSIGN_EXPERIMENTAL=1`

### Issue: Empty password prompt in CI/CD

**Symptom**: Cosign waits for password input in automated workflows

**Solution**: Use `COSIGN_PASSWORD=""` environment variable for passwordless keys

## Additional Resources

- Cosign Documentation: https://docs.sigstore.dev/cosign/overview
- Sigstore Homepage: https://www.sigstore.dev
- Azure Key Vault Integration: https://learn.microsoft.com/en-us/azure/key-vault/
- Rekor Transparency Log: https://docs.sigstore.dev/rekor/overview

## Related Documentation

- [Payment Security Implementation Guide](./PAYMENT_SECURITY_IMPLEMENTATION_GUIDE.md)
- [Security Deployment Summary](./SECURITY_DEPLOYMENT_SUMMARY.md)
- [Payment Integrity Monitoring](../kubernetes/payment-integrity-cronjob.yaml)
- [Security Lock Job](../kubernetes/payment-security-lock-job.yaml)
