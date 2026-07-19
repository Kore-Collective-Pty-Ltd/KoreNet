# KoreNet Omega 20 #30 — Sovereign Treasury Efficiency Intelligence

**SHADOW-MODE**, read-only / propose-only treasury-efficiency intelligence for
the KoreNet platform. Given a snapshot of treasury accounts and settlement
corridors, it detects idle liquidity and corridor-cost inefficiency and
PROPOSES (never executes) rebalances. **It moves no money.**

## What it does

| Signal | Method (exact `Decimal`) |
|---|---|
| Idle liquidity | `idle = max(0, balance − committed − minOperating)`; material idle sitting ≥ `idleDaysThreshold` → `IDLE` |
| Under-yielding | material idle earning `< minYieldBps` → `UNDERYIELDING` (yield-gap in bps) |
| Corridor cost | `excess = costBps − benchmarkBps`; `excess > tolerance` → `INEFFICIENT`; overspend `= monthlyVolume × excess / 10000` |

Accounts are `OPTIMAL` / `IDLE` / `UNDERYIELDING`; corridors `EFFICIENT` /
`INEFFICIENT`. `allEfficient` is true only when there is no idle, under-yielding,
or inefficient finding.

## Propose-only runbooks (nothing executes)

| Runbook | Trigger |
|---|---|
| `RB-TEI-REBALANCE-IDLE-001` | account `IDLE` — sweep idle cash into productive use |
| `RB-TEI-DEPLOY-UNDERYIELDING-001` | account `UNDERYIELDING` — redeploy to higher yield |
| `RB-TEI-REROUTE-CORRIDOR-001` | corridor `INEFFICIENT` — route via a cheaper rail |
| `RB-TEI-RENEGOTIATE-CORRIDOR-001` | inefficient corridor with material monthly overspend |

Each proposal carries the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>`. The
service executes nothing; **no funds move** without the gated runbook executor
(confirmation phrase + PNR preflight + human approval).

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/readyz` | readiness (LICK / auth / persistence / upstream) |
| POST | `/api/v1/treasuryefficiency/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/treasuryefficiency/report` | analyze the live upstream snapshot |
| POST | `/api/v1/treasuryefficiency/accounts` | per-account idle-liquidity assessment |
| POST | `/api/v1/treasuryefficiency/corridors` | per-corridor cost-efficiency assessment |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-treasury-efficiency-intelligence-server`)

`tei_getReport`, `tei_analyze`, `tei_accounts`, `tei_corridors` — all
SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: moves no money, executes nothing.** All remediation is a gated
  proposal for a human to confirm.
- LICK-signed authoritative outputs (`NO_SIGNATURE_NO_TRUST`); fail-closed if
  the signing key is not provisioned.
- **Exact `Decimal` arithmetic** for every monetary value — never float.
- `correlationId` on every request/log/event; errors routed to
  `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `TEI_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega20/treasury-efficiency-intelligence/.env.example)
for the full knob set (`TEI_IDLE_DAYS_THRESHOLD`, `TEI_MIN_YIELD_BPS`,
`TEI_IDLE_MATERIALITY`, `TEI_CORRIDOR_TOLERANCE_BPS`, `TEI_RENEGOTIATE_MATERIALITY`).

## Test / lint

```bash
cd services/omega20/treasury-efficiency-intelligence
pip install -r requirements.txt pytest black isort
black --check tei tests && isort --check-only --profile black tei tests
TEI_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
