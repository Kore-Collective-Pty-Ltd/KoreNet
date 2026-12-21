# AKS mTLS Authentication Guide

**Cluster:** akskoreneet  
**Resource Group:** korenetprod  
**Security Model:** Defense in Depth (IP Allowlisting + Client Certificates + AAD)

## Overview

This guide explains how to configure and use multi-layered authentication for the KoreNet AKS cluster:

1. **IP Allowlisting** - Network-level access control
2. **Client Certificates (mTLS)** - Certificate-based authentication
3. **Azure Active Directory** - Identity-based authentication with MFA

## Current Security Configuration

```json
{
  "AAD Integration": "ENABLED",
  "RBAC": "ENABLED",
  "API Server IP Restrictions": ["52.183.72.253/32"],
  "Local Accounts": "ENABLED (recommend disabling after AAD verification)",
  "Client Certificate CA": "Stored in korenet-kv Key Vault"
}
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    AKS API Server Access                     │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 1: IP Allowlisting                                    │
│  • Source IP must be in authorized ranges                    │
│  • Currently: 52.183.72.253/32                              │
│  • Add team IPs: az aks update --api-server-authorized-ip-ranges │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 2: Client Certificate (mTLS)                          │
│  • Certificate signed by KoreNet CA                          │
│  • Stored in korenet-kv Key Vault                           │
│  • Valid for 365 days                                        │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│  Layer 3: Azure Active Directory                             │
│  • AAD authentication with MFA                               │
│  • Admin group: 555cfef1-9469-4c5a-87b2-d50fa89f876a       │
│  • RBAC permissions enforced                                 │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
                    ┌──────────────────┐
                    │  Kubernetes API  │
                    └──────────────────┘
```

## Setup Instructions

### For Administrators

#### 1. Generate Client Certificates

```bash
# Generate certificate for a team member
cd /home/ubuntu/repos/KoreNet
./Scripts/generate-aks-client-certificates.sh bryan bryan@korenet.cloud

# This creates:
# - .aks-certificates/ca/ca.crt (Certificate Authority)
# - .aks-certificates/ca/ca.key (CA private key - KEEP SECURE!)
# - .aks-certificates/clients/bryan/bryan.crt (Client certificate)
# - .aks-certificates/clients/bryan/bryan.key (Client private key)
# - .aks-certificates/clients/bryan/bryan.p12 (PKCS#12 bundle)
# - .aks-certificates/clients/bryan/kubeconfig-bryan.yaml (kubectl config)
```

#### 2. Configure AKS for mTLS

```bash
# Upload CA certificate to Key Vault and configure RBAC
./Scripts/configure-aks-mtls.sh
```

#### 3. Add Team Member IP Addresses

```bash
# Get current authorized IPs
az aks show --resource-group korenetprod --name akskoreneet \
  --query 'apiServerAccessProfile.authorizedIpRanges' --output json

# Add additional IPs
az aks update --resource-group korenetprod --name akskoreneet \
  --api-server-authorized-ip-ranges "52.183.72.253/32,<TEAM_IP_1>/32,<TEAM_IP_2>/32,<CI_CD_IP>/32"
```

#### 4. Create RBAC Bindings for Certificate Users

```bash
# Create ClusterRoleBinding for a user
kubectl create clusterrolebinding bryan-admin \
  --clusterrole=cluster-admin \
  --user=bryan

# Or create a more restrictive role
kubectl create clusterrolebinding bryan-viewer \
  --clusterrole=view \
  --user=bryan
```

### For End Users

#### Option 1: Use Provided Kubeconfig (Recommended)

```bash
# Set KUBECONFIG environment variable
export KUBECONFIG=/path/to/kubeconfig-bryan.yaml

# Test connection
kubectl get nodes

# Make permanent (add to ~/.bashrc or ~/.zshrc)
echo 'export KUBECONFIG=/path/to/kubeconfig-bryan.yaml' >> ~/.bashrc
```

#### Option 2: Merge with Existing Kubeconfig

```bash
# Backup existing kubeconfig
cp ~/.kube/config ~/.kube/config.backup

# Merge configurations
KUBECONFIG=~/.kube/config:/path/to/kubeconfig-bryan.yaml \
  kubectl config view --flatten > ~/.kube/config.new
mv ~/.kube/config.new ~/.kube/config

# Switch context
kubectl config use-context akskoreneet-bryan

# Test connection
kubectl get nodes
```

