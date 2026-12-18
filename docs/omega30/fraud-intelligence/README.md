# KoreNet Omega 30 #37 — Fraud Pattern Intelligence

**SHADOW-MODE**, read-only / propose-only fraud intelligence. Given a snapshot
of subjects (accounts) — each with a baseline average amount, home country,
known devices and a set of recent payment events — it scores four fraud signals,
classifies each subject, and PROPOSES (never applies) remediation. **It blocks
nothing, holds nothing and moves no money.**

## What it does

| Signal | Rule (exact `Decimal` where monetary) | Weight |
|---|---|---|
| Velocity | max payment count in any `velocityWindowMinutes` sliding window `≥ velocityThreshold` | 25 |
| Amount | any event amount `≥ baselineAvgAmount × amountMultiple` | 30 |
| Geo | distinct countries `> geoMaxCountries` **or** impossible travel (country change between events `≤ impossibleTravelMinutes` apart) | 25 |
| ATO | unrecognised device (not in `knownDevices`) **and** a new beneficiary | 35 |

Composite score is capped at 100. Subject status: `CLEAR` (`< reviewScore`) /
`REVIEW` (`≥ reviewScore`) / `BLOCK_REVIEW` (`≥ blockScore`). `clear` is true
only when every subject is `CLEAR`.

## Propose-only runbooks (blocks nothing, holds nothing, moves no money)

| Runbook | Trigger |
|---|---|
| `RB-FRAUD-STEP-UP-AUTH-001` | velocity or ATO signal |
| `RB-FRAUD-HOLD-REVIEW-001` | `BLOCK_REVIEW` status or amount anomaly |
| `RB-FRAUD-BLOCK-DEVICE-REVIEW-001` | ATO signal (review blocking the unrecognised device) |
| `RB-FRAUD-INVESTIGATE-VELOCITY-001` | velocity anomaly |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. The service blocks no
session and holds no funds — the runbook executor (confirmation phrase + PNR
preflight) and a **human fraud analyst** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/fraud/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/fraud/report` | analyze the live upstream snapshot |
| POST | `/api/v1/fraud/subjects` | per-subject fraud-signal assessment |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-fraud-intelligence-server`)

`fraud_getReport`, `fraud_analyze`, `fraud_subjects` — all SHADOW-MODE /
READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: blocks nothing, holds nothing, moves no money, executes
  nothing.** Detects and proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all monetary comparisons.
- PII-minimised: no names or PANs are received or stored — only account/device
  identifiers, scores and signal labels.
- `correlationId` everywhere; errors → `korenet-compliance-errors`.
