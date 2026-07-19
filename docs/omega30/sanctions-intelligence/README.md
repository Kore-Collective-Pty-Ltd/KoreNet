# KoreNet Omega 30 #32 — Sanctions & Watchlist Screening Intelligence

**SHADOW-MODE**, read-only / propose-only sanctions & watchlist screening.
Given a batch of screening subjects (individuals / organisations) and a set of
watchlist entries (OFAC, UN, EU, and others), it fuzzy-matches names and
aliases, disambiguates candidates by DOB / country / entity type, ages
watchlist freshness, and PROPOSES (never applies) remediation. **It blocks no
party, moves no money, and executes nothing.**

## What it does

| Signal | Rule (exact `Decimal`) |
|---|---|
| Match score | `max(Jaro-Winkler, token-sort ratio, difflib ratio)` over name + aliases |
| Match tier | `EXACT` (identical), `ALIAS` (matched via alias), `FUZZY` (approximate) |
| HIT | best score `≥ matchThreshold` **and** entry is on the active list, not disambiguated |
| REVIEW | best score in `[reviewThreshold, matchThreshold)`, or a top match against an inactive entry |
| Disambiguation | candidate downgraded when DOB / country / entity type conflict |
| List freshness | per-source newest-refresh age → `stale` (> `listFreshnessSlaHours`) |

Subject status: `CLEAR` / `REVIEW` / `HIT`. `allClear` is true only when every
subject is `CLEAR`.

## Propose-only runbooks (blocks nothing, moves no money)

| Runbook | Trigger |
|---|---|
| `RB-SANC-ESCALATE-TRUE-MATCH-001` | true match against an active watchlist entry |
| `RB-SANC-TUNE-FUZZY-THRESHOLD-001` | review-band candidate with no true match |
| `RB-SANC-CLEAR-FALSE-POSITIVE-001` | name hit downgraded by disambiguation |
| `RB-SANC-REFRESH-WATCHLIST-001` | watchlist source stale beyond the freshness SLA |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. The service blocks no
party — the runbook executor (confirmation phrase + PNR preflight) and a
**human compliance officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/sanc/screen` | screen a supplied batch → per-subject results (no LICK) |
| POST | `/api/v1/sanc/analyze` | screen a supplied batch → LICK-signed report |
| GET | `/api/v1/sanc/report` | screen the live upstream batch → signed report |
| GET | `/api/v1/sanc/list-freshness` | per-list watchlist freshness only |
| GET | `/api/v1/sanc/false-positives` | disambiguated (false-positive) hits |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-sanctions-intelligence-server`)

`sanctionsScreening_report`, `sanctionsScreening_screen`,
`sanctionsScreening_listFreshness`, `sanctionsScreening_falsePositives` — all
SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: blocks nothing, moves no money, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all similarity scores (serialized as strings).
- `correlationId` everywhere; errors → `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `SANC_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/sanctions-intelligence/.env.example)
for the full knob set (`SANC_MATCH_THRESHOLD`, `SANC_REVIEW_THRESHOLD`,
`SANC_LIST_FRESHNESS_SLA_HOURS`, `SANC_DOB_DISAMBIGUATION`).

## Test / lint

```bash
cd services/omega30/sanctions-intelligence
pip install -r requirements.txt pytest black isort
black --check sanc tests && isort --check-only --profile black sanc tests
SANC_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
