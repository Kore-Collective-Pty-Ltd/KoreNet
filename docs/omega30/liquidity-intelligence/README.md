# Omega 30 #34 — Liquidity Risk Intelligence

**SHADOW-MODE**, read-only, **PROPOSE-ONLY** intelligence for liquidity risk. It
computes Basel-style liquidity proxies (**LCR**, **NSFR**), **intraday-buffer
utilisation**, and **funding gaps** over supplied liquidity positions, and
**proposes** (never executes) raise-HQLA / term-funding / intraday-buffer
runbooks. It moves no money, sources no funding, and reprioritises no queues.
All monetary values and ratios use exact `Decimal`.

## What it does

| Dimension | Metric | Breach / at-risk |
|---|---|---|
| Coverage (LCR) | `HQLA / net_outflows_30d` | BREACH `< LIQ_LCR_MIN` (100%); AT_RISK `< min×(1+warn_band)` |
| Structural (NSFR) | `available_stable_funding / required_stable_funding` | BREACH `< LIQ_NSFR_MIN`; AT_RISK within warn band |
| Intraday | `intraday_projected_peak / intraday_buffer` | BREACH `> 1.0`; AT_RISK `>= LIQ_INTRADAY_WARN_FRACTION` |
| Funding gap | `required_stable_funding − available_stable_funding` | annotated when `> 0` |

Per-position status = `BREACH` (CRITICAL) if any metric breaches, else `AT_RISK`
(WARNING) if any is within the warn band, else `OK`. Every report is signed with
a per-service **LICK** HMAC-SHA256 signature (`NO_SIGNATURE_NO_TRUST`) — the
engine refuses to emit an unsigned report.

## PROPOSE-ONLY runbooks

| Runbook | Trigger | Proposed action (human-gated) |
|---|---|---|
| `RB-LIQ-RAISE-HQLA-001` | LCR breach / at-risk | raise HQLA or reduce 30-day net outflows |
| `RB-LIQ-TERM-FUNDING-001` | NSFR breach / at-risk or funding gap | source stable / term funding |
| `RB-LIQ-INTRADAY-BUFFER-001` | intraday breach / at-risk | increase intraday buffer / reprioritise queue |

Each proposal carries the exact confirmation phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>`. Execution happens only through the
governed **runbook-executor** after a human treasury operator supplies that
phrase and the PNR preflight passes.

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | Readiness (LICK / persistence / bus / auth flags) |
| POST | `/api/v1/liquidity/analyze` | Analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/liquidity/report` | Pull the upstream treasury snapshot and analyze it |
| POST | `/api/v1/liquidity/positions` | Score a supplied list of positions → LICK-signed report |
| POST | `/api/v1/liquidity/breaches` | Breaching/at-risk positions + remediation proposals |
| POST/GET | `/graphql` | Strawberry GraphQL (`analyze`) |

See [openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## MCP tools (`mcp-liquidity-intelligence-server`)

`liq_getReport`, `liq_analyze`, `liq_score`, `liq_breaches` — all READ-ONLY /
PROPOSE-ONLY over the HTTP surface, with stdio + HTTP `/mcp` transports and
`korenet-settlement-errors` routing.

## Configuration

All settings use the `LIQ_` prefix; production secrets come from Azure Key Vault
via Workload Identity. Key knobs:

- `LIQ_LCR_MIN` (default `1.0`), `LIQ_NSFR_MIN` (default `1.0`)
- `LIQ_WARN_BAND` (default `0.10` → within 10% above a minimum = at-risk)
- `LIQ_INTRADAY_WARN_FRACTION` (default `0.90`)
- `LIQ_AUTH_ENFORCE` (fail-closed RS256 JWT when `true`)
- `LIQ_LICK_KEY` (LICK signing key; `LIQ_LICK_ALLOW_DEV_KEY` for local dev only)

## Data & events

- **Events** → `sentinel-events` (`liq.report`, `liq.bus.*`); consumer subscription `korenet-liq-consumer`.
- **Errors** → `korenet-settlement-errors` (fail-closed, never silent).
- **Persistence** → optional append-only `liquidity.liq_report` (see [postgres-schema.sql](postgres-schema.sql)).

See [eventbus-schemas.json](eventbus-schemas.json),
[eventgrid-schemas.json](eventgrid-schemas.json),
[observability-dashboard.json](observability-dashboard.json),
[security-architecture.md](security-architecture.md),
[fabric-integration.md](fabric-integration.md), and
[teams-copilot-integration.md](teams-copilot-integration.md).

## Local development

```pwsh
$env:PATH="$env:USERPROFILE\.local\bin;"+$env:PATH
cd services/omega30/liquidity-intelligence
python -m pip install -r requirements.txt
$env:LIQ_LICK_ALLOW_DEV_KEY="true"
python -m pytest -q          # 16 tests
uvicorn liq.app:app --port 8080
```

## Guarantees

- SHADOW-MODE / read-only. Moves no money, sources no funding, reprioritises no
  queues.
- PROPOSE-ONLY. No HQLA, funding, or buffer action is executed.
- Fail-closed on missing LICK key, unverifiable JWT (when enforced), and
  unreachable/invalid upstream.
- Exact `Decimal` arithmetic for all monetary values and ratios.
