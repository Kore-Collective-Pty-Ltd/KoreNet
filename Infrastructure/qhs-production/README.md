# QHS Production Deployment Package
## Quantum Financial System v6.0-GLOBAL - Ready-to-Deploy Kubernetes Manifests

### 📦 Package Contents

This production-ready deployment package contains everything needed to deploy the Quantum Financial System (QHS) v6.0-GLOBAL to your Kubernetes environment following KoreNet infrastructure patterns.

#### Core Kubernetes Manifests
- **`1-qhs-configmap.yaml`** - Complete QFS JSON configuration in Kubernetes ConfigMap
- **`2-qhs-api-deployment.yaml`** - QHS API service deployment with health checks and security contexts
- **`3-qpm-deployment.yaml`** - Quantum Postman L3 (QPM) service deployment
- **`4-qhs-ingress.yaml`** - TLS ingress configuration with cert-manager integration
- **`5-qhs-hpa.yaml`** - Horizontal Pod Autoscaler for dynamic scaling

#### Infrastructure as Code
- **`6-terraform-dns.tf`** - DNS records for qhs.korenet.tech domains (Cloudflare/Azure DNS)
- **`9-helm-values-qhs.yaml`** - Helm values fragment for umbrella chart integration

#### CI/CD & Automation
- **`7-github-actions-cicd.yml`** - Complete GitHub Actions pipeline for build and deployment
- **`10-smoke-tests.sh`** - Production smoke test suite with comprehensive validation

#### Monitoring & Observability
- **`8-prometheus-alerts.yaml`** - Comprehensive alerting rules for QHS services
- **`15-grafana-dashboard.json`** - Grafana dashboard for QHS system monitoring
- **`11-postman-collection.json`** - API testing collection for all QHS endpoints

#### Operations & Compliance
- **`12-comprehensive-runbook.md`** - Complete operational runbook (go-live, rollback, DR)
- **`13-security-compliance-checklist.md`** - NIST-PQC, KYC/AML, OFAC/FATF compliance framework
- **`14-operational-notes.md`** - HA architecture, secrets management, HSM integration
- **`validate.sh`** - Package validation script

### 🚀 Quick Start Deployment

#### Prerequisites
- Kubernetes cluster (1.24+) with ingress-nginx and cert-manager
- kubectl configured with cluster access
- Helm 3.x (if using Helm deployment method)
- Docker registry access for QHS images

#### Method 1: Direct Kubernetes Deployment
```bash
# 1. Create namespace and apply ConfigMap
kubectl create namespace qhs
kubectl apply -f 1-qhs-configmap.yaml

# 2. Create secrets (prepare these beforehand)
kubectl create secret generic qhs-secrets -n qhs \
  --from-literal=jwt-secret="your-jwt-secret" \
  --from-literal=encryption-key="your-encryption-key" \
  --from-literal=hsm-connection="your-hsm-connection-string"

# 3. Deploy services
kubectl apply -f 2-qhs-api-deployment.yaml
kubectl apply -f 3-qpm-deployment.yaml
kubectl apply -f 4-qhs-ingress.yaml
kubectl apply -f 5-qhs-hpa.yaml

# 4. Verify deployment
kubectl get pods,svc,ingress -n qhs
./10-smoke-tests.sh
```

#### Method 2: Helm Integration
```bash
# Add QHS values to your existing KoreNet umbrella chart
cat 9-helm-values-qhs.yaml >> your-values.yaml

# Deploy with Helm
helm upgrade --install korenet ./korenet-umbrella \
  --namespace=korenet \
  --values=your-values.yaml
```

#### Method 3: Terraform + Kubernetes
```bash
# 1. Deploy DNS records
cd terraform/
terraform init
terraform apply -var="kubernetes_external_ip=YOUR_INGRESS_IP"

# 2. Deploy Kubernetes resources
kubectl apply -f ../k8s/
```

### 🔧 Configuration

#### Required Secrets
Create these secrets before deployment:
```bash
# QHS application secrets
kubectl create secret generic qhs-secrets -n qhs \
  --from-literal=jwt-secret="$(openssl rand -base64 64)" \
  --from-literal=encryption-key="$(openssl rand -base64 32)" \
  --from-literal=hsm-connection="yhsm://hsm.korenet.tech:12345"

# Sovereign certificates (obtain from respective central banks)
kubectl create secret tls qhs-sovereign-certs -n qhs \
  --cert=sovereign-certs.pem \
  --key=sovereign-private.key
```

#### Environment Variables
Key configuration options in deployments:
- `CONFIG_PATH`: `/etc/qhs/qhs-config.json`
- `MAX_CONCURRENT_THREADS`: `50000` (QPM)
- `QUANTUM_THREADING_ENABLED`: `true`
- `TARGET_TPS`: `2100000000` (2.1B TPS target)

### 🏗️ Architecture Overview

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   Ingress       │    │   QHS API       │    │   QPM Service   │
│   (TLS/443)     │───▶│   (Port 8080)   │───▶│   (Port 8081)   │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         │                       ▼                       ▼
         │              ┌─────────────────┐    ┌─────────────────┐
         │              │   ConfigMap     │    │   HSM/PKCS#11   │
         │              │   (QFS JSON)    │    │   Integration   │
         │              └─────────────────┘    └─────────────────┘
         │
         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Sovereign Endpoints                          │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐             │
