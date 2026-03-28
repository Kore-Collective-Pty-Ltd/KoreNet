# KoreVault Credit Reconciliation System v2.0

## Overview

The KoreVault Automated Credit Reconciliation System is a comprehensive, production-ready solution for multi-currency blockchain transaction monitoring, automated credit processing, and comprehensive reconciliation with military-grade security and world-expert level automation.

## Features

### Core Capabilities
- **Multi-Currency Blockchain Monitoring**: ETH, USDT, BNB, BTC with real-time transaction detection
- **Automated Credit Processing**: Duplicate detection, auto-credit, conflict resolution
- **Comprehensive Audit Trail**: Full logging with Teams/email notifications
- **Emergency Override**: Manual credit actions with detailed audit logs
- **High Availability**: Multi-node deployment with PostgreSQL replication
- **Reconciliation Engine**: Auto-scan uncredited transactions with daily/hourly reporting

### Integration Suite
- **Sentinel Personas**: Expert-level trace monitoring across all transactions
- **Sniff Sniff**: Military-grade monitoring with real-time analysis
- **Hummingbird**: Deep tracing at levels 1-5 with behavioral analysis
- **Kore.AI**: Enterprise-level persona integration in all interfaces
- **Devin.AI**: World Expert automation with engageable interfaces

### Azure Integration
- **EventGrid**: Event-driven architecture for cross-module communication
- **SignalR**: Real-time notifications and live updates
- **Microsoft Fabric**: Cross-level data integration and analytics
- **AI Foundry (rth project)**: NVIDIA AI Hub integration
- **Azure Machine Learning**: GPU-enabled ML with NVIDIA resources

### Orchestration
- **Cross-Module Integration**: Tight integration across all KoreNet modules
- **Cross-Level Integration**: Seamless communication between all layers
- **Parallel Processing**: 20 concurrent operations
- **Validation Level**: Expert-grade validation
- **Certification Standard**: World Expert
- **Deployment Automation**: Military-grade automation

## Architecture

### Components

1. **Blockchain Monitor Service**
   - Scans ETH, USDT, BNB, BTC blockchains every 60 seconds
   - Requires 12 confirmations before credit
   - Detects uncredited transactions automatically

2. **Credit Processor Service**
   - Auto-credits confirmed transactions
   - Duplicate detection and prevention
   - Conflict resolution (skip existing)
   - 30-second processing timeout
   - Multi-currency support

3. **Audit Trail Service**
   - Comprehensive logging to credit_audit table
   - Detailed transaction history
   - Failure notifications (Teams/email)
   - Processing time metrics

4. **Integration Services**
   - KoreID: User validation and status checking
   - KoreNation: Account status monitoring
   - KoreNow: Real-time notifications
   - Sentinel Personas: Expert trace engagement
   - Sniff Sniff: Military-grade monitoring
   - Hummingbird: Deep tracing (L1-L5)

5. **Reconciliation Service**
   - Auto-scan for uncredited transactions
   - Daily/hourly report generation
   - Email and dashboard distribution
   - Comprehensive reporting

6. **Emergency Override Controller**
   - Manual credit execution
   - Retry failed credits
   - Vault lock/unlock
   - Uncredited transaction query

## Deployment

### Prerequisites
- Azure Kubernetes Service (AKS) cluster: akskoreneet
- Azure Container Registry: korenetsacr.azurecr.io
- PostgreSQL 16 with replication
- Redis and RabbitMQ for caching/messaging

### Configuration