#### Option 3: Use AAD Authentication

```bash
# Login with Azure AD
az login

# Get AKS credentials (uses AAD)
az aks get-credentials --resource-group korenetprod --name akskoreneet

# Test connection (will prompt for AAD authentication)
kubectl get nodes
```

## Authentication Methods Comparison

| Method | Security | Ease of Use | MFA | Revocation | Best For |
|--------|----------|-------------|-----|------------|----------|
| **IP Allowlisting** | Medium | Easy | No | Immediate | Network-level control |
| **Client Certificates** | High | Medium | No | Manual | Automated tools, CI/CD |
| **Azure AD** | Very High | Easy | Yes | Immediate | Human users |
| **All Three (Recommended)** | Maximum | Medium | Yes | Immediate | Production environments |

## Certificate Management

### Certificate Lifecycle

1. **Generation** - Create CA and client certificates
2. **Distribution** - Securely share certificates with users
3. **Usage** - Configure kubectl with certificates
4. **Rotation** - Renew certificates before expiration (365 days)
5. **Revocation** - Remove access by deleting RBAC bindings

### Certificate Expiration

Client certificates are valid for **365 days**. To check expiration:

```bash
# Check certificate expiration
openssl x509 -in /path/to/bryan.crt -noout -enddate

# Output: notAfter=Oct 21 12:34:56 2026 GMT
```

### Certificate Renewal

```bash
# Generate new certificate (same username)
./Scripts/generate-aks-client-certificates.sh bryan bryan@korenet.cloud

# Distribute new certificate to user
# Old certificate will continue working until expiration
```

### Certificate Revocation

```bash
# Remove RBAC binding (immediate revocation)
kubectl delete clusterrolebinding bryan-admin

# Remove from authorized users list
kubectl delete user bryan
```

## Security Best Practices

### For Administrators

1. **Protect CA Private Key**
   - Store `.aks-certificates/ca/ca.key` in secure location
   - Never commit to git (already in .gitignore)
   - Consider using Azure Key Vault for CA storage

2. **Rotate Certificates Regularly**
   - Client certificates: Every 365 days (or sooner)
   - CA certificate: Every 3650 days (10 years)

3. **Monitor Access**
   ```bash
   # View recent API server audit logs
   kubectl logs -n kube-system -l component=kube-apiserver --tail=100
   ```

4. **Principle of Least Privilege**
   - Don't grant `cluster-admin` to all users
   - Create custom roles with minimal permissions
   - Use namespaces for isolation

5. **Regular Security Audits**
   - Review authorized IP ranges monthly
   - Audit RBAC bindings quarterly
   - Check certificate expiration dates

### For End Users

1. **Protect Private Keys**
   - Never share your `.key` or `.p12` files
   - Store in secure location (e.g., `~/.kube/certs/`)
   - Set restrictive permissions: `chmod 600 ~/.kube/certs/*.key`

2. **Report Compromises Immediately**
   - If certificate is compromised, contact infrastructure team
   - Certificate will be revoked via RBAC binding deletion

3. **Use Strong Passwords**
   - If importing `.p12` to tools, use strong password
   - Don't store passwords in plain text

4. **Keep Certificates Updated**
   - Check expiration dates regularly
   - Request renewal 30 days before expiration

## Troubleshooting

### "Unauthorized" Error

**Symptom:**
```
Error from server (Forbidden): nodes is forbidden: User "bryan" cannot list resource "nodes" in API group "" at the cluster scope
```

**Solution:**
```bash
# Check RBAC bindings
kubectl get clusterrolebindings | grep bryan

# Create binding if missing
kubectl create clusterrolebinding bryan-admin \
  --clusterrole=cluster-admin \
  --user=bryan
```

### "Connection Refused" or "Timeout"

**Symptom:**
```
Unable to connect to the server: dial tcp: i/o timeout
```

**Solution:**
1. Check if your IP is in authorized ranges:
   ```bash
   curl -s ifconfig.me  # Get your current IP
   az aks show --resource-group korenetprod --name akskoreneet \
     --query 'apiServerAccessProfile.authorizedIpRanges'
   ```

