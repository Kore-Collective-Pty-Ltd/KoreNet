# Omega 30 #39 — KYC / CDD Lifecycle Intelligence

**SHADOW-MODE**, read-only, **PROPOSE-ONLY** intelligence for the KYC / Customer
Due Diligence lifecycle. It tracks re-KYC review cadence, identity-document
expiry, risk-rating drift, and enhanced-due-diligence (EDD) triggers across CDD
cases, and **proposes** (never performs) schedule-review / request-document /
initiate-EDD runbooks. It onboards nothing, offboards nothing, and moves no money.

## What it does

| Dimension | Signal | State |
|---|---|---|
| Re-KYC cadence | `review_cycle_days(risk) - lastReviewedDaysAgo`; risk-based cycles (HIGH 365d, MEDIUM 730d, LOW 1095d) | `REVIEW_DUE` (≤ warn), `REVIEW_OVERDUE` (< 0 or never reviewed) |
| Document expiry | min `expiresInDays` across identity documents | `DOC_EXPIRING` (0…warn), `DOC_EXPIRED` (< 0) |
| Risk-rating drift | current rating higher than `priorRiskRating` | `riskElevated` annotation |
| EDD | `eddTriggers` present and `eddCompleted = false` | `EDD_REQUIRED` |

State precedence (most severe wins): `EDD_REQUIRED` → `DOC_EXPIRED` →
`REVIEW_OVERDUE` → `DOC_EXPIRING` → `REVIEW_DUE` → `OK`. Severity:
`EDD_REQUIRED` / `DOC_EXPIRED` / `REVIEW_OVERDUE` = `CRITICAL`;
`DOC_EXPIRING` / `REVIEW_DUE` = `WARNING`; otherwise `OK`. The review-cycle
progress ratio uses exact `Decimal` arithmetic.

Every report is signed with a per-service **LICK** HMAC-SHA256 signature
(`NO_SIGNATURE_NO_TRUST`) — the engine refuses to emit an unsigned report.

## PII minimisation

Only an opaque **customer reference**, risk rating, day-count metadata, document
**types** (not contents), and EDD **trigger labels** are processed or stored. No
names, ID numbers, addresses, or document images are received or persisted.

## PROPOSE-ONLY runbooks

| Runbook | Trigger | Proposed action (human-gated) |
|---|---|---|
| `RB-KYC-SCHEDULE-REVIEW-001` | `REVIEW_DUE` / `REVIEW_OVERDUE` | schedule re-KYC / periodic review |
| `RB-KYC-REQUEST-DOCUMENT-001` | `DOC_EXPIRING` / `DOC_EXPIRED` | request a refreshed identity document |
| `RB-KYC-INITIATE-EDD-001` | `EDD_REQUIRED` | open an enhanced-due-diligence case |

Each proposal carries the exact confirmation phrase
`CONFIRM RUNBOOK EXECUTION: <runbookId>`. Execution happens only through the
governed **runbook-executor** after a human supplies that phrase and the PNR
preflight passes.

## HTTP API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness |
| GET | `/readyz` | Readiness (LICK / persistence / bus / auth flags) |
| POST | `/api/v1/kyc/analyze` | Analyze a supplied case snapshot → LICK-signed report |
| GET | `/api/v1/kyc/report` | Pull the upstream KYC snapshot and analyze it |
| POST | `/api/v1/kyc/cases` | Score a supplied list of cases → LICK-signed report |
| POST | `/api/v1/kyc/reviews` | Re-KYC due/overdue cases + schedule-review proposals |
| POST | `/api/v1/kyc/edd` | EDD-required cases + initiate-EDD proposals |
| POST/GET | `/graphql` | Strawberry GraphQL (`analyze`) |

See [openapi.yaml](openapi.yaml) and [schema.graphql](schema.graphql).

## MCP tools (`mcp-kyc-intelligence-server`)

`kyc_getReport`, `kyc_analyze`, `kyc_score`, `kyc_reviews`, `kyc_edd` — all
READ-ONLY / PROPOSE-ONLY over the HTTP surface, with stdio + HTTP `/mcp`
transports and compliance EventBus error routing.

## Configuration

All settings use the `KYC_` prefix; production secrets come from Azure Key Vault
via Workload Identity. Key knobs:

- `KYC_REVIEW_CYCLE_HIGH_DAYS` / `_MEDIUM_DAYS` / `_LOW_DAYS` (365 / 730 / 1095)
- `KYC_REVIEW_WARN_DAYS` (default `30`)
- `KYC_DOC_EXPIRY_WARN_DAYS` (default `30`)
- `KYC_AUTH_ENFORCE` (fail-closed RS256 JWT when `true`)
- `KYC_LICK_KEY` (LICK signing key; `KYC_LICK_ALLOW_DEV_KEY` for local dev only)

## Data & events

- **Events** → `sentinel-events` (`kyc.report`, `kyc.bus.*`); consumer subscription `korenet-kyc-consumer`.
- **Errors** → `korenet-compliance-errors` (fail-closed, never silent).
- **Persistence** → optional append-only `kyc.kyc_report` (see [postgres-schema.sql](postgres-schema.sql)).

See [eventbus-schemas.json](eventbus-schemas.json),
[eventgrid-schemas.json](eventgrid-schemas.json),
[observability-dashboard.json](observability-dashboard.json),
[security-architecture.md](security-architecture.md),
[fabric-integration.md](fabric-integration.md), and
[teams-copilot-integration.md](teams-copilot-integration.md).

## Local development

```pwsh
$env:PATH="$env:USERPROFILE\.local\bin;"+$env:PATH
cd services/omega30/kyc-intelligence
python -m pip install -r requirements.txt
$env:KYC_LICK_ALLOW_DEV_KEY="true"
python -m pytest -q          # 18 tests
uvicorn kyc.app:app --port 8080
```

## Guarantees

- SHADOW-MODE / read-only. Onboards nothing, offboards nothing, moves no money.
- PROPOSE-ONLY. No review, document request, or EDD is executed.
- PII-minimised — opaque customer references and labels only.
- Fail-closed on missing LICK key, unverifiable JWT (when enforced), and
  unreachable/invalid upstream.
- Exact `Decimal` arithmetic for the review-cycle progress ratio.
