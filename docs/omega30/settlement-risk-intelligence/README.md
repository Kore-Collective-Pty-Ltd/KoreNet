# KoreNet Omega 30 #40 — Settlement & Payment Risk Intelligence

**SHADOW-MODE**, read-only / propose-only settlement & payment risk. Given a
book of pending settlement **obligations** (FX/payment legs), it measures
**Herstatt (principal) risk** on non-PvP legs, detects **CLS-eligibility gaps**,
and **forecasts failed trades** from confirmation state versus time-to-cutoff.
It PROPOSES (never executes) mitigation. **It settles nothing and moves no
money.**

## What it does

| Signal | Rule (exact `Decimal`) |
|---|---|
| Herstatt exposure | non-PvP (`correspondent`) leg with a positive timing gap → full `payAmount` at principal risk |
| CLS gap | `clsEligiblePair` + `counterpartyClsMember` but `method ≠ CLS` |
| Timing risk | `timingGapHours ≥ timingGapHours` threshold |
| Fail forecast (HIGH) | unconfirmed with `hoursToPayCutoff ≤ failCutoffHours` |
| Fail forecast (MEDIUM) | unconfirmed/unaffirmed with `hoursToPayCutoff ≤ warnCutoffHours` |

Obligation status: `OK` / `AT_RISK` / `CRITICAL` (material principal exposed —
`herstattExposure ≥ materialExposure` — or a HIGH fail forecast). `allClear` is
true only when every obligation is `OK`.

## Propose-only runbooks (settles nothing, moves no money)

| Runbook | Trigger |
|---|---|
| `RB-SETRISK-ROUTE-CLS-001` | CLS-eligible pair settling outside CLS |
| `RB-SETRISK-MITIGATE-HERSTATT-001` | principal (Herstatt) exposure on a non-PvP leg |
| `RB-SETRISK-ESCALATE-FAILRISK-001` | HIGH failed-trade forecast |
| `RB-SETRISK-CHASE-CONFIRMATION-001` | unconfirmed/unaffirmed leg approaching cutoff |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. The service settles
nothing — the runbook executor (confirmation phrase + PNR preflight) and a
**human settlement/treasury officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/settlement-risk/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/settlement-risk/report` | analyze the live upstream snapshot |
| POST | `/api/v1/settlement-risk/obligations` | per-obligation risk detail |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-settlement-risk-intelligence-server`)

`setrisk_getReport`, `setrisk_analyze`, `setrisk_obligations` — all SHADOW-MODE /
READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: settles nothing, moves no money, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all amounts.
- `correlationId` everywhere; errors → `korenet-settlement-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `SETRISK_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/settlement-risk-intelligence/.env.example)
for the full knob set (`SETRISK_MATERIAL_EXPOSURE`, `SETRISK_FAIL_CUTOFF_HOURS`,
`SETRISK_WARN_CUTOFF_HOURS`, `SETRISK_TIMING_GAP_HOURS`).

## Test / lint

```bash
cd services/omega30/settlement-risk-intelligence
pip install -r requirements.txt pytest black isort
black --check setrisk tests && isort --check-only --profile black setrisk tests
SETRISK_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
