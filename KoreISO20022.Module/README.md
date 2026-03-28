# KoreISO20022 Module - Bitcoin-SWIFT Bridge

## Overview

The KoreISO20022 Module provides ISO 20022-compatible message layer integration for Bitcoin-SWIFT bridge operations in the KoreNet ecosystem. This module enables seamless conversion between Bitcoin transactions and SWIFT/ISO 20022 messages, with dual-layer validation and automatic reconciliation.

## Features

### 1. ISO 20022 Message Support
- **pacs.008** (FIToFICstmrCdtTrf): Customer credit transfer messages
- **pacs.002** (FIToFIPmtStsRpt): Payment status report messages
- Bitcoin TXID embedded in `<EndToEndId>` field
- UETR (Unique End-to-End Transaction Reference) in `<InstrId>` field

### 2. JSON ↔ ISO 20022 Mapping
Automatic conversion between JSON and ISO 20022 XML formats:

```json
{
  "txid": "a9b3...efc1",
  "uetr": "550e8400-e29b-41d4-a716-446655440000",
  "sender_account": "BTC_1FfmbHfnpaZjKFvyi1okTjJJusN455paPH",
  "receiver_account": "SWIFT_US1234567890",
  "amount": "5000000",
  "currency": "USD",
  "bridge": "BTC-FIAT",
  "iso_message": {
    "msg_type": "pacs.008",
    "end_to_end_id": "BTC-TXID-a9b3...efc1",
    "instructing_agent": "BIC:BTCNODE",
    "instructed_agent": "BIC:FIATBANK",
    "amount": "5000000",
    "currency": "USD"
  }
}
```

### 3. Dual-Layer Validator
Validates both Bitcoin and SWIFT settlement:

- **Bitcoin Validator**: Checks TXID confirmations (default: 3 blocks)
- **SWIFT Validator**: Confirms bank settlement (SWIFT ACK)
- **Unified Proof**: Writes to shared ledger with state: `confirmed_both`
- **Proof Hash**: `merkle_txid + swift_ack_hash`

### 4. Settlement Relay Node
Background service that continuously reconciles pending transfers:

- Monitors Bitcoin confirmations
- Polls SWIFT settlement status
- Auto-reconciles when both layers confirm
- Configurable reconciliation interval (default: 5 seconds)

### 5. Hash Verification Layer
Unified audit trail for regulators:

```
hash = sha256(txid + uetr + timestamp + amount)
```

Stored in both Bitcoin and SWIFT ledgers for complete auditability.

## Architecture

```
┌─────────────────┐
│  Bitcoin Node   │
│  (TXID Source)  │
└────────┬────────┘
         │
         ▼
┌─────────────────────────┐
│  Bridge Relay Service   │
│  - Monitors Bitcoin     │
│  - Monitors SWIFT       │
│  - Auto-reconciles      │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│  Dual Layer Validator   │
│  - Bitcoin: 3 blocks    │
│  - SWIFT: ACK received  │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│  ISO 20022 Mapping      │
│  - JSON → XML           │
│  - XML → JSON           │
│  - PACS.008/002         │
└────────┬────────────────┘
         │
         ▼
┌─────────────────────────┐
│  SWIFT Network          │
│  (Settlement)           │
└─────────────────────────┘
```

## API Endpoints

### Orchestrate Payment (NEW - Comprehensive Cross-Module Integration)
```http
POST /api/ISO20022Bridge/orchestrate-payment
Content-Type: application/json

{
  "bitcoinTxId": "bitcoin_transaction_hash",
  "uetr": "unique_end_to_end_reference",
  "amount": 5000000,
  "currency": "USD",
  "senderAccount": "BTC_address_or_account",
  "receiverAccount": "SWIFT_account",
  "messageType": "pacs.008",
  "vaultId": "vault_id_optional",
  "escrowContractAddress": "escrow_contract_optional"
}
```

**Features:**
- Integrates with KoreOrchestrator for military-grade security
- AI/ML risk assessment with NVIDIA AI Foundry
- Cross-module validation (KorePulse, KoreID, KoreGuard, KoreRouter, KoreSettlement, Symbolic, Passport, KoreNow)
- Escrow smart contract integration
- Comprehensive audit trail with unified hash

### Process Bridge Transfer
```http
POST /api/ISO20022Bridge/process-bridge-transfer
Content-Type: application/json

{
  "txid": "bitcoin_transaction_hash",
  "uetr": "unique_end_to_end_reference",
  "sender_account": "BTC_address_or_account",
  "receiver_account": "SWIFT_account",
  "amount": 5000000,
  "currency": "USD"
}
```

