# Bitcoin ↔ Fiat Bridge Implementation

## Overview

This implementation solves the core challenges of bridging Bitcoin (UTXO model) with traditional fiat banking systems (account ledgers) by providing:

1. **ISO 20022 Message Mapping** - Maps Bitcoin transactions to ISO 20022 PACS.008 format with TXID embedding
2. **UTXO to Account Reconciliation** - Resolves settlement mismatch and prevents "ghost pending" states
3. **Dual-Layer Validation** - Validates both Bitcoin confirmations (3 blocks) and SWIFT ACK
4. **Bridge Relay Service** - Continuous monitoring and reconciliation (5-second intervals)
5. **Unified Audit Trail** - SHA256 hash comparison layer for regulators and auditors

## Architecture

```
┌─────────────────┐         ┌──────────────────┐         ┌─────────────────┐
│  Bitcoin Node   │────────▶│  Bridge Relay    │────────▶│  SWIFT Network  │
│  (UTXO Model)   │         │  Service         │         │  (Account Model)│
└─────────────────┘         └──────────────────┘         └─────────────────┘
        │                            │                            │
        │                            ▼                            │
        │                   ┌──────────────────┐                 │
        │                   │ ISO 20022 Mapper │                 │
        │                   │ (PACS.008/002)   │                 │
        │                   └──────────────────┘                 │
        │                            │                            │
        ▼                            ▼                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      Dual-Layer Validator                           │
│  ┌──────────────────┐              ┌──────────────────┐            │
│  │ Bitcoin Layer    │              │ SWIFT Layer      │            │
│  │ (3 confirmations)│              │ (ACK validation) │            │
│  └──────────────────┘              └──────────────────┘            │
└─────────────────────────────────────────────────────────────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │ UTXO → Account           │
                        │ Reconciliation Service   │
                        └──────────────────────────┘
                                     │
                                     ▼
                        ┌──────────────────────────┐
                        │ Unified Audit Trail      │
                        │ (Shared Ledger)          │
                        │ state: confirmed_both    │
                        └──────────────────────────┘
```

## Key Components

### 1. ISO 20022 Message Mapper (`Iso20022MessageMapper.cs`)

**Purpose**: Maps Bitcoin transactions to ISO 20022 PACS.008 format with TXID embedding in EndToEndId field.

**Key Features**:
- Embeds Bitcoin TXID in EndToEndId field (format: `BTC-TXID-<txid>`)
- Generates UETR (Unique End-to-End Transaction Reference)
- Creates PACS.008 XML for payment initiation
- Creates PACS.002 XML for payment confirmation
- Bidirectional mapping (Bitcoin ↔ ISO 20022)

**API Methods**:
```csharp
Task<Iso20022Message> MapBitcoinToIso20022Async(BitcoinFiatBridgeRequest request)
Task<string> GeneratePacs008XmlAsync(Iso20022Message message)
Task<string> GeneratePacs002ConfirmationAsync(string originalMessageId, string uetr, string status)
Task<BitcoinFiatBridgeRequest> ParseIso20022ToBitcoinAsync(string iso20022Xml)
```

### 2. UTXO to Account Reconciliation Service (`UtxoAccountReconciliationService.cs`)

**Purpose**: Resolves settlement mismatch between Bitcoin UTXO model and fiat account ledgers.

**Key Features**:
- Tracks UTXO state (spent/unspent, confirmations)
- Manages account state (balance, pending credits/debits)
- Prevents "ghost pending" states
- Requires 3 Bitcoin confirmations before crediting accounts
- Maintains transaction history

**API Methods**:
```csharp
Task<ReconciliationResult> ReconcileUtxoToAccountAsync(UtxoReconciliationRequest request)
Task<AccountState> GetAccountStateAsync(string accountId)
Task<UtxoState> GetUtxoStateAsync(string txid, int outputIndex)
Task<bool> MarkUtxoAsSpentAsync(string txid, int outputIndex, string spendingTxid)
Task<bool> CreditAccountAsync(string accountId, double amount, string reference)
```

### 3. Dual-Layer Validator Service (`DualLayerValidatorService.cs`)

**Purpose**: Validates both Bitcoin confirmations and SWIFT ACK before settlement.

