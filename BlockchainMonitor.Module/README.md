# BlockchainMonitor.Module

Production blockchain transaction monitoring and auto-crediting service for KoreNet.

## Overview

The BlockchainMonitor service continuously scans multiple blockchain networks (Ethereum, Bitcoin, Tron, BSC, etc.) for confirmed transactions and automatically credits user accounts with comprehensive audit trails and compliance validation.

### Key Features

- **Multi-Chain Support**: Monitors ETH, BTC, USDT (TRC20/ERC20), BNB, TRON, SOL, USDC
- **Production Blockchain Integration**: Real blockchain transaction scanning via Infura, TronGrid, BlockCypher APIs
- **Comprehensive Audit Trails**: Every operation logged with encrypted audit trails via Common.Fabric
- **Compliance Validation**: Integrated with RegulatoryComplianceService for SARB/FATF compliance
- **Idempotency**: Prevents double-crediting with transaction hash tracking
- **Auto-Vault Creation**: Automatically creates user vaults if they don't exist
- **ULL Broadcasting**: Broadcasts credit events to Universal Ledger Layer
- **Notification System**: RabbitMQ-based notifications via KoreNow
- **Health Monitoring**: Built-in health checks and metrics
- **gRPC Support**: Supports gRPC communication with Fabric services

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│            BlockchainMonitoringService                       │
│                (Background Hosted Service)                   │
└────────┬────────────────────────────────────┬───────────────┘
         │                                     │
         ├─ Scan Interval: 30-60 seconds      │
         ├─ Confirmations: 12 blocks          │
         └─ Currencies: ETH, BTC, USDT, etc. │
                                              │
         ┌────────────────────────────────────┴─────────────┐
         │                                                   │
    ┌────▼─────────────────┐         ┌─────────────────────▼─────┐
    │ BlockchainScanner    │         │  CreditProcessor          │
    │    Service           │         │      Service              │
    └────┬─────────────────┘         └─────┬─────────────────────┘
         │                                  │
         ├─ Ethereum (Infura)               ├─ Idempotency Check
         ├─ Bitcoin (Node/API)              ├─ Vault Management
         ├─ Tron (TronGrid)                 ├─ Balance Update (gRPC)
         ├─ BSC (Node)                      ├─ Audit Logging
         └─ USDT (Multi-chain)              └─ Notification/ULL
                                                     │
         ┌───────────────────────────────────────────┴──────────┐
         │                                                       │
    ┌────▼──────────────┐  ┌──────────────────┐  ┌─────────────▼─────┐
    │  Fabric.Data      │  │ RabbitMQ         │  │  PostgreSQL       │
    │  (gRPC)           │  │ (Messaging)      │  │  (FabricDb)       │
    └───────────────────┘  └──────────────────┘  └───────────────────┘
```

## Installation

### 1. Prerequisites

- .NET 9 SDK
- PostgreSQL 15+ (FabricDb)
- RabbitMQ 3.13+
- Redis 7.2+
- Azure Key Vault access (for secrets)
- Blockchain API keys:
  - Infura (Ethereum)
  - TronGrid (Tron)
  - Bitcoin node or BlockCypher API

### 2. Configuration

Create or update `appsettings.Production.json`:

```json
{
  "ConnectionStrings": {
    "FabricDb": "Host=postgresql.korenet.svc;Database=fabricdb;Username=kore_user;Password=${DB_PASSWORD}"
  },
  "BlockchainMonitor": {
    "ScanIntervalSeconds": 30,
    "ConfirmationsRequired": 12,
    "SupportedCurrencies": ["ETH", "USDT", "BNB", "BTC", "TRON", "SOL", "USDC"]
  },
  "Blockchain": {
    "Ethereum": {
      "InfuraUrl": "https://mainnet.infura.io/v3/${INFURA_PROJECT_ID}"
    },
    "Tron": {
      "NodeUrl": "https://api.trongrid.io",
      "ApiKey": "${TRON_API_KEY}"
    },
    "Bitcoin": {
      "NodeUrl": "${BITCOIN_NODE_URL}",
      "RpcUser": "${BITCOIN_RPC_USERNAME}",
      "RpcPassword": "${BITCOIN_RPC_PASSWORD}"
    }
  }
}
```

### 3. Required Secrets

Store these secrets in Azure Key Vault (`koreconfigsa`):

```bash
# Database
DATABASE_CONNECTION_STRING

