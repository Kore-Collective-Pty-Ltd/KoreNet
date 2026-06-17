# Sentinel Configuration

This directory contains the configuration files for the KoreNet Sentinel escalation system.

## Load Order

Configuration files are loaded in the following order:

1. `sentinel.core.yaml` - Core settings, authority, invariants, integration
2. `sla_overrides.yaml` - Bank-specific SLA timers and policies
3. `escalation_policy.yaml` - 6-tier escalation workflow definition
4. `documents.yaml` - PDF generation, letterhead, signature settings
5. `templates.yaml` - Document template references
6. `dashboard.schema.json` - Dashboard entity and view definitions
7. `krpt/triggers.yaml` - KRPT event-driven trigger configuration

## Merge Rules

Configuration merging follows these rules:

- **Deep merge by key** - Later files override earlier ones
- **Exceptions**:
  - `authority.human_gate` can only be tightened, never loosened
  - Tier 5 can never be set to `auto: true` for submission (prep_only allowed)

## Validation Rules

Startup must fail-fast if any of these conditions are not met:

- All required files are present
- `required_actor` exists and matches the `allowed_actors` list
- All tier transitions are monotonic (0 -> 1 -> 2 -> 3 -> 4 -> 5)
- Tier actions map to known templates and doc_types (for tiers 1-5)
- All SLA hours are positive integers
- Dashboard schema version is pinned

## Runtime Wiring

### Minimal Services

| Service | Purpose |
|---------|---------|
| `SentinelCaseService` | State machine + timers |
| `SentinelDocService` | PDF generation + hash manifest |
| `SentinelAckService` | MT910/MT950/CAMT/provider callbacks ingestion |
| `SentinelNotifyService` | Email/Teams adapters |
| `SentinelExportService` | Board/regulator exports |

### Minimal DB Tables

| Table | Purpose |
|-------|---------|
| `SentinelCase` | Case state and metadata |
| `SentinelEscalationEvent` | Escalation event history |

### Minimal Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/sentinel/escalation/v1/case/action` | POST | Workflow contract |
| `/sentinel/dashboard/v1/view/{view}` | GET | OpsCockpit, BoardView, RegulatorView |
| `/sentinel/case/v1/{kore_id}` | GET | Case details |
| `/sentinel/docs/generate` | POST | Document generation (optional) |

## File Reference

### sentinel.core.yaml

Core configuration including:
- Mode (LIVE/DRY_RUN)
- Environment (prod)
- Human gate authority settings
- System invariants
- Integration endpoints (LICK, storage, bus)

### sla_overrides.yaml

Bank-specific SLA configurations:
- Default SLA timers (24/48/72/120/168 hours)
- Materiality thresholds
- Per-bank overrides matched by SWIFT BIC

### escalation_policy.yaml

6-tier escalation workflow:
- Tier 0: OBSERVATION
- Tier 1: TECHNICAL_NUDGE
- Tier 2: OPS_ESCALATION
- Tier 3: COMPLIANCE_NOTICE
- Tier 4: EXEC_NOTICE
- Tier 5: REGULATORY_READY (requires human gate)

### documents.yaml

PDF generation settings:
- Engine (PdfComposer)
- Letterhead configuration
- Signature settings
- Output paths and naming patterns

### templates.yaml

Document template references:
- Technical inquiry (Tier 1)
- Ops evidence pack (Tier 2)
- Compliance notice (Tier 3)
- Executive brief (Tier 4)
- Regulatory pack (Tier 5)

### dashboard.schema.json

Dashboard configuration:
- TransactionCase entity
- EscalationEvent entity
- Views: OpsCockpit, BoardView, RegulatorView

### krpt/triggers.yaml

KRPT event-driven triggers:
- Transaction posted -> start observation
- ACK received -> close case
- SLA breach -> tier transitions
- Human ACK -> regulatory submission
