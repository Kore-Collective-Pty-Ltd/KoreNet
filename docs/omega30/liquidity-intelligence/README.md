# KoreNet Omega 30 #34 — Liquidity Risk Intelligence

**SHADOW-MODE**, read-only / propose-only intraday-liquidity & funding-risk
surveillance. Given a liquidity snapshot of currency buckets (each with its
intraday flow window and LCR/NSFR inputs), it scores deterministic liquidity
findings and PROPOSES (never executes) remediation.
**It moves no funds, reserves no liquidity, executes no transfer.**

## What it does

| Finding | Deterministic rule | Weight |
|---|---|---|
| lcr-breach | proxy LCR < `lcrFloor` AND `netOutflows30d` ≥ `materialityThreshold` | 35 |
| nsfr-breach | proxy NSFR < `nsfrFloor` | 30 |
| buffer-breach | flow count ≥ `minFlows` AND `minBuffer` > 0 AND projected buffer < `minBuffer` | 25 |
| funding-gap | declared `knownBreaches` ≥ `fundingGapThreshold` | 30 |

Proxy **LCR** = HQLA / net 30-day outflows; proxy **NSFR** = available stable
funding / required stable funding (an unbounded sentinel is used when a
denominator is ≤ 0). The **projected buffer** is the opening buffer walked
through the intraday flow timeline; **peak usage** is the largest cumulative
draw. The bucket **score** is the capped weighted sum (0–100). Status:
`CLEAR` / `MONITOR` (≥ `monitorScore`) / `ALERT` (≥ `alertScore`). Monetary
values and ratios use exact `Decimal`; **no PII is received or emitted** — only
currency codes, bucket tiers, flow categories, and venue labels.

## Propose-only runbooks (moves no funds)

| Runbook | Trigger |
|---|---|
| `RB-LIQ-PREFUND-001` | `ALERT` bucket — propose a prefunding action for treasury-officer review |
| `RB-LIQ-BUFFER-REVIEW-001` | `MONITOR` bucket — open a liquidity-buffer review |
| `RB-LIQ-INTRADAY-SMOOTHING-001` | `buffer-breach` forecast — propose intraday-flow smoothing |
| `RB-LIQ-FUNDING-GAP-001` | `ALERT` bucket with `funding-gap` or `lcr-breach` — escalate a funding-gap DECISION |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. A finding never triggers
a transfer, prefunding, or reservation — the runbook executor (confirmation
phrase + PNR preflight) and a **human treasury/liquidity officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/liq/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/liq/report` | analyze the live upstream snapshot |
| POST | `/api/v1/liq/buckets` | per-bucket LCR/NSFR/buffer assessment |
| POST | `/api/v1/liq/timeline` | flattened intraday liquidity throughput timeline |
| POST | `/api/v1/liq/ratios` | LCR/NSFR proxy ratios + funding-gap report |
| POST | `/api/v1/liq/propose` | PROPOSE-ONLY runbook proposals |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-liquidity-intelligence-server`)

`liq_getReport`, `liq_analyze`, `liq_buckets`, `liq_timeline`, `liq_ratios`,
`liq_propose` — all SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: moves no funds, reserves no liquidity, executes nothing.**
  Detects and proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all monetary values and ratios; **no PII received,
  stored, or logged**.
- `correlationId` everywhere; errors → `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `LIQ_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/liquidity-intelligence/.env.example)
for the full LCR/NSFR/buffer/funding-gap tuning knob set.

## Test / lint

```bash
cd services/omega30/liquidity-intelligence
pip install -r requirements.txt pytest black isort
black --check liq tests && isort --check-only --profile black liq tests
LIQ_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