│  │     ECB     │  │     FED     │  │     BOE     │             │
│  │ (EU/TARGET2)│  │ (US/Fedwire)│  │ (UK/CHAPS)  │             │
│  └─────────────┘  └─────────────┘  └─────────────┘             │
└─────────────────────────────────────────────────────────────────┘
```

### 📊 Monitoring Setup

#### Prometheus Alerts
```bash
# Apply alerting rules
kubectl apply -f 8-prometheus-alerts.yaml

# Configure Alertmanager (update with your webhook URLs)
# Edit the alerting rules file to add your Teams/PagerDuty endpoints
```

#### Grafana Dashboard
```bash
# Import dashboard JSON into Grafana
# Dashboard ID: QHS-Overview
# File: 15-grafana-dashboard.json
```

### 🧪 Testing & Validation

#### Smoke Tests
```bash
# Run comprehensive smoke tests
chmod +x 10-smoke-tests.sh
./10-smoke-tests.sh

# Expected output: All tests should show ✅ PASS
```

#### API Testing with Postman
1. Import `11-postman-collection.json` into Postman
2. Set environment variables:
   - `qhs_api_base`: `https://api.qhs.korenet.tech`
   - `qhs_freedom_base`: `https://freedom.qhs.korenet.tech`
   - `kore_id`: `QID-INST-QPM-ACCESS`
3. Run collection tests

#### Load Testing
```bash
# QPM transfer load test
curl -k -X POST https://api.qhs.korenet.tech/performance/v1/load-test \
  -H "Content-Type: application/json" \
  -d '{
    "load_test": {
      "target_tps": 1000,
      "duration_seconds": 60,
      "transaction_type": "vault_transfer"
    }
  }'
```

### 🔒 Security & Compliance

#### NIST-PQC Level 5 Validation
```bash
# Verify quantum cryptography compliance
kubectl exec -n qhs deployment/qhs-api -- /app/compliance/nist-pqc-check.sh
# Expected: "NIST-PQC LEVEL-5 COMPLIANT"
```

#### Compliance Checks
```bash
# Daily compliance validation
kubectl exec -n qhs deployment/qhs-api -- /app/compliance/daily-check.sh

# OFAC screening test
curl -k -X POST https://api.qhs.korenet.tech/compliance/v1/ofac-screen \
  -H "Content-Type: application/json" \
  -d '{"entity_name": "Test Entity", "country": "US"}'
```

### 🚨 Operations

#### Go-Live Checklist
See `12-comprehensive-runbook.md` for detailed procedures:
1. ✅ Infrastructure validation
2. ✅ Security validation  
3. ✅ Network & DNS validation
4. ✅ Core services deployment
5. ✅ Network & scaling configuration
6. ✅ Validation & monitoring setup

#### Emergency Procedures
- **Rollback**: `kubectl rollout undo deployment/qhs-api -n qhs`
- **Scale Up**: `kubectl scale deployment qhs-api --replicas=10 -n qhs`
- **Health Check**: `curl -k https://api.qhs.korenet.tech/health`

#### Support Contacts
- **Platform Team**: platform@korenet.tech
- **Security Team**: security@korenet.tech  
- **Compliance Team**: compliance@korenet.tech

### 📋 Compliance Framework

This deployment includes comprehensive compliance coverage:

- ✅ **NIST-PQC Level 5** - Quantum-resistant cryptography
- ✅ **KYC/AML** - Customer due diligence and monitoring
- ✅ **OFAC/FATF** - Real-time sanctions screening
- ✅ **UCC Auto-Filing** - Automated regulatory filings
- ✅ **HSM Integration** - FIPS 140-3 hardware security
- ✅ **NATO-Grade Channels** - Military-grade secure communications

### 🔄 CI/CD Integration

#### GitHub Actions Setup
1. Add `7-github-actions-cicd.yml` to `.github/workflows/`
2. Configure secrets in GitHub:
   - `REGISTRY_USERNAME` / `REGISTRY_PASSWORD`
   - `KUBE_CONFIG_STAGING` / `KUBE_CONFIG_PRODUCTION`
   - `TEAMS_WEBHOOK`
3. Push to trigger automated deployment

#### Deployment Environments
- **Staging**: Triggered on `main` branch
- **Production**: Triggered on `production` branch
- **Rollback**: Automatic on deployment failure

### 📈 Performance Targets

- **Quantum Lock Latency**: <50μs (99th percentile)
- **Transaction Throughput**: 2.1B TPS (target scaling)
- **API Response Time**: <100ms (95th percentile)
- **Availability**: 99.9999% uptime SLA
- **Settlement Time**: <1 second full cycle

### 🌍 Multi-Region Support

The deployment supports multi-region high availability:
- **Primary**: US-East (AWS/Azure)
- **Secondary**: EU-West (AWS/Azure)
- **Tertiary**: APAC (AWS/Azure)

Cross-region replication and failover procedures are detailed in the operational notes.

---

**Package Version**: 6.0.0  
**Created**: August 8, 2025  
**Compatibility**: Kubernetes 1.24+, Helm 3.x  
**Based on**: KoreNet Infrastructure Patterns  
**Support**: platform@korenet.tech

### 📄 License & Usage

This deployment package is designed for production use with the KoreNet Quantum Financial System. Ensure all regulatory approvals and compliance requirements are met before deploying to production environments.

For questions, issues, or support, contact the KoreNet Platform Team.
