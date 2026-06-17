# Sentinel Config Bundle v1

Sentinel Escalation System with KRPT (KoreNet Risk and Policy Triggering) integration for monitoring transaction acknowledgement gaps and managing escalation workflows.

## Overview

The Sentinel Config Bundle v1 implements a 6-tier escalation system for tracking unacknowledged transactions with:

- **Config Loader**: YAML-based configuration with load order, merge rules, and fail-fast validation
- **State Machine**: Monotonic tier progression (0-5) with enforced escalation rules
- **Tier 5 Human Gate**: Bryan-only single-step authorization for regulatory submission
- **PDF Generation**: Letterhead overlay with SHA256 hash manifests
- **Dashboard Endpoints**: BoardView, RegulatorView, and OpsCockpit views
- **KRPT Trigger Adapter**: Event-driven escalation via POST /sentinel/escalation/v1/case/action

## Configuration Files

Configuration files are located in `/config/sentinel/` and `/config/krpt/`:

| File | Purpose |
|------|---------|
| `sentinel.core.yaml` | Core configuration (mode, authority, invariants) |
| `escalation_policy.yaml` | 6-tier escalation workflow definition |
| `documents.yaml` | Evidence requirements and document specs |
| `templates.yaml` | Document templates with Mustache variables |
| `sla_overrides.yaml` | Bank-specific SLA timers |
| `dashboard.schema.json` | Dashboard view definitions |
| `triggers.yaml` (in /config/krpt/) | KRPT event-driven triggers |

## Tier Structure

| Tier | State | SLA (Default) | Auto | Exit Condition |
|------|-------|---------------|------|----------------|
| 0 | OBSERVATION | 24h | Yes | ACK received or SLA breach |
| 1 | TECHNICAL_NUDGE | 48h | Yes | ACK received or no response |
| 2 | OPERATIONS_ESCALATION | 72h | Yes | ACK received or silence |
| 3 | COMPLIANCE_NOTICE | 120h | Yes | ACK received or silence |
| 4 | EXECUTIVE_NOTICE | 168h | Yes | ACK received or denial/silence |
| 5 | REGULATORY_READINESS | N/A | **Prep-only** | Human gate authorization |

## Running the Service

### Prerequisites

- .NET 9.0 SDK
- PostgreSQL (optional, falls back to in-memory store)

### Environment Variables

```bash
# Optional: PostgreSQL connection
export POSTGRES_CONNECTION_STRING="Host=...;Database=...;Username=...;Password=..."
# Or individual settings:
export POSTGRES_HOST="korenetprog.postgres.database.azure.com"
export POSTGRES_DATABASE="korenet_fabric"
export POSTGRES_USER="bryanadmin"
export POSTGRES_PASSWORD="your-password"

# Optional: Config path override
export SENTINEL_CONFIG_PATH="/path/to/config/sentinel"

# Optional: Artifacts output path
export SENTINEL_ARTIFACTS_PATH="/path/to/artifacts"
```

### Build and Run

```bash
cd services/sentinel-krpt-api/src/Sentinel.Krpt.Api
dotnet restore
dotnet build
dotnet run
```

The service will start on `http://localhost:5000` (or configured port).

### Running Tests

```bash
cd services/sentinel-krpt-api/tests/Sentinel.Krpt.Api.Tests
dotnet test
```

## API Endpoints

### Health Check
```
GET /health
```

### Escalation API v1

#### Process Case Action
```
POST /sentinel/escalation/v1/case/action
Content-Type: application/json

{
  "event": "LEDGER.POSTED",
  "source": "KoreLedger",
  "koreId": "KORE-TXN-123456",
  "currentTier": 0,
  "amount": 500000,
  "ackStatus": "ACK_MISSING",
  "metadata": {
    "bank": "JPMorgan",
    "channel": "SWIFT",
    "currency": "USD"
  }
}
```

#### Human ACK (Tier 5 Authorization)
```
POST /sentinel/escalation/v1/case/human-ack
Content-Type: application/json

{
  "koreId": "KORE-TXN-123456",
  "actor": "bryan@korenet.cloud",
  "requestedAction": "AUTHORIZE_REGULATORY_SUBMISSION",
  "justification": "All evidence reviewed and verified"
}
```

#### List Cases
```
GET /sentinel/escalation/v1/cases?take=100
GET /sentinel/escalation/v1/cases/tier/{tier}
```

### Dashboard API v1

```
GET /sentinel/dashboard/v1/board-view      # High-value cases (tier>=2, HIGH/MEDIUM materiality)
GET /sentinel/dashboard/v1/regulator-view  # Compliance view (tier>=3)
GET /sentinel/dashboard/v1/ops-cockpit     # Operations daily monitoring
GET /sentinel/dashboard/v1/case/{koreId}   # Case detail
GET /sentinel/dashboard/v1/case/{koreId}/events  # Case event history
```

### Config Status
```
GET /sentinel/config/v1/status
```

## Integration Tests

The test suite covers:

1. **Tier Progression with SLA Breaches**: Verifies auto-escalation through tiers 0-4
2. **Ack Received Auto-Close**: Verifies case closes on ACK at any tier
3. **Tier 5 Prep-Only Cannot Submit**: Verifies Tier 5 cannot be entered directly
4. **Human Ack Actor Mismatch Must Fail**: Verifies wrong actor cannot authorize

Run tests:
```bash
dotnet test --filter "FullyQualifiedName~EscalationStateMachineTests"
```

## Artifacts

Generated artifacts are stored in the artifacts directory:

```
artifacts/
├── pdfs/           # Generated PDF documents
├── hashes/         # SHA256 hash manifests (JSON)
└── exports/        # Dashboard exports
```

## Key Invariants

The system enforces these invariants (configurable in `sentinel.core.yaml`):

- `monotonic_escalation`: Tiers can only increase, never decrease
- `tier5_is_prep_only`: Tier 5 only prepares regulatory pack, does not submit
- `no_silent_failures`: All failures are logged and reported
- `evidence_required_for_escalation`: Evidence must be attached for tier transitions
- `immutable_audit`: All events are immutably logged

## Human Gate Configuration

Tier 5 requires explicit human authorization:

```yaml
authority:
  human_gate:
    mode: SINGLE_STEP
    required_actor: bryan@korenet.cloud
    allowed_actors: ["bryan@korenet.cloud"]
    allow_delegation: false
    enforce_strict_identity: true
```

Only `bryan@korenet.cloud` can authorize the transition from `TIER_5_REGULATORY_READY_DRAFT` to `READY_FOR_SUBMISSION`.

## KRPT Triggers

The system responds to these KRPT events (defined in `triggers.yaml`):

| Trigger | Event | Action |
|---------|-------|--------|
| tx_posted_internal_start_observation | LEDGER.POSTED | Enter Tier 0 |
| ack_received_close_case | ACK.RECEIVED | Close Case |
| tier0_sla_breach_to_tier1 | TIMER.SLA_BREACH | Enter Tier 1 |
| tier1_no_response_to_tier2 | TIMER.NO_RESPONSE | Enter Tier 2 |
| tier2_silence_to_tier3 | TIMER.NO_RESPONSE | Enter Tier 3 |
| tier3_silence_to_tier4 | TIMER.NO_RESPONSE | Enter Tier 4 |
| tier4_denial_or_silence_to_tier5_prepgate | CASE.STATE | Prep Tier 5 |
| tier5_human_ack_to_ready_for_submission | HUMAN_ACK | Mark Ready |

## License

Proprietary - Kore Collective (Pty) Ltd
Registration: 2020/118214/07
