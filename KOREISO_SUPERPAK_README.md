# KoreISO SuperPak Deployment Guide
**Version 77777.7.7 - Production Release**

## Overview

The KoreISO SuperPak is a comprehensive 6-layer financial infrastructure platform providing global settlement, quantum-resistant security, and unified access to all asset classes (fiat, crypto, bonds, stocks, RWA).

## Quick Start

### Prerequisites

1. **Azure Access**:
   - AKS cluster `akskoreneet` in resource group `korenetprod`
   - Azure Container Registry `korenetsacr.azurecr.io` access
   - Azure Key Vault `korenet-kv` with wildcard certificates

2. **Local Tools**:
   - kubectl configured for akskoreneet cluster
   - Docker with registry authentication
   - Python 3.8+

3. **Certificates**:
   - `wildcardcloudcert` certificate in korenet-kv (*.korenet.cloud)
   - `korenetvip` certificate in korenet-kv (*.korenet.vip)

### Authentication Setup

```bash
# Login to Azure
az login --service-principal \
  -u <client-id> \
  -p <client-secret> \
  --tenant <tenant-id>

# Get AKS credentials
az aks get-credentials \
  --resource-group korenetprod \
  --name akskoreneet

# Login to container registry
az acr login --name korenetsacr

# Verify access
kubectl cluster-info
kubectl get nodes
```

### Deployment

```bash
cd /home/ubuntu/repos/KoreNet

# Run the SuperPak deployment
./deploy_koreiso_superpak.py
```

The deployment script will:
1. Build all container images (version 77777.7.7) in parallel
2. Deploy core infrastructure (fabric, API, PostgreSQL, KoreID, Pulse, Values)
3. Deploy Layer 1 (Ledger) services in parallel
4. Deploy Layer 2 (Transaction) services in parallel
5. Deploy Layer 3 (Smart Contract) services in parallel
6. Deploy Layer 4 (Liquidity) services in parallel
7. Deploy Layer 5 (Compliance) services in parallel
8. Deploy Layer 6 (Interface) services in parallel
9. Generate comprehensive deployment report

## Architecture Overview

### Layer 1: Ledger Layer
Multi-ledger support for crypto, fiat, bonds, stocks, and RWA with real-time reconciliation.

**Services**: fabric-data, koreledger, korevault, korevault-master, korevalues

**Ingresses**:
- fabric-data.korenet.cloud
- koreledger.korenet.cloud
- korevault.korenet.cloud

### Layer 2: Transaction Layer
Real-time global payment processing with cross-border and cross-chain settlement.

**Services**: settlement, korerouter, korenow, koretunnel, bitcoin-service, atomicswap

**Ingresses**:
- settlement.korenet.cloud
- korerouter.korenet.cloud
- korenow.korenet.cloud

### Layer 3: Smart Contract Layer
Escrow and diamond contracts for conditional settlements and complex financial logic.

**Services**: smartcontract, flashloan, flashmint, isdo, stablecoin

**Ingresses**:
- smartcontract.korenet.cloud
- flashloan.korenet.cloud
- isdo.korenet.cloud

### Layer 4: Liquidity & Asset Management
Dynamic liquidity allocation and instant asset matching across all asset classes.

**Services**: lick, treasury, korebridge, korepulse, mesh, onekore

**Ingresses**:
- lick.korenet.cloud
- treasury.korenet.cloud
- globalmesh.korenet.cloud

### Layer 5: Compliance & Regulation
ISO20022 messaging, AML/KYC, and multi-jurisdiction compliance.

**Services**: compliance, governance, koreid, verify, security

**Ingresses**:
- compliance.korenet.cloud
- governance.korenet.cloud
- koreid.korenet.cloud

### Layer 6: Interface & Integration
APIs, dashboards, and global network integration.

**Services**: korenet-api, korehq, quest, sentinel, koredoctor, watchdog, koreguard, korenation, hummingbird, apikoremesh, controlcenter, admin, cryptohost

**Ingresses**:
- api.korenet.cloud
- korehq.korenet.cloud
- quest.korenet.cloud
- sentinel.korenet.cloud
- admin.korenet.cloud

## Features

### Real-Time Settlement
- **T+0 Settlement**: Instant settlement for fiat transactions
- **6-Confirmation Settlement**: Standard for crypto transactions
- **Cross-Border**: <500ms settlement across borders
- **Multi-Rail**: SWIFT, SEPA, FEDWIRE, ACH, CHAPS, RTP support

### Multi-Currency Support
Supported currencies: EUR, USD, ZAR, USDT, USDC, BTC, ETH, BNB, SOL

### Security Features
- Quantum-resistant encryption (CRYSTALS-Kyber-1024)
- Multi-signature authorization for high-value transactions
- LICK authentication system
- Real-time anomaly detection with SniffSniff AI
- Geographic redundancy (DE > CH > US > SG)

