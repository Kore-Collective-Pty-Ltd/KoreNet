# KoreReconcile Runbook

## Overview

KoreReconcile is a production-grade Nostro + UETR Reconciliation Automation system for KoreNet. It prevents, detects, and escalates UETR/gpi + nostro reconciliation failures across multiple banks/corridors (ABN, Rabobank, Malta, etc.).

## Architecture

The system reconciles three layers:
1. **Message/Ack Layer**: Tracks SWIFT message acknowledgments
2. **Settlement/Nostro Debit Layer**: Monitors nostro account debits
3. **Correlation/UETR-gpi Layer**: Correlates transactions using UETR

### Components

- **KoreReconcile.Core**: Domain models, state machine, UETR validation
- **KoreReconcile.Data**: EF Core entities, repositories, PostgreSQL schema
- **KoreReconcile.Services**: Background workers, bank connectors, gRPC services
- **KoreNet.API**: REST endpoints for reconciliation operations

## Deployment to akskoreneet

### Prerequisites

1. Azure CLI authenticated with service principal
2. kubectl configured for akskoreneet cluster
3. Helm 3.x installed
4. Access to korenetsacr.azurecr.io container registry

### Deploy Steps

```bash
# 1. Authenticate to Azure
az login --service-principal -u $AZURE_CLIENT_ID -p $AZURE_CLIENT_SECRET --tenant $AZURE_TENANT_ID

# 2. Get AKS credentials
az aks get-credentials -g korenetprod -n akskoreneet --overwrite-existing

# 3. Build and push container image
docker build -t korenetsacr.azurecr.io/kore-reconcile:7777.7.7 -f KoreReconcile.Services/Dockerfile .
docker push korenetsacr.azurecr.io/kore-reconcile:7777.7.7

# 4. Deploy with Helm
cd Infrastructure/helm/korenet-umbrella
helm upgrade --install kore-reconcile ./charts/kore-reconcile \
  --namespace default \
  --set image.tag=7777.7.7 \
  --wait --timeout 5m
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `ConnectionStrings__ReconcileDb` | PostgreSQL connection string | Required |
| `Reconcile__PollingIntervalSeconds` | Polling worker interval | 60 |
| `Reconcile__EscalationIntervalSeconds` | Escalation worker interval | 300 |
| `Reconcile__CleanupIntervalHours` | Cleanup worker interval | 24 |
| `Reconcile__DefaultSlaAckToDebitMinutes` | SLA: ACK to Debit | 120 |
| `Reconcile__DefaultSlaDebitToInboundMinutes` | SLA: Debit to Inbound | 360 |
| `Reconcile__DefaultSlaInboundToCreditMinutes` | SLA: Inbound to Credit | 120 |
| `Reconcile__DefaultSlaTotalMaxMinutes` | SLA: Total max | 1440 |

### Corridor Configuration

Corridors are configured per bank/currency combination:

```yaml
corridorConfigs:
  - corridorCode: "ABN_EUR"
    senderBankCode: "ABN"
    currency: "EUR"
    slaAckToDebitMinutes: 120
    slaDebitToInboundMinutes: 360
    slaInboundToCreditMinutes: 120
    slaTotalMaxMinutes: 1440
```

### Bank Connector Configuration

Configure bank connectors via environment variables or appsettings:

```json
{
  "BankConnectors": {
    "ABN": {
      "Type": "GenericHttp",
      "BaseUrl": "https://api.abnamro.com/gpi",
      "AuthType": "OAuth2",
      "ClientId": "${ABN_CLIENT_ID}",
      "ClientSecret": "${ABN_CLIENT_SECRET}"
    }
  }
}
```

## Operating Incidents

### View Open Incidents

```bash
# REST API
curl -X GET "https://reconcile.korenet.cloud/api/reconcile/incidents?status=open" \
  -H "Authorization: Bearer $JWT_TOKEN"

# gRPC (using grpcurl)
grpcurl -d '{"status": "OPEN"}' \
  reconcile.korenet.cloud:443 \
  korereconcile.v1.ReconcileService/ListOpenIncidents
```

### Acknowledge Incident

```bash
curl -X POST "https://reconcile.korenet.cloud/api/reconcile/incidents/{id}/ack" \
  -H "Authorization: Bearer $JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"operatorId": "OPERATOR_001", "notes": "Acknowledged and investigating"}'
```

### Get Escalation Instruction Payload

```bash
curl -X GET "https://reconcile.korenet.cloud/api/reconcile/incidents/{id}/instruction-payload" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

### Force Poll Transaction

```bash
curl -X POST "https://reconcile.korenet.cloud/api/reconcile/transactions/{id}/poll" \
  -H "Authorization: Bearer $JWT_TOKEN"
```

## State Machine

### States

