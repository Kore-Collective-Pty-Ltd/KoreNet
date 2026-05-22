# KoreNet Global Azure Region Nodes

Minimum required KoreNet nodes deployed in every Azure region worldwide.

## Region Tiers

| Tier | VM Size | Min Nodes | Max Nodes | Deployment | Log Retention |
|------|---------|-----------|-----------|------------|---------------|
| **Premium** | D4s_v5 | 3 | 15-20 | AKS | 365 days |
| **Standard** | D2s_v5 | 2 | 8-10 | AKS | 90 days |
| **Minimum** | B2s | 1 | 3-5 | Container Instances | 90 days |

## Geographic Coverage

### Africa (2 regions) — SARB compliance
- South Africa North (Johannesburg) — **Premium**
- South Africa West (Cape Town) — **Premium**

### Europe (15 regions) — ECB compliance
- West Europe (Netherlands) — **Premium**
- UK South (London) — **Premium**
- North Europe, France Central, Germany West Central, Switzerland North, Italy North — **Standard**
- UK West, France South, Germany North, Switzerland West, Norway East/West, Sweden Central, Poland Central, Spain Central — **Minimum**

### Americas (13 regions) — FED compliance
- East US (Virginia) — **Premium**
- East US 2, West US 2, Central US, South Central US, Canada Central, Brazil South — **Standard**
- West US, West US 3, North Central US, West Central US, Canada East, Brazil Southeast, Mexico Central — **Minimum**

### Asia-Pacific (14 regions) — PBoC / GENERIC compliance
- Southeast Asia (Singapore) — **Premium**
- East Asia, Japan East, Australia East, Korea Central, Central India, China East 2 — **Standard**
- Japan West, Australia Southeast/Central, Korea South, South India, West India, China North 2 — **Minimum**

### Middle East (4 regions)
- UAE North (Dubai) — **Standard**
- UAE Central, Qatar Central, Israel Central — **Minimum**

## Total: 48 Azure regions, 75+ minimum nodes

## Deployment

```bash
cd terraform
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```

## Architecture

- **Minimum nodes**: Azure Container Instances (cost-efficient, auto-restart)
- **Standard/Premium nodes**: AKS with auto-scaling
- All nodes connect to central cluster via encrypted tunnel
- Each node runs compliance validation for its jurisdiction
- Prometheus metrics exported to regional Log Analytics