2. Add your IP if missing:
   ```bash
   az aks update --resource-group korenetprod --name akskoreneet \
     --api-server-authorized-ip-ranges "52.183.72.253/32,<YOUR_IP>/32"
   ```

### "Certificate has expired"

**Symptom:**
```
Unable to connect to the server: x509: certificate has expired or is not yet valid
```

**Solution:**
```bash
# Check certificate expiration
openssl x509 -in ~/.kube/certs/bryan.crt -noout -enddate

# Request new certificate
./Scripts/generate-aks-client-certificates.sh bryan bryan@korenet.cloud
```

### "x509: certificate signed by unknown authority"

**Symptom:**
```
Unable to connect to the server: x509: certificate signed by unknown authority
```

**Solution:**
1. Verify CA certificate is in kubeconfig:
   ```bash
   kubectl config view --raw -o jsonpath='{.clusters[0].cluster.certificate-authority-data}' | base64 -d
   ```

2. Re-generate kubeconfig with correct CA:
   ```bash
   ./Scripts/generate-aks-client-certificates.sh bryan bryan@korenet.cloud
   ```

## Adding New Team Members

### Quick Start Checklist

- [ ] Generate client certificate: `./Scripts/generate-aks-client-certificates.sh <username> <email>`
- [ ] Add user's IP to authorized ranges
- [ ] Create RBAC binding: `kubectl create clusterrolebinding <username>-admin --clusterrole=cluster-admin --user=<username>`
- [ ] Securely distribute certificate files to user
- [ ] Send user this documentation
- [ ] Verify user can connect: `kubectl get nodes`

### Secure Certificate Distribution

**DO NOT:**
- ❌ Email certificates in plain text
- ❌ Share via Teams
- ❌ Commit to git

**DO:**
- ✅ Use encrypted file sharing (e.g., Azure Key Vault, 1Password)
- ✅ Hand-deliver via secure USB drive
- ✅ Use secure file transfer (e.g., SCP with SSH keys)

## Maintenance Tasks

### Monthly

- [ ] Review authorized IP ranges
- [ ] Check for expired certificates (30-day warning)
- [ ] Audit RBAC bindings for unused accounts

### Quarterly

- [ ] Full security audit
- [ ] Review and update RBAC permissions
- [ ] Test certificate revocation procedures

### Annually

- [ ] Rotate all client certificates
- [ ] Review and update security policies
- [ ] Conduct penetration testing

## Reference

### Useful Commands

```bash
# List all users with cluster access
kubectl get clusterrolebindings -o json | \
  jq -r '.items[] | select(.subjects[].kind=="User") | .subjects[].name' | sort -u

# Check certificate details
openssl x509 -in certificate.crt -text -noout

# Test connection with specific kubeconfig
kubectl --kubeconfig=/path/to/kubeconfig get nodes

# View current context
kubectl config current-context

# Switch context
kubectl config use-context akskoreneet-bryan
```

### Azure CLI Commands

```bash
# Get AKS credentials
az aks get-credentials --resource-group korenetprod --name akskoreneet

# Show AKS configuration
az aks show --resource-group korenetprod --name akskoreneet

# Update API server authorized IPs
az aks update --resource-group korenetprod --name akskoreneet \
  --api-server-authorized-ip-ranges "IP1/32,IP2/32"

# Disable local accounts (after AAD verification)
az aks update --resource-group korenetprod --name akskoreneet \
  --disable-local-accounts
```

## Support

For issues or questions:
- **Infrastructure Team:** bryan@korenet.cloud
- **Security Incidents:** Immediately revoke access and contact infrastructure team
- **Documentation:** This file is maintained in the KoreNet repository

## Changelog

| Date | Change | Author |
|------|--------|--------|
| 2025-10-21 | Initial mTLS configuration with IP allowlisting + AAD | Devin |
| 2025-10-21 | Added certificate generation and management scripts | Devin |

## Related Documentation

- [SECURITY_AUDIT_REPORT.md](./korenet-aks-infra/SECURITY_AUDIT_REPORT.md) - Full security audit
- [SECURITY_FIXES_APPLIED.md](./SECURITY_FIXES_APPLIED.md) - Applied security fixes
- [INFRASTRUCTURE_STATE_DOCUMENTATION.md](./korenet-aks-infra/INFRASTRUCTURE_STATE_DOCUMENTATION.md) - Infrastructure overview
