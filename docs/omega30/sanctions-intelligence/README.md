# KoreNet Omega 30 #32 — Sanctions & Watchlist Screening Intelligence

**SHADOW-MODE**, read-only / propose-only sanctions & watchlist screening.
Given a screening snapshot of parties (customers / counterparties / originators /
beneficiaries) and watchlist entries (OFAC / UN / EU / HMT), it scores
deterministic fuzzy name matches and PROPOSES (never blocks, holds, freezes,
rejects, or files) remediation. **It blocks no payment, freezes no account, files
no report, executes nothing.**

## What it does

For each party it compares the party name against every watchlist entry (and its
aliases) with a deterministic token-set Dice-coefficient similarity scaled
`0..100` (exact `Decimal`). An exact normalised-name match scores `100.00`; a
country match adds a bonus when the best token score already clears the floor.
Each match is classified and the party assigned a status:

| Match class | Rule | Party status |
|---|---|---|
| `true` | best score ≥ `trueMatchThreshold` (default 95) | `HIT` |
| `potential` | best score ≥ `potentialThreshold` (default 80) | `REVIEW` |
| `false` | best score ≥ `matchFloor` (default 65), below potential | `CLEAR` (near-miss noted) |
| — | below `matchFloor` | not recorded |

`HIT` outranks `REVIEW` outranks `CLEAR`. Match scores use exact `Decimal`;
**PII is minimised** — party `name` is a screening input only and is never echoed
to results, logs, or events (only the caller-supplied party identifier is). Watchlist
names are published sanctions data, not PII.

## Propose-only runbooks (blocks nothing, freezes nothing, files nothing)

| Runbook | Trigger |
|---|---|
| `RB-SANC-PROPOSE-ESCALATE-HIT-001` | `HIT` party — escalate a confirmed match for a compliance-officer decision |
| `RB-SANC-REVIEW-POTENTIAL-001` | `REVIEW` party — queue a potential match for analyst adjudication |
| `RB-SANC-CLEAR-FALSE-POSITIVE-001` | party with a potential match — propose clearing it as a false positive |
| `RB-SANC-FILE-SAR-REVIEW-001` | `HIT` confirmed against a high-severity list (OFAC/UN) — escalate for a human regulatory-filing DECISION |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. A finding never blocks,
holds, freezes, or rejects a payment and files no report — the runbook executor
(confirmation phrase + PNR preflight) and a **human compliance officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/sanc/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/sanc/report` | analyze the live upstream snapshot |
| POST | `/api/v1/sanc/parties` | per-party screening assessment |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-sanctions-intelligence-server`)

`sanc_getReport`, `sanc_analyze`, `sanc_parties` — all SHADOW-MODE / READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: blocks nothing, freezes nothing, files nothing, executes
  nothing.** Detects and proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for match scores; **party names never emitted to
  logs/events/outputs** (PII minimised).
- `correlationId` everywhere; errors → `korenet-compliance-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `SANC_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/sanctions-intelligence/.env.example) for
the full screening-tuning knob set.

## Test / lint

```bash
cd services/omega30/sanctions-intelligence
pip install -r requirements.txt pytest black isort
black --check sanc tests && isort --check-only --profile black sanc tests
SANC_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