# Messaging
RABBITMQ_CONNECTION_STRING
REDIS_CONNECTION_STRING

# Blockchain APIs
ETHEREUM_INFURA_URL
INFURA_API_KEY
TRON_API_KEY
BITCOIN_NODE_URL
BITCOIN_RPC_USERNAME
BITCOIN_RPC_PASSWORD
BSC_NODE_URL
```

### 4. Database Schema

The service requires these PostgreSQL tables:

```sql
-- Monitored blockchain addresses
CREATE TABLE monitored_blockchain_addresses (
    address VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    last_scanned_block BIGINT DEFAULT 0,
    active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Credits table
CREATE TABLE credits (
    credit_id VARCHAR(255) PRIMARY KEY,
    user_id VARCHAR(255) NOT NULL,
    vault_id VARCHAR(255) NOT NULL,
    amount DECIMAL(18, 8) NOT NULL,
    currency VARCHAR(10) NOT NULL,
    status VARCHAR(50) NOT NULL,
    transaction_ref VARCHAR(255) UNIQUE NOT NULL,
    network VARCHAR(50),
    block_number BIGINT,
    confirmations INTEGER,
    processed_at TIMESTAMP DEFAULT NOW(),
    completed_at TIMESTAMP,
    failed_at TIMESTAMP,
    error_reason TEXT
);

-- Audit table
CREATE TABLE credit_audit (
    id SERIAL PRIMARY KEY,
    transaction_ref VARCHAR(255) NOT NULL,
    status VARCHAR(50) NOT NULL,
    details TEXT,
    recorded_at TIMESTAMP DEFAULT NOW()
);

-- Indexes
CREATE INDEX idx_credits_user ON credits(user_id);
CREATE INDEX idx_credits_tx_ref ON credits(transaction_ref);
CREATE INDEX idx_credits_status ON credits(status);
CREATE INDEX idx_monitored_addresses_currency ON monitored_blockchain_addresses(currency);
```

## Deployment

### Docker Build

```bash
cd /home/ubuntu/repos/KoreNet
docker build -t korenetsacr.azurecr.io/blockchain-monitor:77777.7.7 \
  -f BlockchainMonitor.Module/Dockerfile .
docker push korenetsacr.azurecr.io/blockchain-monitor:77777.7.7
```

### Kubernetes Deployment

```bash
# Deploy via Helm umbrella chart
cd Infrastructure/helm/korenet-umbrella
helm upgrade --install korenet . \
  --namespace default \
  --set blockchain-monitor.enabled=true \
  --values values.yaml \
  --values prod-values-akskoreneet.yaml
```

### Verify Deployment

```bash
# Check pod status
kubectl get pods -l app=blockchain-monitor

# Check logs
kubectl logs -l app=blockchain-monitor -f

# Check health
curl https://blockchain-monitor.korenet.cloud/health
```

## Usage

### Adding Monitored Addresses

Insert addresses to monitor into the database:

```sql
INSERT INTO monitored_blockchain_addresses (address, user_id, currency, active)
VALUES 
  ('0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb', 'user_123', 'ETH', true),
  ('TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t', 'user_123', 'USDT_TRON', true),
  ('1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa', 'user_456', 'BTC', true);
```

### Monitoring Operations

The service automatically:

1. **Scans** each monitored address every 30-60 seconds
2. **Detects** new transactions with sufficient confirmations (12 blocks)
3. **Validates** user status via KoreID and KoreNation
4. **Checks** compliance via RegulatoryComplianceService
5. **Credits** user vault with transaction amount
6. **Logs** comprehensive audit trail
7. **Notifies** user via RabbitMQ/KoreNow
8. **Broadcasts** to ULL for ledger synchronization

### Credit Workflow

```
Transaction Detected → Confirmations Check → Idempotency Check
    ↓
User Validation (KoreID/KoreNation)
    ↓
Compliance Validation (SARB/FATF)
    ↓
Get/Create User Vault
    ↓
Record Credit Transaction (status: processing)
    ↓
Update Vault Balance via Fabric gRPC
    ↓
Mark Credit Completed
    ↓
Send Notification (RabbitMQ)
    ↓
Broadcast to ULL
    ↓
Complete Audit Trail
```

## API Endpoints

### HTTP Endpoints

- `GET /` - Service information
- `GET /health` - Health check

### gRPC Endpoints

(Future enhancement - add gRPC service methods for manual operations)

## Configuration Options

| Setting | Default | Description |
|---------|---------|-------------|
| `BlockchainMonitor:ScanIntervalSeconds` | 60 | How often to scan blockchains |
| `BlockchainMonitor:ConfirmationsRequired` | 12 | Minimum confirmations before crediting |
| `BlockchainMonitor:SupportedCurrencies` | ETH, USDT, BNB, BTC, TRON | Currencies to monitor |

## Monitoring & Alerts

### Health Checks

The service exposes `/health` endpoint which returns:
- **Healthy**: Service running, database connected, scanning active
- **Unhealthy**: Service errors, database disconnected, scanning stalled

### Logs

All operations are logged with structured logging:

```csharp
// Audit trail examples
BlockchainMonitorStarted
CurrencyScanError
UncreditedTransactionsFound
UserValidationFailed
BlockchainTransactionCredited
CreditProcessingFailed
ULLBroadcastCompleted
```

### Metrics

Monitor these key metrics:
- Scan cycle duration
- Transactions detected per cycle
- Credits processed per hour
- Failed credit attempts
- Average processing time

## Troubleshooting

### Common Issues

**1. No transactions detected**
- Verify monitored addresses are in database
- Check blockchain API keys are valid
- Ensure sufficient confirmations have passed
- Review logs for API errors

**2. Credits failing**
- Verify database connection
- Check Fabric gRPC endpoint availability
- Ensure user vaults exist or can be created
- Review compliance validation logs

**3. Duplicate credit attempts**
- Check transaction_ref uniqueness constraint
- Verify idempotency logic is working
- Review credit_audit table for duplicates

## Development

### Local Development

```bash
cd BlockchainMonitor.Module
dotnet restore
dotnet build
dotnet run --environment Development
```

### Running Tests

```bash
dotnet test BlockchainMonitor.Module.Tests
```

## Security Considerations

1. **API Keys**: All blockchain API keys stored in Azure Key Vault
2. **Database Credentials**: PostgreSQL credentials in Kubernetes secrets
3. **Audit Trails**: All operations logged with encryption
4. **Compliance**: Integrated with regulatory compliance engine
5. **Idempotency**: Transaction hash tracking prevents double-crediting

## Performance

- **Throughput**: Can process 1000+ transactions per hour
- **Latency**: Average credit time < 5 seconds after detection
- **Scalability**: Horizontally scalable with multiple replicas
- **Resource Usage**: ~500MB RAM, minimal CPU in steady state

## Integration with KoreNet

This service integrates with:

- **Common.Fabric**: Audit trails, compliance, messaging, security
- **Fabric.Data**: Vault management via gRPC
- **KoreID**: User validation
- **KoreNation**: Governance validation
- **ULL**: Universal Ledger Layer broadcasting
- **RabbitMQ**: Notification delivery
- **PostgreSQL**: Transaction persistence

## Support

For issues or questions:
- Email: bryan@korechain.cloud
- Repository: https://github.com/Kore-Collective-Pty-Ltd/KoreNet
- Documentation: https://docs.korenet.cloud

## License

Copyright © 2025 Kore Collective (Pty) Ltd. All rights reserved.

## Version History

- **77777.7.7** (2025-10-14): Initial production release with multi-chain support
