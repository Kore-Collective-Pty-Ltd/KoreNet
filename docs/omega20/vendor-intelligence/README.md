# KoreNet Omega 20 #26 — Licensing & Vendor Spend Intelligence

Read-only / propose-only licensing & vendor-spend intelligence for the KoreNet
platform. Given a snapshot of SaaS/vendor licenses, it scores each license
across five deterministic dimensions and PROPOSES (never executes) remediation
runbooks. All spend arithmetic is `decimal.Decimal` and currency-aware.

## What it does

| Dimension | Signal | Method |
|---|---|---|
| Renewal | `renewalInDays` vs review window | linear urgency inside the window |
| Utilisation | `seatsActive` / `seatsPurchased` | idle-seat waste vs warn/ceiling |
| Rightsizing | `seatsPurchased` vs `seatsNeeded` | deviation vs tolerance |
| Spend | idle seats × `unitCost` (currency-aware) | wasted monthly spend + waste fraction |
| Contract | `entitlements` vs `expectedEntitlements` | missing-required / tier-change / locked-waste / added |

The **license score** is the exact-`Decimal` mean of the five dimension scores.
License status: `HEALTHY` / `DEGRADED` / `FAILING`. A missing required
entitlement always fails the license. Annual `unitCost` is normalised to a
monthly figure (÷12) before waste is computed.

## Propose-only runbooks

| Runbook | Trigger |
|---|---|
| `RB-VEN-RIGHTSIZE-LICENSE-001` | license FAILING |
| `RB-VEN-CONTRACT-RECONCILE-001` | any entitlement contract risk |
| `RB-VEN-CONSOLIDATE-001` | rightsizing dimension FAIL (seats badly misaligned) |
| `RB-VEN-RENEWAL-REVIEW-001` | imminent renewal or wasted spend |

Each proposal carries the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>`. The
service executes nothing; the runbook executor enforces the confirmation phrase
plus the PNR preflight gate.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/readyz` | readiness (LICK / auth / persistence / upstream) |
| POST | `/api/v1/vendor/analyze` | analyze a supplied spend snapshot → LICK-signed report |
| GET | `/api/v1/vendor/report` | analyze the live upstream spend snapshot |
| POST | `/api/v1/vendor/score` | per-license dimension scoring |
| POST | `/api/v1/vendor/contract` | entitlement contract-risk detection |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-vendor-intelligence-server`)

`ven_getReport`, `ven_analyze`, `ven_score`, `ven_contract` — all READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- Read-only / propose-only; executes nothing.
- LICK-signed authoritative outputs (`NO_SIGNATURE_NO_TRUST`); fail-closed if
  the signing key is not provisioned.
- Exact `Decimal` arithmetic and currency-aware money — no float drift.
- `correlationId` on every request/log/event; errors routed to
  `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `VEN_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega20/vendor-intelligence/.env.example)
for the full knob set (renewal review window, underutilisation warn/ceiling,
rightsizing tolerance, monthly waste ceiling, spend waste-fraction ceiling,
license warn/fail scores).

## Test / lint

```bash
cd services/omega20/vendor-intelligence
pip install -r requirements.txt pytest black isort
black --check ven tests && isort --check-only --profile black ven tests
VEN_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
