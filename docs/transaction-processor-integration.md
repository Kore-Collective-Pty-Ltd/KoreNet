# KoreNet Transaction Processor Integration

This document describes the integration of the Python transaction processor into the KoreNet production service architecture.

## Overview

The transaction processor has been integrated into the KoreNet.API service as a new controller and service layer that:

- Provides REST APIs for transaction batch processing
- Listens to RabbitMQ events for real-time transaction processing
- Integrates with existing KoreNet services (audit, reconciliation, messaging)
- Supports both batch processing and document-based extraction
- Provides webhooks for external system integration

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   External      │    │   KoreNet.API    │    │   RabbitMQ      │
│   Systems       │    │                  │    │   Events        │
│                 │    │ ┌──────────────┐ │    │                 │
│ • Bank APIs     │───▶│ │Transaction   │ │◀──▶│ • vault.events  │
│ • Webhooks      │    │ │Processor     │ │    │ • bank.events   │
│ • Documents     │    │ │Controller    │ │    │ • compliance.*  │
└─────────────────┘    │ └──────────────┘ │    │ • settlement.*  │
                       │                  │    └─────────────────┘
                       │ ┌──────────────┐ │    
                       │ │Transaction   │ │    ┌─────────────────┐
                       │ │Processor     │ │◀──▶│   Database      │
                       │ │Service       │ │    │                 │
                       │ └──────────────┘ │    │ • Transactions  │
                       │                  │    │ • Ledger        │
                       │ ┌──────────────┐ │    │ • Audit Logs    │
                       │ │Event         │ │    └─────────────────┘
                       │ │Listener      │ │
                       │ │Service       │ │
                       │ └──────────────┘ │
                       └──────────────────┘
```

## API Endpoints

### Transaction Processing

#### POST /api/transactionprocessor/process-batch
Process a batch of transactions through the complete KoreNet flow.

**Request:**
```json
{
  "transactions": [
    {
      "id": "TX001",
      "currency": "USD",
      "amount": 10000.00,
      "status": "pending"
    }
  ],
  "bankAccounts": {
    "USD": "Citibank_Account_001",
    "EUR": "DeutscheBank_Account_001"
  },
  "maxAttempts": 3,
  "dryRun": false,
  "delaySeconds": 1.0
}
```

**Response:**
```json
{
  "success": true,
  "processedCount": 1,
  "failedCount": 0,
  "settlementReport": {
    "USD": 10000.00
  },
  "errors": [],
  "processingId": "proc_12345"
}
```

#### POST /api/transactionprocessor/process-from-docs
Extract and process transactions from KoreNet document formats.

**Request:**
```json
{
  "documentPaths": [
    "/docs/korenet_all_approved_vault_transfers_documentation.json",
    "/docs/4one7_movement_ledger_mirror_1754651172.json"
  ],
  "dryRun": false,
  "maxAttempts": 3
}
```

#### GET /api/transactionprocessor/status/{processingId}
Get the status of a processing session.

**Response:**
```json
{
  "processingId": "proc_12345",
  "status": "completed",
  "startedAt": "2025-10-06T10:00:00Z",
  "completedAt": "2025-10-06T10:05:00Z",
  "totalTransactions": 100,
  "processedTransactions": 98,
  "failedTransactions": 2,
  "errors": ["TX999 failed: Bank timeout"]
}
```

#### GET /api/transactionprocessor/settlement-report/{processingId}
Get the settlement report for a processing session.

**Response:**
```json
{
  "USD": 1250000.00,
  "EUR": 875000.00,
  "GBP": 625000.00
}
```

### Webhook Integration

#### POST /api/transactionprocessor/webhook/transaction-event
Webhook endpoint for external transaction events (requires LICK authentication).

**Request:**
```json
{
  "eventType": "bank_transfer_acknowledged",
  "transactionId": "TX001",
  "status": "acknowledged",
  "eventData": {
    "bankReference": "BNK123456",
    "timestamp": "2025-10-06T10:00:00Z"
  }
}
```

## Event Integration

The transaction processor listens to RabbitMQ events and processes them automatically:

### Listened Events

- **vault.transfer.created** - New vault transfers
- **bank.transfer.acknowledged** - Bank ACK/NACK responses
- **compliance.check.completed** - Compliance validation results
- **settlement.request** - Settlement batch requests

### Published Events

- **transaction.batch.completed** - Batch processing completion
- **transaction.reconciled** - Individual transaction reconciliation
- **transaction.event.*** - Webhook event relay

## Database Integration

The service uses the existing KoreNet database infrastructure with new tables:

### Tables Created

- `transactions` - Transaction processing records
- `ledger` - Reconciliation ledger entries

### Connection Configuration

Uses the standard KoreNet `FabricDb` connection string with SQLAlchemy for Python compatibility.

## Configuration

### Environment Variables

```bash
# Core transaction processor settings
TRANSACTION_PROCESSOR_ENABLED=true
TRANSACTION_PROCESSOR_MAX_BATCH_SIZE=100
TRANSACTION_PROCESSOR_DEFAULT_DELAY=1.0
TRANSACTION_PROCESSOR_MAX_ATTEMPTS=3