**Environment Variables:**
```bash
# Database
DB_CONNECTION_STRING="Host=postgres;Port=5432;Database=koreops;..."

# Blockchain Providers
ETH_PROVIDER="https://mainnet.infura.io/v3/YOUR_PROJECT_ID"
BNB_PROVIDER="https://bsc-dataseed.binance.org/"

# Integration URLs
KOREID_BASE_URL="https://koreid.korenet.cloud"
KORENATION_BASE_URL="https://korenation.korenet.cloud"
KORENOW_BASE_URL="https://korenow.korenet.cloud"
SENTINEL_BASE_URL="https://sentinel.korenet.cloud"
SNIFFSNIFF_BASE_URL="https://sniffsniff.korenet.cloud"
HUMMINGBIRD_BASE_URL="https://hummingbird.korenet.cloud"

# Azure Services
AZURE_EVENTGRID_TOPIC_ENDPOINT="https://korenet-events.eastus-1.eventgrid.azure.net/..."
AZURE_SIGNALR_CONNECTION_STRING="..."
AZURE_FABRIC_WORKSPACE_ID="..."
AZURE_AI_FOUNDRY_ENDPOINT="..." # rth project
AZURE_ML_WORKSPACE="korenet-ml"
```

### Helm Deployment

```bash
# Deploy with Helm
helm upgrade --install korevault-credit-recon \
  Infrastructure/helm/korenet-umbrella/charts/korevault-credit-reconciliation \
  --namespace default \
  --set image.tag=7777.7.7 \
  --wait --timeout 10m

# Verify deployment
kubectl get pods -l app.kubernetes.io/name=korevault-credit-reconciliation

# Check logs
kubectl logs -f deployment/korevault-credit-recon-korevault-credit-reconciliation
```

### Docker Compose (Development)

```bash
cd KoreVault.CreditReconciliation
docker-compose up -d
```

## API Endpoints

### Health Check
```
GET /health
```

### Emergency Override

**Manual Credit:**
```
POST /api/EmergencyOverride/manual-credit
{
  "txHash": "0x...",
  "userId": "user_123",
  "adminUserId": "admin_456",
  "reason": "Manual intervention required"
}
```

**Retry Failed Credits:**
```
POST /api/EmergencyOverride/retry-failed
{
  "adminUserId": "admin_456",
  "maxRetries": 3
}
```

**Lock Vault:**
```
POST /api/EmergencyOverride/lock-vault
{
  "vaultId": "user_123-ETH",
  "adminUserId": "admin_456",
  "reason": "Suspicious activity detected"
}
```

**Uncredited Transactions:**
```
GET /api/EmergencyOverride/uncredited-transactions?limit=100
```

## Database Schema

### blockchain_transactions
- Transaction hash, currency, addresses
- Amount, confirmations, status
- User ID, vault ID, credit timestamps
- Error tracking and retry counts

### credit_audit
- Complete audit trail
- Action, status, details
- Processing time metrics
- Notification tracking

### vault_balances
- Vault ID, currency, balance
- Pending credits/debits
- Lock status and reason
- Optimistic concurrency (version)

### reconciliation_reports
- Report date, type (daily/hourly)
- Transaction counts and amounts
- Sent status (email/dashboard)

## Monitoring & Alerts

### Critical Alerts
- Failed credit operations
- Database downtime
- Node failures
- Processing errors

### Channels
- Teams webhooks
- Email notifications
- Dashboard alerts

### Metrics
- Transactions processed
- Transactions failed
- Average processing time
- System health status

## Security

### Military-Grade Features
- SSL/TLS enabled
- Role-based access control
- API key authentication
- Audit trail immutability
- Multi-node failover
- Encrypted communications

### Certification Levels
- Standard: Basic operations
- Advanced: Enhanced monitoring
- Expert: AI-driven validation
- Master: Cross-module orchestration
- Enterprise: Full automation
- World Expert: Complete integration
- Military: Maximum security

## Version

**Current Version:** 7777.7.7

**Release Date:** October 14, 2025

**Container Image:** korenetsacr.azurecr.io/korevault-credit-reconciliation:7777.7.7

## Support

For issues or questions:
- Email: ops@korenet.cloud
- Documentation: https://docs.korenet.cloud
- Teams: #korevault-support

## License

© 2024-2025 Kore Collective Pty Ltd. All rights reserved.
