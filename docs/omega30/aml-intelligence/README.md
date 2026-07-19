# KoreNet Omega 30 #31 — AML / Transaction Monitoring Intelligence

**SHADOW-MODE**, read-only / propose-only anti-money-laundering surveillance.
Given a monitoring snapshot of subjects (accounts + their transaction windows),
it scores deterministic laundering typologies and PROPOSES (never files or
freezes) remediation. **It files no SAR, freezes no account, executes nothing.**

## What it does

| Typology | Deterministic rule | Weight |
|---|---|---|
| Structuring | ≥ `structuringMinCount` txns in `[band×threshold, threshold)` | 35 |
| Smurfing | fan-in from ≥ `smurfMinCounterparties` distinct inbound counterparties | 30 |
| Layering | pass-through: `outbound/inbound ≥ ratio` over ≥ `layeringMinTxns` txns | 25 |
| Mule-network | known mule-network links ≥ `muleLinkThreshold` | 30 |

The subject **score** is the capped weighted sum (0–100). Status: `CLEAR` /
`MONITOR` (≥ `monitorScore`) / `ALERT` (≥ `alertScore`). Money uses exact
`Decimal`; **PII is minimised** — only caller-supplied account identifiers are
echoed, never names/addresses.

## Propose-only runbooks (files nothing, freezes nothing)

| Runbook | Trigger |
|---|---|
| `RB-AML-PROPOSE-SAR-001` | `ALERT` subject — draft a SAR for compliance-officer review |
| `RB-AML-ENHANCED-MONITORING-001` | `MONITOR` subject — place under enhanced monitoring |
| `RB-AML-FREEZE-REVIEW-001` | severe (structuring+layering, or mule) — escalate for a human freeze DECISION |
| `RB-AML-INVESTIGATE-NETWORK-001` | mule-network signal — open a network investigation |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. A finding never triggers
a freeze, block, or filing — the runbook executor (confirmation phrase + PNR
preflight) and a **human compliance officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/aml/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/aml/report` | analyze the live upstream snapshot |
| POST | `/api/v1/aml/subjects` | per-subject typology assessment |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-aml-intelligence-server`)

`aml_getReport`, `aml_analyze`, `aml_subjects` — all SHADOW-MODE / READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: files nothing, freezes nothing, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for money; **PII minimised, never emitted to logs/events**.
- `correlationId` everywhere; errors → `korenet-compliance-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `AML_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/aml-intelligence/.env.example) for the
full typology-tuning knob set.

## Test / lint

```bash
cd services/omega30/aml-intelligence
pip install -r requirements.txt pytest black isort
black --check aml tests && isort --check-only --profile black aml tests
AML_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
