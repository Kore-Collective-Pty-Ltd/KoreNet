# Sentinel Module

**Version:** 7.7.7  
**Framework:** .NET 9.0  
**Author:** Kore Collective (Pty) Ltd  
**Registration:** 2020/118214/07

## Overview

The Sentinel Module is a production-grade, evidence-driven transaction monitoring system for KoreNet. It provides bank-boring, SLA-aware, escalation-capable transaction monitoring that produces RM-proof artifacts.

## Core Principles

1. **NO transaction state changes without evidence OR a system-generated TIMEOUT_BREACH**
2. **NO new states beyond the canonical enum**
3. **NO "force", "override", "quantum", "symbolic", or similar transitions**
4. **EVERYTHING must be reproducible from the database alone**
5. **If something cannot be proven to a bank, it does not exist**

## Architecture

### Transaction State Machine

The system uses a deterministic 12-state transaction lifecycle:

```
CREATED → SUBMITTED → BANK_ACCEPTED → IN_CLEARING → CREDITED → FINAL
                                                  ↓
                                            REJECTED / RETURNED / FAILED / CANCELLED
                                                  ↓
                                            PENDING_REVIEW / ESCALATED / FROZEN
```

### State Transition Rules

| From State | Evidence Type | To State |
|------------|---------------|----------|
| SUBMITTED | BANK_ACK, PROVIDER_ACK, SWIFT_GPI_ACK | BANK_ACCEPTED |
| BANK_ACCEPTED | BANK_ACK, SWIFT_GPI_ACK | IN_CLEARING |
| IN_CLEARING | MT910, CAMT054, PROVIDER_CREDIT_ACK | CREDITED |
| CREDITED | MT950, CAMT053, PROVIDER_SETTLED_ACK | FINAL |

### Evidence Types

- **MT910**: SWIFT credit confirmation
- **MT950**: SWIFT statement message
- **CAMT053**: ISO 20022 bank statement
- **CAMT054**: ISO 20022 credit notification
- **BANK_ACK**: Bank acknowledgment
- **PROVIDER_ACK**: Provider acknowledgment (Wise, Stripe, etc.)
- **TIMEOUT_BREACH**: System-generated SLA breach evidence

## Components

### 1. Evidence Ingestion Pipeline

**REST Endpoint:** `POST /api/sentinel/observations`  
**gRPC Service:** `IngestObservation`

Features:
- SHA-256 payload hashing
- Deduplication by (TransactionId + EvidenceType + PayloadHash)
- Automatic state transition evaluation
- SentinelEvent emission

### 2. State Transition Engine

Deterministic, evidence-driven state transitions:
- Validates evidence type against current state
- Creates immutable TransactionStateTransition records
- Maintains chain integrity via RecordHash and PreviousRecordHash
- Optimistic concurrency via StateVersion

### 3. SLA Engine

Per-RailType SLA profiles:

| Rail Type | Evidence | SLA |
|-----------|----------|-----|
| Fedwire | BANK_ACK | T+0 30m |
| Fedwire | MT910 | T+0 4h |
| SWIFT | MT910 | T+0 to T+1 |
| SWIFT | MT950 | T+1 |
| SEPA | CAMT054 | T+1 |
| Wise/UMA | PROVIDER_ACK | 5m |

Background evaluator runs every 60 seconds:
- Detects overdue expected evidence
- Creates TIMEOUT_BREACH evidence
- Emits SLA_BREACH events
- Triggers escalation

### 4. Escalation Engine

6-tier escalation system:

| Tier | Name | SLA | Auto-Trigger |
|------|------|-----|--------------|
| 0 | OBSERVATION | 24h | Yes |
| 1 | TECHNICAL_NUDGE | 48h | Yes |
| 2 | OPERATIONS_ESCALATION | 72h | Yes |
| 3 | COMPLIANCE_NOTICE | 120h | Yes |
| 4 | EXECUTIVE_NOTICE | 168h | Yes |
| 5 | REGULATORY_READINESS | Manual | No (Human Gate) |

Human gate at Tier 5 requires approval from: `bryan@korenet.cloud`

### 5. Incident Pack Generation

Generates RM-proof documentation:
- **JSON**: Schema-validated transaction pack
- **PDF**: QuestPDF-generated document

PDF Content:
1. Transaction summary
2. State timeline
3. Expected vs observed evidence table
4. Missing evidence list
5. Factual ask: "Please confirm receipt or advise missing reference."

### 6. Parsers (Optional, Non-Binding)

- MT910 Parser: Extracts basic fields from SWIFT credit confirmations
- MT950 Parser: Extracts basic fields from SWIFT statements
- CAMT053 Parser: Extracts basic fields from ISO 20022 statements
- CAMT054 Parser: Extracts basic fields from ISO 20022 notifications

