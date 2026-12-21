# KoreNet Omega 20 #20 — Release Train Intelligence

Read-only / propose-only release-train intelligence for the KoreNet platform.
Given a snapshot of services with pending changes, it scores each service's
release readiness across five deterministic dimensions, detects cross-service
change collisions, and PROPOSES (never executes) release runbooks.

## What it does

| Dimension | Signal | Method |
|---|---|---|
| Tests | `testsPassing` / `testsTotal` | pass-ratio vs fail threshold |
| Dependencies | satisfied `dependencies` ratio | satisfied-ratio vs fail threshold |
| Freeze | `inFreezeWindow` / `platformFreeze` | hard fail inside a freeze window |
| Blockers | `openBlockers` count | linear decay to blocker-fail count |
| Approvals | `approvalsReceived` / `approvalsRequired` | approval-ratio vs fail threshold |

The **readiness score** is the exact-`Decimal` mean of the five dimension
scores. Service status: `READY` / `AT_RISK` / `BLOCKED`. A service inside a
freeze window is always `BLOCKED`.

## Change-collision detection

Two or more services touching the same `sharedInterfaces` entry in one train
are a **collision**. Severity is `HIGH` when the number of colliding services
meets `REL_COLLISION_HIGH_SERVICE_COUNT`, otherwise `MEDIUM`.

## Propose-only runbooks

| Runbook | Trigger |
|---|---|
| `RB-REL-SCHEDULE-TRAIN-001` | train has ≥1 READY service and no HIGH collision |
| `RB-REL-HOLD-SERVICE-001` | service BLOCKED |
| `RB-REL-RESOLVE-COLLISION-001` | any change collision |
| `RB-REL-EXTEND-FREEZE-001` | AT_RISK service inside / near a freeze window |

Each proposal carries the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>`. The
service executes nothing; the runbook executor enforces the confirmation phrase
plus the PNR preflight gate.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/readyz` | readiness (LICK / auth / persistence / upstream) |
| POST | `/api/v1/releasetrain/analyze` | analyze a supplied train → LICK-signed report |
| GET | `/api/v1/releasetrain/report` | analyze the live upstream train |
| POST | `/api/v1/releasetrain/score` | per-service dimension scoring |
| POST | `/api/v1/releasetrain/collisions` | change-collision detection |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-release-intelligence-server`)

`rel_getReport`, `rel_analyze`, `rel_score`, `rel_collisions` — all READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- Read-only / propose-only; executes nothing.
- LICK-signed authoritative outputs (`NO_SIGNATURE_NO_TRUST`); fail-closed if
  the signing key is not provisioned.
- Exact `Decimal` arithmetic — no float drift.
- `correlationId` on every request/log/event; errors routed to
  `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `REL_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega20/release-intelligence/.env.example)
for the full knob set (test / dependency / approval fail ratios, blocker fail
count, readiness warn/fail scores, collision high-service count).

## Test / lint

```bash
cd services/omega20/release-intelligence
pip install -r requirements.txt pytest black isort
black --check rel tests && isort --check-only --profile black rel tests
REL_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
