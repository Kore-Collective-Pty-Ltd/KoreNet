# KoreNet Omega 30 #31 Ã¢â‚¬â€- Market Abuse Surveillance Intelligence

**SHADOW-MODE**, read-only / propose-only anti-money-laundering surveillance.
Given a monitoring snapshot of subjects (accounts + their transaction windows),
it scores deterministic laundering typologies and PROPOSES (never files or
freezes) remediation. **It files no SAR, freezes no account, executes nothing.**

## What it does

| Typology | Deterministic rule | Weight |
|---|---|---|
| Structuring | Ã¢â€°Â¥ `structuringMinCount` txns in `[bandÃƒ-threshold, threshold)` | 35 |
| Smurfing | fan-in from Ã¢â€°Â¥ `smurfMinCounterparties` distinct inbound counterparties | 30 |
| Layering | pass-through: `outbound/inbound Ã¢â€°Â¥ ratio` over Ã¢â€°Â¥ `layeringMinTxns` txns | 25 |
| Mule-network | known mule-network links Ã¢â€°Â¥ `muleLinkThreshold` | 30 |

The subject **score** is the capped weighted sum (0Ã¢â‚¬â€œ100). Status: `CLEAR` /
`MONITOR` (Ã¢â€°Â¥ `monitorScore`) / `ALERT` (Ã¢â€°Â¥ `alertScore`). Money uses exact
`Decimal`; **PII is minimised** Ã¢â‚¬â€- only caller-supplied account identifiers are
echoed, never names/addresses.

## Propose-only runbooks (files nothing, freezes nothing)

| Runbook | Trigger |
|---|---|
| `RB-SURV-PROPOSE-SAR-001` | `ALERT` subject Ã¢â‚¬â€- draft a SAR for compliance-officer review |
| `RB-SURV-ENHANCED-MONITORING-001` | `MONITOR` subject Ã¢â‚¬â€- place under enhanced monitoring |
| `RB-SURV-FREEZE-REVIEW-001` | severe (structuring+layering, or mule) Ã¢â‚¬â€- escalate for a human freeze DECISION |
| `RB-SURV-INVESTIGATE-NETWORK-001` | mule-network signal Ã¢â‚¬â€- open a network investigation |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. A finding never triggers
a freeze, block, or filing Ã¢â‚¬â€- the runbook executor (confirmation phrase + PNR
preflight) and a **human compliance officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` Ã‚Â· `/readyz` | liveness / readiness |
| POST | `/api/v1/surv/analyze` | analyze a supplied snapshot Ã¢â€ â€™ LICK-signed report |
| GET | `/api/v1/surv/report` | analyze the live upstream snapshot |
| POST | `/api/v1/surv/subjects` | per-subject typology assessment |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-surveillance-intelligence-server`)

`aml_getReport`, `aml_analyze`, `aml_subjects` Ã¢â‚¬â€- all SHADOW-MODE / READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: files nothing, freezes nothing, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for money; **PII minimised, never emitted to logs/events**.
- `correlationId` everywhere; errors Ã¢â€ â€™ `korenet-compliance-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `SURV_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/surveillance-intelligence/.env.example) for the
full typology-tuning knob set.

## Test / lint

```bash
cd services/omega30/surveillance-intelligence
pip install -r requirements.txt pytest black isort
black --check surv tests && isort --check-only --profile black surv tests
SURV_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
