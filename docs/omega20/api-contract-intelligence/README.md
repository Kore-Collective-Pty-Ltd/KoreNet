# KoreNet Omega 20 #24 — API Contract Intelligence

Read-only / propose-only API-contract intelligence for the KoreNet platform.
Given a current API surface, its previously published baseline, and the set of
downstream consumers, it classifies every operation change, tracks deprecations,
maps consumer impact, and PROPOSES (never executes) remediation runbooks.

## What it does

| Signal | Method |
|---|---|
| Breaking change | removed operation · new required param · removed response field · auth newly required |
| Deprecation | operation newly marked deprecated · sunset-overdue detection |
| Additive change | new operation · added response field · relaxed required params (non-breaking) |
| Consumer impact | each breaking/deprecating operation mapped to the consumers that depend on it |

Each operation is classified `BREAKING` / `DEPRECATION` / `ADDITIVE` / `NONE`
and given a `FAIL` / `WARN` / `PASS` status. `allCompatible` is true only when
there are zero breaking changes.

## Propose-only runbooks

| Runbook | Trigger |
|---|---|
| `RB-API-VERSION-BUMP-001` | any breaking change present (major bump owed) |
| `RB-API-BLOCK-BREAKING-CHANGE-001` | breaking change impacting live consumers |
| `RB-API-NOTIFY-CONSUMERS-001` | breaking/deprecating change with consumers |
| `RB-API-ENFORCE-SUNSET-001` | deprecation past its sunset date |

Each proposal carries the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>`. The
service executes nothing; the runbook executor enforces the confirmation phrase
plus the PNR preflight gate.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/readyz` | readiness (LICK / auth / persistence / upstream) |
| POST | `/api/v1/apicontract/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/apicontract/report` | analyze the live upstream snapshot |
| POST | `/api/v1/apicontract/diff` | per-operation change classification |
| POST | `/api/v1/apicontract/deprecations` | deprecation tracking + sunset overdue |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-api-contract-intelligence-server`)

`api_getReport`, `api_analyze`, `api_diff`, `api_deprecations` — all READ-ONLY /
PROPOSE-ONLY.

## Doctrine

- Read-only / propose-only; executes nothing.
- LICK-signed authoritative outputs (`NO_SIGNATURE_NO_TRUST`); fail-closed if
  the signing key is not provisioned.
- Deterministic classification — same inputs always produce the same verdict.
- `correlationId` on every request/log/event; errors routed to
  `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `API_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega20/api-contract-intelligence/.env.example)
for the full knob set (`API_SUNSET_GRACE_DAYS`, `API_TREAT_ADDITIVE_AS_WARN`).

## Test / lint

```bash
cd services/omega20/api-contract-intelligence
pip install -r requirements.txt pytest black isort
black --check api tests && isort --check-only --profile black api tests
API_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
