# KoreNet Omega 30 #31 — Counterparty & Credit Risk Intelligence

**SHADOW-MODE**, read-only / propose-only anti-money-laundering surveillance.
Given a monitoring snapshot of counterparties (accounts + their transaction windows),
it scores deterministic credit-risk signals and PROPOSES (never files or
freezes) remediation. **It files no credit-review, freezes no account, executes nothing.**

## What it does

| Typology | Deterministic rule | Weight |
|---|---|---|
| Structuring | ≥ `limit-breachMinCount` txns in `[band×threshold, threshold)` | 35 |
| Smurfing | fan-in from ≥ `smurfMinCounterparties` distinct inbound counterparties | 30 |
| Layering | pass-through: `outbound/inbound ≥ ratio` over ≥ `rating-downgradeMinTxns` txns | 25 |
| Mule-network | known watch-list links ≥ `muleLinkThreshold` | 30 |

The counterparty **score** is the capped weighted sum (0–100). Status: `CLEAR` /
`MONITOR` (≥ `monitorScore`) / `ALERT` (≥ `alertScore`). Money uses exact
`Decimal`; **PII is minimised** — only caller-supplied account identifiers are
echoed, never names/addresses.

## Propose-only runbooks (files nothing, freezes nothing)

| Runbook | Trigger |
|---|---|
| `RB-Counterparty-PROPOSE-credit-review-001` | `ALERT` counterparty — draft a credit-review for compliance-officer review |
| `RB-Counterparty-ENHANCED-MONITORING-001` | `MONITOR` counterparty — place under enhanced monitoring |
| `RB-Counterparty-FREEZE-REVIEW-001` | severe (limit-breach+rating-downgrade, or mule) — escalate for a human freeze DECISION |
| `RB-Counterparty-INVESTIGATE-NETWORK-001` | watch-list signal — open a network investigation |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. A finding never triggers
a freeze, block, or filing — the runbook executor (confirmation phrase + PNR
preflight) and a **human compliance officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/counterparty/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/counterparty/report` | analyze the live upstream snapshot |
| POST | `/api/v1/counterparty/assess` | per-counterparty risk-signal assessment |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-counterparty-intelligence-server`)

`cpty_getReport`, `cpty_analyze`, `cpty_counterparties` — all SHADOW-MODE / READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: files nothing, freezes nothing, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for money; **PII minimised, never emitted to logs/events**.
- `correlationId` everywhere; errors → `korenet-compliance-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `CPTY_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/counterparty-intelligence/.env.example) for the
full risk-signal-tuning knob set.

## Test / lint

```bash
cd services/omega30/counterparty-intelligence
pip install -r requirements.txt pytest black isort
black --check cpty tests && isort --check-only --profile black cpty tests
CPTY_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
