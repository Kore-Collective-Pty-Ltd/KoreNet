# Azure DNS Configuration Guide for KoreNet

## ⚠️ IMPORTANT NOTICE
**DNS is managed through GoDaddy, NOT Azure DNS zones.**
This guide is for reference only. Creating Azure DNS zones will conflict with GoDaddy management.

## Current Production Configuration
- **DNS Management**: GoDaddy (primary)
- **Ingress Controller IP**: 4.236.240.87 (current production)
- **Domain**: korenet.cloud and korenet.vip
- **SSL Certificates**: Azure Key Vault wildcard certificates

## Prerequisites (Historical Reference)
- Azure subscription with DNS zone management permissions
- Domain ownership of korenet.cloud and korenet.vip
- Kubernetes cluster running with external IP `4.236.240.87` (updated from 10.99.167.98)
- Azure CLI or PowerShell installed

## Deployment Options

### Option 1: Terraform Deployment
```bash
# Navigate to terraform directory
cd Infrastructure/terraform

# Initialize Terraform (if not already done)
terraform init

# Plan the DNS zone deployment
terraform plan -var="kubernetes_external_ip=10.99.167.98"

# Apply the DNS zone configuration
terraform apply -var="kubernetes_external_ip=10.99.167.98"
```

### Option 2: Bicep Template Deployment
```bash
# Deploy DNS zones using Azure CLI
az deployment group create \
  --resource-group KoreNet-RG \
  --template-file Infrastructure/bicep/dns-zones.bicep \
  --parameters kubernetesExternalIp="10.99.167.98"
```

### Option 3: Manual Azure Portal Configuration
1. Navigate to Azure Portal > DNS zones
2. Create new DNS zone: `korenet.cloud`
3. Create new DNS zone: `korenet.vip`
4. Add A records for each subdomain pointing to `10.99.167.98`

## DNS Records Configuration

### korenet.cloud DNS Records

#### A Records
All subdomains point to Kubernetes ingress IP `4.236.240.87` (updated from 10.99.167.98):

**Application Subdomains:**
| Subdomain | Type | Value | TTL |
|-----------|------|-------|-----|
| api | A | 4.236.240.87 | 300 |
| hooks | A | 4.236.240.87 | 300 |
| openbanking | A | 4.236.240.87 | 300 |
| settlement | A | 4.236.240.87 | 300 |
| onboarding | A | 4.236.240.87 | 300 |
| lick | A | 4.236.240.87 | 300 |
| pulse | A | 4.236.240.87 | 300 |
| ids | A | 4.236.240.87 | 300 |
| id | A | 4.236.240.87 | 300 |
| values | A | 4.236.240.87 | 300 |
| rrr | A | 4.236.240.87 | 300 |
| sahara | A | 4.236.240.87 | 300 |
| control | A | 4.236.240.87 | 300 |

**Customer Production Subdomains:**
| Subdomain | Type | Value | TTL |
|-----------|------|-------|-----|
| admin | A | 4.236.240.87 | 300 |
| vault | A | 4.236.240.87 | 300 |
| auth | A | 4.236.240.87 | 300 |
| chain | A | 4.236.240.87 | 300 |
| payments | A | 4.236.240.87 | 300 |
| benjii | A | 4.236.240.87 | 300 |
| command | A | 4.236.240.87 | 300 |

#### MX Records for Microsoft 365 Email
| Name | Type | Priority | Value | TTL |
|------|------|----------|-------|-----|
| @ | MX | 0 | korenet-cloud.mail.protection.outlook.com | 300 |

#### TXT Records for Email Authentication
| Name | Type | Value | TTL |
|------|------|-------|-----|
| @ | TXT | v=spf1 include:spf.protection.outlook.com -all | 300 |


### korenet.vip A Records
| Subdomain | Type | Value | TTL |
|-----------|------|-------|-----|
| * | A | 4.236.240.87 | 300 |

## Domain Registrar Configuration

After deploying the Azure DNS zones, you need to update the name servers at your domain registrar:

1. **Get Name Servers**: After deployment, note the name servers from the output
2. **Update Registrar**: Configure your domain registrar to use Azure DNS name servers
3. **Verify Propagation**: Use `nslookup` or `dig` to verify DNS propagation

### Example Name Server Update
```bash
# Get name servers from Terraform output
terraform output dns_zone_name_servers

# Example output:
# [
#   "ns1-01.azure-dns.com.",
#   "ns2-01.azure-dns.net.",
#   "ns3-01.azure-dns.org.",
#   "ns4-01.azure-dns.info."
# ]
```

## Verification Commands

### Test DNS Resolution
```bash
# Test api.korenet.cloud resolution
nslookup api.korenet.cloud

# Test all subdomains
for subdomain in api hooks openbanking settlement onboarding lick pulse ids id values rrr sahara control; do
  echo "Testing $subdomain.korenet.cloud"
  nslookup $subdomain.korenet.cloud
done

# Test wildcard korenet.vip
nslookup test.korenet.vip
```

### Test HTTPS Access
```bash
# Test Swagger documentation access
curl -I https://api.korenet.cloud/swagger

# Test other endpoints
curl -I https://openbanking.korenet.cloud/health
curl -I https://settlement.korenet.cloud/health
```

## SSL Certificate Verification

The Kubernetes ingress is configured with Let's Encrypt certificates via cert-manager:

```bash
# Check certificate status
kubectl get certificates -n korenet

# Check certificate details
kubectl describe certificate korenet-api-tls -n korenet
```

## Troubleshooting

### DNS Propagation Issues
- DNS changes can take up to 48 hours to propagate globally
- Use online DNS propagation checkers to monitor status
- Clear local DNS cache: `ipconfig /flushdns` (Windows) or `sudo dscacheutil -flushcache` (macOS)

### SSL Certificate Issues
- Verify Let's Encrypt certificate issuance in Kubernetes
- Check cert-manager logs: `kubectl logs -n cert-manager deployment/cert-manager`
- Ensure DNS is resolving before certificate issuance

### Kubernetes Ingress Issues
- Verify ingress controller is running: `kubectl get pods -n ingress-nginx`
- Check ingress configuration: `kubectl get ingress -n korenet`
- Verify service endpoints: `kubectl get endpoints -n korenet`

## Security Considerations

- DNS zones are configured with 300-second TTL for faster updates during initial setup
- Consider increasing TTL to 3600 seconds (1 hour) after stable operation
- Monitor DNS query logs for suspicious activity
- Implement DNS security extensions (DNSSEC) for production environments

## Monitoring and Maintenance

- Set up Azure Monitor alerts for DNS zone changes
- Regularly verify DNS resolution from multiple geographic locations
- Monitor SSL certificate expiration dates
- Keep DNS records synchronized with Kubernetes ingress changes

## Cost Optimization

- Azure DNS zones incur monthly charges plus query charges
- Monitor DNS query volume and optimize TTL values
- Consider using Azure Traffic Manager for advanced routing scenarios
- Review and clean up unused DNS records periodically
