# KoreNet Omega 30 #34 — Liquidity Risk Intelligence

**SHADOW-MODE**, read-only / propose-only liquidity risk intelligence. Given a
snapshot of per-entity/currency **liquidity positions**, it derives Basel-style
ratios (LCR / NSFR proxy), an intraday-liquidity headroom, and a funding gap,
classifies each position, and PROPOSES (never executes) remediation.
**It raises no funding, draws no facility, and moves no money.**

## What it does

| Signal | Rule (exact `Decimal`) |
|---|---|
| LCR | `HQLA / netOutflows30d`; BREACH if `< lcrMin`, WATCH if `< lcrWarn` |
| NSFR | `availableStableFunding / requiredStableFunding`; BREACH if `< nsfrMin`, WATCH if `< nsfrWarn` |
| Intraday headroom | `opening + inflows − outflows − peakUsage − bufferFloor`; BREACH if `< 0` |
| HQLA shortfall | `max(netOutflows30d − HQLA, 0)` |
| Funding gap | `max(requiredStableFunding − availableStableFunding, 0)` |

A zero denominator (no outflows / no required funding) yields ratio `"n/a"` and
is **not** a breach. Position status: `HEALTHY` / `WATCH` / `BREACH`.
`allHealthy` is true only when every position meets all floors.

## Propose-only runbooks (raises no funding, moves no money)

| Runbook | Trigger |
|---|---|
| `RB-LIQ-RAISE-HQLA-001` | LCR below the regulatory floor |
| `RB-LIQ-RESTRUCTURE-FUNDING-001` | NSFR below the regulatory floor |
| `RB-LIQ-INTRADAY-BUFFER-001` | intraday headroom breached the buffer floor |
| `RB-LIQ-FUNDING-GAP-001` | a ratio in the WATCH band (pre-emptive) |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. The service raises no
funding — the runbook executor (confirmation phrase + PNR preflight) and a
**human treasury / ALM officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/liquidity/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/liquidity/report` | analyze the live upstream snapshot |
| POST | `/api/v1/liquidity/positions` | per-position liquidity detail |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-liquidity-intelligence-server`)

`liq_getReport`, `liq_analyze`, `liq_positions` — all SHADOW-MODE /
READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: raises no funding, moves no money, executes nothing.** Detects
  and proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all amounts and ratios.
- `correlationId` everywhere; errors → `korenet-settlement-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `LIQ_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/liquidity-intelligence/liq/.env.example)
for the full knob set (`LIQ_LCR_MIN`, `LIQ_LCR_WARN`, `LIQ_NSFR_MIN`,
`LIQ_NSFR_WARN`, `LIQ_INTRADAY_WARN_RATIO`).

## Test / lint

```bash
cd services/omega30/liquidity-intelligence
pip install -r requirements.txt pytest black isort
black --check liq tests && isort --check-only --profile black liq tests
LIQ_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