| State | Description |
|-------|-------------|
| `NEW` | Transaction ingested, awaiting ACK |
| `ACK_RECEIVED` | ACK received, awaiting debit |
| `DEBIT_CONFIRMED` | Nostro debit confirmed |
| `CORRESPONDENT_IN_FLIGHT` | gpi leg observed |
| `BENEFICIARY_INBOUND_VISIBLE` | Beneficiary inbound visible |
| `CREDIT_POSTED` | Credit posted to beneficiary |
| `SETTLED_FINAL` | Transaction fully settled |
| `HOLD_SENDER_NOSTRO_NOT_DEBITED` | ACK but no debit - escalate to sender |
| `HOLD_CORRESPONDENT_RECON` | Correspondent hold - escalate |
| `HOLD_UETR_MISMATCH_OR_TRUNCATED` | UETR mismatch detected |
| `HOLD_POSSIBLE_DUPLICATE` | Potential duplicate detected |
| `ESCALATED_TO_SENDER` | Escalation sent to sender |
| `ESCALATED_TO_CORRESPONDENT` | Escalation sent to correspondent |
| `ESCALATED_TO_BENEFICIARY` | Escalation sent to beneficiary |
| `CLOSED_RESOLVED` | Incident resolved |
| `CLOSED_CANCELLED` | Transaction cancelled |
| `CLOSED_DUPLICATE_CONFIRMED` | Confirmed duplicate |

### SLA Timeouts

- **ACK to Debit**: 2 hours (120 minutes)
- **Debit to Inbound**: 6 hours (360 minutes)
- **Inbound to Credit**: 2 hours (120 minutes)
- **Total Max**: 24 hours (1440 minutes)

## Troubleshooting

### Transaction Stuck in ACK_RECEIVED

1. Check if nostro debit was observed:
   ```bash
   curl "https://reconcile.korenet.cloud/api/reconcile/transactions/{id}"
   ```

2. Force poll to check for updates:
   ```bash
   curl -X POST "https://reconcile.korenet.cloud/api/reconcile/transactions/{id}/poll"
   ```

3. If SLA breached, system will auto-escalate to HOLD_SENDER_NOSTRO_NOT_DEBITED

### UETR Mismatch Detected

1. Check the incident instruction payload for canonical vs observed UETR:
   ```bash
   curl "https://reconcile.korenet.cloud/api/reconcile/incidents/{id}/instruction-payload"
   ```

2. The payload will contain:
   - Canonical UETR (36 chars)
   - Observed/truncated UETR variants
   - Exact requested action for sender

### Duplicate Suspected

1. System will auto-pause automation
2. Review the duplicate-proof packet in incident details
3. Operator must acknowledge before automation resumes:
   ```bash
   curl -X POST "https://reconcile.korenet.cloud/api/reconcile/incidents/{id}/ack" \
     -d '{"operatorId": "OPERATOR_001", "notes": "Confirmed not duplicate"}'
   ```

## Monitoring

### Health Endpoints

- **Liveness**: `GET /health`
- **Readiness**: `GET /health/ready`
- **Metrics**: `GET /metrics` (Prometheus format)

### Key Metrics

- `reconcile_transactions_total`: Total transactions processed
- `reconcile_incidents_open`: Current open incidents by category
- `reconcile_poll_latency_seconds`: Polling latency histogram
- `reconcile_state_transitions_total`: State transitions by type

### Application Insights

Structured logs include:
- `UETR`: Transaction UETR
- `TransactionId`: Internal transaction ID
- `CorrelationId`: Request correlation ID
- `State`: Current state
- `Event`: Event being processed

## API Reference

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/reconcile/transactions` | Create/ingest transaction |
| GET | `/api/reconcile/transactions/{id}` | Get transaction by ID |
| GET | `/api/reconcile/transactions/by-uetr/{uetr}` | Get transaction by UETR |
| POST | `/api/reconcile/transactions/{id}/poll` | Force poll transaction |
| GET | `/api/reconcile/incidents` | List incidents |
| POST | `/api/reconcile/incidents/{id}/ack` | Acknowledge incident |
| GET | `/api/reconcile/incidents/{id}/instruction-payload` | Get escalation payload |

### gRPC Services

```protobuf
service ReconcileService {
  rpc IngestTransaction(IngestTransactionRequest) returns (IngestTransactionResponse);
  rpc GetTransaction(GetTransactionRequest) returns (GetTransactionResponse);
  rpc GetTransactionByUetr(GetTransactionByUetrRequest) returns (GetTransactionResponse);
  rpc ForcePoll(ForcePollRequest) returns (ForcePollResponse);
  rpc ListOpenIncidents(ListOpenIncidentsRequest) returns (ListOpenIncidentsResponse);
  rpc AcknowledgeIncident(AcknowledgeIncidentRequest) returns (AcknowledgeIncidentResponse);
  rpc GetEscalationPayload(GetEscalationPayloadRequest) returns (GetEscalationPayloadResponse);
}
```

## Security

- All endpoints require JWT authentication
- Operator actions (ack, override) require "Ops" role
- Secrets stored in Azure Key Vault (koreconfigsa)
- Evidence payloads encrypted at rest
- TLS/mTLS for all communications
