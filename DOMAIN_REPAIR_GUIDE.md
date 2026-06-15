# KoreNet Domain Repair Guide

## Overview
This guide provides the requirements and steps to repair 24 failing KoreNet domains that currently cannot resolve DNS records.

## Current Status
- **Total Domains**: 35
- **Working Domains**: 11 (31%)
- **Failed Domains**: 24 (69%)
- **Critical Issue**: Missing DNS A records

## Failed Domains Requiring Repair

### Core Service Domains
- `vault.korenet.cloud` - Vault management service
- `settlement.korenet.cloud` - Settlement processing
- `openbanking.korenet.cloud` - Open banking API
- `monitor.korenet.cloud` - System monitoring
- `koreTreasury.korenet.cloud` - Treasury management
- `watchdog.korenet.cloud` - System watchdog
- `doctor.korenet.cloud` - Health diagnostics

### Module Domains
- `lick.korenet.cloud` - LICK module
- `ids.korenet.cloud` - Identity service
- `values.korenet.cloud` - KoreValues module
- `ledger.korenet.cloud` - Ledger service
- `audit.korenet.cloud` - Audit service
- `auth.korenet.cloud` - Authentication service

### Additional Service Domains
- `onboarding.korenet.cloud`
- `rrr.korenet.cloud`
- `sahara.korenet.cloud`
- `verify.korenet.cloud`
- `sentinel.korenet.cloud`
- `sentinelapi.korenet.cloud`
- `sentinelmobile.korenet.cloud`
- `bond.korenet.cloud`
- `crypto.korenet.cloud`
- `one.korenet.cloud`
- `api.korecollective.co.za`

## Working Domains (Reference)
- `api.korenet.cloud` (20.87.81.0)
- `hooks.korenet.cloud` (20.87.81.0)
- `pulse.korenet.cloud` (20.87.81.0)
- `id.korenet.cloud` (20.87.81.0)
- `control.korenet.cloud` (102.133.250.160)
- `admin.korenet.cloud` (20.87.81.0)
- `payments.korenet.cloud` (20.87.81.0)
- `command.korenet.cloud` (20.87.81.0)
- `explorer.korenet.cloud` (102.133.250.160)
- `chain.korenet.cloud` (20.87.81.0)
- `benjii.korenet.cloud` (20.87.81.0)

## DNS Repair Requirements

### Azure DNS Configuration
The domains are managed through Azure DNS zones:
- `korenet.cloud` zone
- `korenet.vip` zone

### Required DNS A Records
All failed domains need A records pointing to:
**Kubernetes IP: `51.8.19.83`**

### Terraform Configuration
The DNS configuration is defined in:
- `Infrastructure/terraform/dns.tf`
- `Infrastructure/terraform/main.tf`

### Helm Ingress Configuration
Domain mappings are configured in:
- `Infrastructure/helm/korenet-umbrella/values.yaml`

## Deployment Steps

### Option 1: Azure CLI + Terraform (Recommended)
```bash
# Authenticate with Azure
az login

# Navigate to Terraform directory
cd Infrastructure/terraform

# Initialize Terraform
terraform init

# Plan deployment
terraform plan

# Apply DNS configuration
terraform apply
```

### Option 2: Azure Portal Manual Configuration
1. Login to Azure Portal
2. Navigate to DNS zones
3. Select `korenet.cloud` zone
4. Add A records for each failed domain pointing to `51.8.19.83`

### Option 3: Kubernetes Ingress Deployment
```bash
# Install kubectl
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
chmod +x kubectl
sudo mv kubectl /usr/local/bin/

# Deploy Helm umbrella
cd Infrastructure/helm
chmod +x deploy-umbrella.sh
./deploy-umbrella.sh
```

## Verification Commands

### DNS Resolution Check
```bash
# Check individual domain
nslookup vault.korenet.cloud

# Check all domains
python3 check_domain_status.py
```

### Connectivity Test
```bash
# Test HTTPS connectivity
curl -I https://vault.korenet.cloud

# Comprehensive status check
python3 check_all_services_status.py
```

## Expected Results After Repair
- All 35 domains should resolve to appropriate IP addresses
- HTTPS connectivity should work for all service endpoints
- Domain accessibility should reach 100%
- Overall health score should improve to "excellent"

## Authentication Requirements
- Azure subscription access
- Appropriate permissions for DNS zone management
- Kubernetes cluster access (if using Helm deployment)

## Support Files
- `check_domain_status.py` - Domain resolution checker
- `check_all_services_status.py` - Comprehensive status monitor
- `domain_status_report_*.json` - Detailed status reports
- `korenet_comprehensive_status_report_*.json` - Infrastructure reports

## Contact
For assistance with Azure authentication or DNS configuration:
- Review Azure CLI documentation
- Contact Azure support for subscription issues
- Verify DNS zone permissions and access rights
