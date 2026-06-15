# KoreNet Enterprise Payment Processor Diagnostics

World-class orchestration, monitoring, validation, and deployment automation for payment processors.

## Features

### Standard Level
1. **Configuration Check** - Validates API keys and environment
2. **API Connectivity Test** - Verifies account access and permissions  
3. **Diagnostics Report** - Generates JSON reports
4. **Auto-Repair** - Fixes common configuration issues

### Enterprise Level (NEW)
5. **Cross-Module Integration** - Deep integration with Fabric, ULL, LICK, Vault
6. **Expert Monitoring** - Real-time health checks and performance metrics
7. **Master Security** - LICK HMAC authentication and credential encryption
8. **Enterprise Compliance** - PCI-DSS, GDPR compliance validation
9. **World Expert Deployment** - Automated Helm/AKS deployment with SSL/TLS

## Quick Start

### Standard Diagnostic
```bash
pip install -r requirements.txt
python stripe_diagnostic.py
```

### Enterprise Orchestration
```bash
# Run world expert level diagnostic with full integration
python enterprise_orchestrator.py --processor stripe --level world_expert

# Run specific expertise levels
python enterprise_orchestrator.py --level standard      # Basic diagnostic
python enterprise_orchestrator.py --level advanced     # + Cross-module integration
python enterprise_orchestrator.py --level expert       # + Monitoring & validation
python enterprise_orchestrator.py --level master       # + LICK security
python enterprise_orchestrator.py --level enterprise   # + PCI/GDPR compliance
python enterprise_orchestrator.py --level world_expert # + AKS deployment automation
```

## Deployment

### Container Deployment
```bash
# Build image
docker build -t korenetsacr.azurecr.io/korenet/payment-diagnostics:2.0.5 .

# Push to ACR
docker push korenetsacr.azurecr.io/korenet/payment-diagnostics:2.0.5

# Deploy with Helm
helm upgrade --install payment-diagnostics \
  Infrastructure/helm/korenet-umbrella/charts/payment-diagnostics \
  --namespace default \
  --set image.tag=2.0.5
```

### AKS Production Deployment
Service will be available at: https://diagnostics.korenet.cloud

- gRPC endpoint: diagnostics.korenet.cloud:50051
- REST API: https://diagnostics.korenet.cloud/api
- Health check: https://diagnostics.korenet.cloud/health

## Environment Variables

### Basic Configuration
```bash
export STRIPE_SECRET_KEY="sk_test_..."
export STRIPE_PUBLISHABLE_KEY="pk_test_..."
```

### Enterprise Integration
```bash
export FABRIC_GRPC_ENDPOINT="fabric-service:9000"
export ULL_API_ENDPOINT="http://ull-service:8080"
export LICK_SERVICE_ENDPOINT="http://lick-service:8080"
export VAULT_API_ENDPOINT="http://vault-service:8080"
export LICK_SECRET_KEY="<from Azure Key Vault>"
export EXPERTISE_LEVEL="world_expert"
```

## Integration with KoreNet

### Layer 1: Fabric Blockchain
- Audit logging of all diagnostic operations
- Immutable workflow execution records
- Cross-chain transaction validation

### Layer 2: Universal Liquidity Ledger (ULL)
- Real-time payment processor health metrics
- Liquidity validation and monitoring
- Settlement status tracking

### Layer 3: LICK Certificate Management
- HMAC-SHA256 authentication
- Automated credential rotation
- Certificate lifecycle management

### Layer 4: Vault Integration
- Secure credential storage
- Encrypted API key management
- Multi-tenant isolation

## Architecture

```
┌─────────────────────────────────────────────────┐
│         Enterprise Orchestrator                 │
│  (Standard→Advanced→Expert→Master→Enterprise    │
│   →World Expert)                                │
├─────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────────────┐   │
│  │  Diagnostic  │  │  Cross-Module        │   │
│  │  Engine      │←→│  Integration         │   │
│  └──────────────┘  └──────────────────────┘   │
│  ┌──────────────┐  ┌──────────────────────┐   │
│  │  Monitoring  │  │  Security &          │   │
│  │  & Metrics   │←→│  Compliance          │   │
│  └──────────────┘  └──────────────────────┘   │
│  ┌──────────────────────────────────────────┐  │
│  │  Deployment Automation (Helm/AKS)        │  │
│  └──────────────────────────────────────────┘  │
└─────────────────────────────────────────────────┘
          ↓                    ↓
    Fabric/ULL/LICK      AKS Production
```

## Expertise Levels Explained

| Level | Features |
|-------|----------|
| **Standard** | Basic diagnostic, API validation, JSON reports |
| **Advanced** | + Fabric, ULL, LICK, Vault integration |
| **Expert** | + Real-time monitoring, health checks, performance metrics |
| **Master** | + LICK HMAC auth, credential encryption, audit trails |
| **Enterprise** | + PCI-DSS/GDPR compliance, audit reports |
| **World Expert** | + Helm deployment, AKS integration, SSL/TLS, monitoring dashboards |

See inline documentation for detailed API usage.