**Key Features**:
- Layer 1: Bitcoin TXID confirmations (3 blocks required)
- Layer 2: SWIFT/Bank settlement ACK
- Writes to shared ledger with state: `confirmed_both`
- Generates Merkle proof for Bitcoin transactions
- Generates ACK hash for SWIFT acknowledgments

**API Methods**:
```csharp
Task<DualValidationResult> ValidateBothLayersAsync(DualValidationRequest request)
Task<BitcoinValidationResult> ValidateBitcoinLayerAsync(string txid, int requiredConfirmations = 3)
Task<SwiftValidationResult> ValidateSwiftLayerAsync(string uetr, string swiftReference)
Task<SharedLedgerEntry> WriteToSharedLedgerAsync(string txid, string uetr, string merkleProof, string swiftAckHash)
```

### 4. Bridge Relay Service (`BitcoinFiatBridgeRelayService.cs`)

**Purpose**: Background service that continuously monitors and reconciles Bitcoin transactions with SWIFT settlements.

**Key Features**:
- Runs as hosted service with 5-second reconciliation interval
- Orchestrates ISO 20022 mapping, dual-layer validation, and UTXO reconciliation
- Tracks transfer status (Initiated → Validated → Completed)
- Automatic retry for pending confirmations
- Handles both BTC_TO_FIAT and FIAT_TO_BTC directions

**API Methods**:
```csharp
Task<BridgeTransferResult> InitiateBridgeTransferAsync(BridgeTransferRequest request)
Task<BridgeTransferStatus> GetTransferStatusAsync(string transferId)
Task<List<BridgeTransferStatus>> GetPendingTransfersAsync()
Task ProcessReconciliationCycleAsync()
```

### 5. Unified Audit Trail Service (`UnifiedAuditTrailService.cs`)

**Purpose**: Generates and stores unified audit hashes for regulators and auditors.

**Key Features**:
- Generates unified hash: `sha256(txid + uetr + timestamp + amount)`
- Maintains audit chain with previous hash linking
- Stores in both Bitcoin and SWIFT ledgers
- Provides chain verification
- Tamper-proof audit trail

**API Methods**:
```csharp
Task<UnifiedAuditEntry> CreateAuditEntryAsync(UnifiedAuditRequest request)
Task<bool> VerifyAuditEntryAsync(string auditId)
Task<AuditVerificationResult> VerifyAuditChainAsync()
string GenerateUnifiedHash(string txid, string uetr, DateTime timestamp, double amount)
```

## REST API Endpoints

### Bridge Transfer Operations

**POST** `/api/bridge/btc-fiat/transfer`
- Initiate a Bitcoin to Fiat bridge transfer
- Request body: `BridgeTransferRequest`
- Response: `{ transferId, uetr, iso20022MessageId, message }`

**GET** `/api/bridge/btc-fiat/transfer/{transferId}/status`
- Get the status of a bridge transfer
- Response: `{ transferId, bitcoinTxId, uetr, status, bitcoinConfirmations, swiftAcknowledged }`

**GET** `/api/bridge/btc-fiat/transfers/pending`
- Get all pending bridge transfers
- Response: `{ count, transfers[] }`

### ISO 20022 Operations

**POST** `/api/bridge/btc-fiat/iso20022/generate`
- Generate ISO 20022 PACS.008 message from Bitcoin transaction
- Request body: `BitcoinFiatBridgeRequest`
- Response: `{ messageId, uetr, endToEndId, xml }`

### Validation Operations

**POST** `/api/bridge/btc-fiat/validate/dual-layer`
- Validate both Bitcoin and SWIFT layers
- Request body: `DualValidationRequest`
- Response: `{ validationId, state, bitcoinValid, swiftValid, sharedLedgerEntryId }`

**POST** `/api/bridge/btc-fiat/reconcile/utxo-to-account`
- Reconcile UTXO to account
- Request body: `UtxoReconciliationRequest`
- Response: `{ reconciliationId, status, utxoSpent, accountBalance }`

### Audit Operations

**POST** `/api/bridge/btc-fiat/audit/create`
- Create unified audit entry
- Request body: `UnifiedAuditRequest`
- Response: `{ auditId, unifiedHash, chainHash, timestamp }`

**GET** `/api/bridge/btc-fiat/audit/txid/{txid}`
- Get audit entry by Bitcoin transaction ID

**GET** `/api/bridge/btc-fiat/audit/uetr/{uetr}`
- Get audit entry by UETR