**Important:** Parsed data is NON-BINDING and NEVER drives state alone. Evidence presence drives state.

### 7. Transcendental Readiness (Internal Only)

Internal-only components for pattern analysis:
- **DivergenceRecord**: Tracks divergence between intended and observed states
- **PatternTracker**: Tracks patterns by rail type, counterparty, and amount band

**NOT EXPOSED via API or UI.**

## API Reference

### REST Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/sentinel/observations` | Ingest evidence |
| POST | `/api/sentinel/transactions` | Create transaction |
| GET | `/api/sentinel/transactions/{id}` | Get transaction |
| GET | `/api/sentinel/transactions/{id}/timeline` | Get timeline |
| POST | `/api/sentinel/transactions/{id}/evaluate` | Evaluate for transitions |
| POST | `/api/sentinel/transactions/{id}/incident-pack` | Generate incident pack |
| GET | `/api/sentinel/packs/{id}` | Get incident pack |
| GET | `/api/sentinel/packs/{id}/json` | Get pack JSON |
| GET | `/api/sentinel/packs/{id}/pdf` | Download pack PDF |

### gRPC Services

```protobuf
service SentinelService {
  rpc IngestObservation (IngestObservationRequest) returns (IngestObservationResponse);
  rpc EvaluateExpectations (EvaluateExpectationsRequest) returns (EvaluateExpectationsResponse);
  rpc GenerateIncidentPack (GenerateIncidentPackRequest) returns (GenerateIncidentPackResponse);
  rpc GetTransactionStatus (GetTransactionStatusRequest) returns (GetTransactionStatusResponse);
  rpc GetTransactionTimeline (GetTransactionTimelineRequest) returns (GetTransactionTimelineResponse);
}
```

## Configuration

### appsettings.json

```json
{
  "ConnectionStrings": {
    "SentinelDb": "Host=localhost;Database=sentinel;Username=postgres;Password=<redacted:rotate>"
  },
  "Auth": {
    "Authority": "https://auth.korenet.cloud",
    "Audience": "sentinel-api"
  },
  "Sentinel": {
    "SlaEvaluationIntervalSeconds": 60,
    "EscalationProcessingIntervalSeconds": 30,
    "PatternAnalysisIntervalMinutes": 5,
    "HumanGateActor": "bryan@korenet.cloud",
    "EnforceStrictIdentity": true,
    "AllowDelegation": false
  }
}
```

## Database Schema

The module uses PostgreSQL with two schemas:
- `sentinel`: Main entities (transactions, observations, events, etc.)
- `sentinel_internal`: Transcendental entities (divergence records, pattern trackers)

### Key Tables

- `sentinel.transactions`: Core transaction records
- `sentinel.state_transitions`: Append-only state transition history
- `sentinel.external_observations`: Evidence records with deduplication
- `sentinel.sentinel_events`: Audit trail events
- `sentinel.expected_evidences`: SLA tracking
- `sentinel.escalation_tasks`: Escalation workflow
- `sentinel.incident_packs`: Generated documentation

## Running Locally

```bash
# Start PostgreSQL
docker run -d --name sentinel-db -e POSTGRES_PASSWORD=<redacted:rotate> -p 5432:5432 postgres:16

# Run migrations
cd Sentinel.Module
dotnet ef database update

# Run the service
dotnet run
```

The service exposes:
- REST API on port 5000
- gRPC on port 50051
- Health check at `/health`

## Sample Payloads

See the `Samples/` directory for example observation payloads:
- `sample_mt910_observation.json`
- `sample_mt950_observation.json`
- `sample_camt054_observation.json`
- `sample_provider_ack_observation.json`

## Testing

```bash
cd Sentinel.Module.Tests
dotnet test
```

Unit tests cover:
- State transitions blocked without evidence
- SLA breach generates TIMEOUT_BREACH
- Deduplication works correctly

## Deployment

The module is deployed via Helm chart as part of the KoreNet umbrella deployment:

```yaml
sentinel:
  enabled: true
  image:
    repository: korenetsacr.azurecr.io/korenet/sentinel
    tag: "7.7.7"
  ingress:
    hosts:
      - sentinel.korenet.cloud
```

## Security

- All endpoints require JWT authentication
- LICK signature validation for high-value operations
- Payload encryption via Azure Key Vault
- SHA-256 hashing for all records
- Chain integrity via previous_record_hash

## Observability

- Application Insights integration
- CorrelationId = TransactionId for tracing
- Structured logging with severity levels
- Health checks for database connectivity

## License

Proprietary - Kore Collective (Pty) Ltd