### Generate PACS.008 Message
```http
POST /api/ISO20022Bridge/generate-pacs008
Content-Type: application/json

{
  "txid": "bitcoin_transaction_hash",
  "uetr": "unique_end_to_end_reference",
  "amount": 5000000,
  "currency": "USD",
  "senderAccount": "BTC_address",
  "receiverAccount": "SWIFT_account"
}
```

### Validate Bridge
```http
POST /api/ISO20022Bridge/validate-bridge
Content-Type: application/json

{
  "txid": "bitcoin_transaction_hash",
  "uetr": "unique_end_to_end_reference",
  "amount": 5000000,
  "timestamp": "2025-10-22T10:00:00Z"
}
```

### Get Pending Reconciliations
```http
GET /api/ISO20022Bridge/pending-reconciliations
```

### Manual Reconciliation
```http
POST /api/ISO20022Bridge/reconcile-transfer
Content-Type: application/json

{
  "txid": "bitcoin_transaction_hash",
  "uetr": "unique_end_to_end_reference"
}
```

## Configuration

### appsettings.json
```json
{
  "BridgeRelay": {
    "Chain": "bitcoin",
    "Fiat": "swift",
    "ReconcileIntervalSeconds": 5,
    "MinimumBitcoinConfirmations": 3,
    "EnableAutoReconciliation": true
  },
  "KoreChain": {
    "Validators": {
      "Bitcoin": {
        "NodeUrl": "https://bitcoin-mainnet.public.blastapi.io",
        "RpcUser": "bitcoin",
        "RpcPassword": "bitcoin123",
        "Network": "mainnet"
      }
    }
  },
  "SwiftNet": {
    "GatewayUrl": "https://api.korenet.cloud/api/swiftnet"
  }
}
```

### Environment Variables
```bash
ASPNETCORE_ENVIRONMENT=Production
BridgeRelay__ReconcileIntervalSeconds=5
BridgeRelay__MinimumBitcoinConfirmations=3
KoreChain__Validators__Bitcoin__NodeUrl=https://bitcoin-mainnet.public.blastapi.io
SwiftNet__GatewayUrl=https://api.korenet.cloud/api/swiftnet
```

## Deployment

### Docker
```bash
docker build -t korenetsacr.azurecr.io/korenet/koreiso20022-module:77777.7.7 .
docker push korenetsacr.azurecr.io/korenet/koreiso20022-module:77777.7.7
```

### Kubernetes (Helm)
```bash
helm install koreiso20022 ./Infrastructure/helm/korenet-umbrella/charts/koreiso20022-module \
  --namespace korenet \
  --set image.tag=77777.7.7
```

### Access
- **API**: https://iso20022.korenet.cloud
- **Swagger**: https://iso20022.korenet.cloud/swagger

## Integration with KoreNet API

The KoreNet API includes a `BitcoinSwiftBridgeController` that proxies requests to the ISO 20022 module:

```http
POST /api/BitcoinSwiftBridge/process-bridge-transfer
POST /api/BitcoinSwiftBridge/generate-pacs008
POST /api/BitcoinSwiftBridge/validate-bridge
GET  /api/BitcoinSwiftBridge/pending-reconciliations
POST /api/BitcoinSwiftBridge/reconcile-transfer
```

## Validation States

- `confirmed_both`: Both Bitcoin (3+ confirmations) and SWIFT (ACK received) confirmed
- `bitcoin_confirmed_swift_pending`: Bitcoin confirmed, waiting for SWIFT ACK
- `swift_confirmed_bitcoin_pending`: SWIFT ACK received, waiting for Bitcoin confirmations
- `both_pending`: Neither layer confirmed yet
- `validation_error`: Error during validation process

## Audit Trail

Every bridge operation generates:
1. **KoreID**: Unique transaction identifier
2. **Bitcoin Validation**: TXID, confirmations, merkle root
3. **SWIFT Validation**: UETR, ACK status, settlement status
4. **Proof Hash**: SHA256(txid + uetr + timestamp + amount)
5. **Audit Logs**: Complete operation history in KoreNet audit trail

## Security

- LICK (Ledger-Independent Cryptographic Keying) authentication
- HMAC-SHA256 signatures for inter-service communication
- TLS/mTLS for all network communications
- Zero Trust security model
- Replay attack protection (±120s timestamp tolerance)

## Monitoring

- Prometheus metrics at `/metrics`
- Health checks at `/health`
- OpenTelemetry tracing with Sentinel integration
- RabbitMQ message bus for event notifications

## Compliance

- Basel III/IV capital adequacy validation
- FATF Travel Rule compliance
- OFAC sanctions screening
- Complete audit trail for regulatory reporting
- ISO 20022 message format compliance

## Support

For issues or questions:
- GitHub Issues: https://github.com/Kore-Collective-Pty-Ltd/KoreNet/issues
- Documentation: https://docs.korenet.cloud
- Email: support@korenet.cloud