# Database
TRANSACTION_DB_PROVIDER=SqlServer
TRANSACTION_DB_TIMEOUT=30

# RabbitMQ exchanges
RABBITMQ_VAULT_EXCHANGE=korenet.vault.events
RABBITMQ_BANK_EXCHANGE=korenet.bank.events
RABBITMQ_COMPLIANCE_EXCHANGE=korenet.compliance.events
RABBITMQ_SETTLEMENT_EXCHANGE=korenet.settlement.events

# Feature flags
ENABLE_REAL_BANK_SUBMISSION=false
ENABLE_COMPLIANCE_VALIDATION=true
ENABLE_AUDIT_LOGGING=true
FEATURE_BATCH_PROCESSING=true
FEATURE_DOCUMENT_EXTRACTION=true
FEATURE_WEBHOOK_ENDPOINTS=true
FEATURE_RABBITMQ_LISTENER=true
```

### Kubernetes Secrets

```bash
# Required secrets
TRANSACTION_DB_CONNECTION - Database connection string
BANK_API_KEYS - Bank API authentication
LICK_HMAC_KEY - LICK authentication key
```

## Deployment

### Kubernetes Deployment

```bash
# Deploy transaction processor
./Scripts/deploy-transaction-processor.sh

# Check status
kubectl get pods -n korenet -l app=korenet-transaction-processor

# View logs
kubectl logs -f -n korenet -l app=korenet-transaction-processor
```

### Service Configuration

- **Replicas:** 2 (with HPA scaling to 10)
- **Resources:** 512Mi memory, 250m CPU (limits: 1Gi/500m)
- **Health checks:** Liveness and readiness probes configured
- **Ingress:** Available at `processor.korenet.cloud`

## Security

### Authentication

- **API Endpoints:** JWT Bearer token required (existing KoreNet auth)
- **Webhooks:** LICK HMAC authentication required
- **RabbitMQ:** Uses existing RabbitMQ credentials

### Authorization Policies

- **TransfersRead:** Read transaction status and reports
- **TransfersWrite:** Process transactions and batches

### Audit Logging

All transaction processing activities are logged to the KoreNet audit trail system.

## Integration Points

### With Existing KoreNet Services

1. **VaultHandler** - Vault-to-vault transfers trigger transaction processing
2. **TransferHandler** - Crypto transfers can be processed through the pipeline  
3. **AuditTrail** - All processing activities are audited
4. **ReconciliationService** - Transaction reconciliation integration
5. **MessageBus** - Event publishing and consumption

### With External Systems

1. **Bank APIs** - Transaction submission and confirmation
2. **Compliance Systems** - AML/KYC validation hooks
3. **Document Storage** - Real document extraction support
4. **Webhook Consumers** - External system event integration

## Monitoring

### Health Checks

- `/health/live` - Service liveness
- `/health/ready` - Service readiness  
- `/health` - Comprehensive health check

### Metrics

- Processing throughput
- Error rates
- Settlement totals
- Queue depths

### Logging

Structured JSON logging with correlation IDs for tracing transactions through the complete flow.

## Testing

### Unit Tests

Run the existing Python tests:
```bash
python -m pytest tests/test_transaction_processor.py
```

### Integration Tests

Test against the full KoreNet API:
```bash
# Test batch processing
curl -X POST https://processor.korenet.cloud/api/transactionprocessor/process-batch \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d @sample-batch.json

# Test status endpoint
curl -X GET https://processor.korenet.cloud/api/transactionprocessor/status/proc_12345 \
  -H "Authorization: Bearer $JWT_TOKEN"
```

### Load Testing

Use the existing KoreNet load testing framework with transaction processor endpoints.

## Migration Path

### Phase 1: Read-Only Integration ✅
- Python utility runs standalone
- Can process existing documents
- Generates reports

### Phase 2: API Integration ✅
- REST APIs available in KoreNet.API
- Event listening configured
- Database integration active

### Phase 3: Production Rollout (Next)
- Enable real bank submission
- Wire into existing transfer flows
- Full monitoring and alerting

### Phase 4: Scale and Optimize
- Performance tuning
- Advanced reconciliation
- Machine learning integration

## Troubleshooting

### Common Issues

1. **RabbitMQ Connection Failed**
   - Check connection string in config
   - Verify RabbitMQ service is running
   - Check network connectivity

2. **Database Connection Failed**
   - Verify connection string format
   - Check database permissions
   - Ensure SQLAlchemy drivers installed

3. **Authentication Failed**
   - Verify JWT configuration
   - Check LICK HMAC key setup
   - Validate token claims

### Debug Commands

```bash
# Check pod logs
kubectl logs -n korenet deployment/korenet-transaction-processor

# Check configuration
kubectl get configmap transaction-processor-config -n korenet -o yaml

# Check service status
kubectl get svc korenet-transaction-processor-service -n korenet

# Port forward for local testing
kubectl port-forward -n korenet svc/korenet-transaction-processor-service 8080:80
```