### Compliance
- ISO20022 messaging
- Real-time AML/KYC screening
- OFAC sanctions screening (15-second refresh)
- FATF travel rule compliance
- Multi-jurisdiction support (Tier1-Tier5)

### Automated Documentation
- PDF generation for all payments
- MT103 and PACS008 message creation
- Compliance tracking and audit trails
- Multi-level trace generation (Hummingbird, SniffSniff)

## Monitoring & Operations

### Health Checks

```bash
# Check all services
kubectl get pods -n default -l layer=koreiso-superpak

# Check specific layer
kubectl get pods -n default -l app=korehq

# View logs
kubectl logs -n default -l app=korenet-api --tail=100
```

### Scaling

```bash
# Manual scaling
kubectl scale deployment/api -n default --replicas=5

# Auto-scaling is configured (3-10 replicas, 70% CPU threshold)
kubectl get hpa -n default
```

### Ingress Status

```bash
# Check all ingresses
kubectl get ingress -n default

# Check specific ingress
kubectl describe ingress api -n default
```

### Certificate Verification

```bash
# Verify TLS certificates
kubectl get secrets -n default | grep wildcardcloudcert

# Check certificate details
kubectl describe secret wildcardcloudcert -n default
```

## Troubleshooting

### ImagePullBackOff Errors

```bash
# Check if image exists in registry
az acr repository show-tags \
  --name korenetsacr \
  --repository korenet/api

# Rebuild and push image
docker build -t korenetsacr.azurecr.io/api:77777.7.7 \
  -f KoreNet.API/Dockerfile .
docker push korenetsacr.azurecr.io/api:77777.7.7
```

### CrashLoopBackOff Errors

```bash
# View container logs
kubectl logs <pod-name> -n default

# Describe pod for events
kubectl describe pod <pod-name> -n default

# Check environment variables
kubectl exec <pod-name> -n default -- env
```

### Ingress Not Working

```bash
# Check nginx ingress controller
kubectl get pods -n ingress-nginx

# Check ingress configuration
kubectl describe ingress <service-name> -n default

# Verify DNS resolution
nslookup api.korenet.cloud

# Test endpoint
curl -k https://api.korenet.cloud/health
```

### gRPC Connection Issues

```bash
# Test gRPC endpoint with grpcurl
grpcurl -insecure \
  fabric-data.korenet.cloud:443 \
  list

# Check gRPC ingress annotations
kubectl get ingress fabric-data -n default -o yaml | grep backend-protocol
```

## Deployment Report

After deployment, a comprehensive report is generated:

```
/home/ubuntu/koreiso_deployment_report_YYYYMMDD_HHMMSS.json
```

Report includes:
- Version information
- Deployment duration
- Success/failure counts per layer
- Detailed service deployment status
- Timestamps for audit trail

## API Documentation

### Core Endpoints

```
GET  /health                          - Health check
GET  /metrics                         - Prometheus metrics
POST /api/v1/auth/login               - Authentication
POST /api/v1/transfers/swift          - SWIFT transfer
POST /api/v1/vaults/create            - Create vault
GET  /api/v1/dashboard/summary        - Dashboard data
```

### Transfer Example

```bash
curl -X POST https://api.korenet.cloud/api/v1/transfers/swift \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "amount": "100000",
    "currency": "EUR",
    "beneficiary": "BENEFICIARY_NAME",
    "beneficiaryAccount": "IBAN",
    "swift": "BANKCODE",
    "reference": "PAYMENT_REF"
  }'
```

## Performance Targets

- **TPS**: 100,000+ transactions per second
- **Latency**: <500ms for cross-border settlement
- **Uptime**: 99.99% SLA
- **Settlement**: T+0 for fiat, 6 confirmations for crypto
- **Scalability**: Auto-scaling 3-10 replicas per service

## Security Best Practices

1. **Never expose secrets in logs or configuration files**
2. **Use Azure Key Vault for all sensitive data**
3. **Rotate keys according to schedule**:
   - Root keys: 90 days
   - Transaction keys: 24 hours
   - Backup keys: 180 days
4. **Enable pod security policies**
5. **Use network policies for traffic control**
6. **Regular security audits and penetration testing**

## Support

For issues or questions:
- Architecture documentation: `KOREISO_SUPERPAK_ARCHITECTURE.md`
- Deployment logs: Check deployment report JSON
- System monitoring: korepulse.korenet.cloud
- Health dashboard: admin.korenet.cloud

## Version Information

- **Container Version**: 77777.7.7
- **.NET Framework**: 9.0
- **Kubernetes**: AKS (akskoreneet)
- **Registry**: korenetsacr.azurecr.io
- **Namespace**: default

## Patent Information

Patented by Livinci Codex Labs & General Benjii Command Center:
- 6-Layer Financial Architecture
- LICK Authentication System
- Universal Liquidity Layer (ULL)
- Gyro Rebalancing Algorithm
- QU.E.S.T. Quantum System

© 2025 Kore Collective Pty Ltd. All Rights Reserved.