**POST** `/api/bridge/btc-fiat/audit/verify-chain`
- Verify audit chain integrity
- Response: `{ isValid, totalEntries, validEntries, invalidEntries }`

## Configuration

Configuration is stored in `bridge-config.json`:

```json
{
  "BitcoinFiatBridge": {
    "ReconciliationIntervalSeconds": 5,
    "RequiredBitcoinConfirmations": 3,
    "EnableAutoReconciliation": true,
    "Bitcoin": {
      "Network": "mainnet",
      "RpcEndpoint": "http://bitcoin-core.korenet.svc.cluster.local:8332"
    },
    "Swift": {
      "Network": "production",
      "MessageFormat": "ISO20022",
      "DefaultSenderBic": "KORENETVXXX"
    }
  }
}
```

## Deployment

The bridge service is deployed as part of the KoreBridge.Module:

1. **Service Registration**: Services are registered in `Common.Fabric/DependencyInjection.cs`
2. **Background Service**: Bridge relay runs as hosted service in `KoreBridge.Module/Program.cs`
3. **Controller**: REST API exposed via `BitcoinFiatBridgeController.cs`
4. **Helm Chart**: Deployed via KoreNet umbrella chart

## Usage Example

### Initiating a Bridge Transfer

```bash
curl -X POST https://bridge.korenet.cloud/api/bridge/btc-fiat/transfer \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "bitcoinTxId": "a9b3...efc1",
    "amount": 5000000,
    "currency": "USD",
    "direction": "BTC_TO_FIAT",
    "senderAccount": "BTC_1FfmbHfnpaZjKFvyi1okTjJJusN455paPH",
    "receiverAccount": "SWIFT_US1234567890",
    "senderBic": "BTCNODEXXX",
    "receiverBic": "FIATBANKXXX"
  }'
```

### Checking Transfer Status

```bash
curl -X GET https://bridge.korenet.cloud/api/bridge/btc-fiat/transfer/{transferId}/status \
  -H "Authorization: Bearer $TOKEN"
```

### Verifying Audit Chain

```bash
curl -X POST https://bridge.korenet.cloud/api/bridge/btc-fiat/audit/verify-chain \
  -H "Authorization: Bearer $TOKEN"
```

## Problem-Solution Mapping

### Problem 1: UTXO vs. Account Model Conflict
**Solution**: `UtxoAccountReconciliationService` tracks UTXO state and maps to account balances, preventing ghost pending states.

### Problem 2: Lack of Shared Identifier
**Solution**: `Iso20022MessageMapper` embeds Bitcoin TXID in EndToEndId field and generates UETR for SWIFT tracking.

### Problem 3: KYC / AML / Traceability Gap
**Solution**: `UnifiedAuditTrailService` maintains tamper-proof audit trail with origin metadata in both ledgers.

### Problem 4: E2E Validation Failure
**Solution**: `DualLayerValidatorService` validates both Bitcoin confirmations and SWIFT ACK, writing to shared ledger with state: `confirmed_both`.

## Security Features

- **LICK Authentication**: HMAC-SHA256 signatures for inter-service communication
- **Zero Trust**: All requests validated regardless of source
- **Military-Grade Security**: Enhanced security protocols
- **Audit Trail**: Immutable audit chain with blockchain anchoring
- **Multi-Signature**: Optional multi-signature support for high-value transfers

## Monitoring

- **Health Checks**: `/health` endpoint with bridge status
- **Metrics**: Prometheus-compatible metrics
- **Tracing**: OpenTelemetry distributed tracing
- **Logging**: Structured logging with audit trail

## Compliance

- **ISO 20022**: Full compliance with PACS.008 and PACS.002 standards
- **SWIFT**: Compatible with SWIFT network requirements
- **Basel III**: Risk-weighted asset calculations
- **FATF**: Travel Rule compliance
- **OFAC**: Sanctions screening integration

## Future Enhancements

1. **Lightning Network Support**: Add support for Bitcoin Lightning Network
2. **Multi-Chain Support**: Extend to Ethereum, Tron, and other blockchains
3. **Real-Time Streaming**: WebSocket support for real-time transfer updates
4. **Advanced Analytics**: ML-based fraud detection and risk scoring
5. **Automated Market Making**: Dynamic liquidity provision

## Support

For issues or questions, contact the KoreNet team at support@korenet.cloud
