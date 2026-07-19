# KoreNet Omega 20 #29 — Config Drift Intelligence

Read-only / propose-only configuration-drift intelligence for the KoreNet
platform. Given a snapshot of managed resources — each with its **desired**
config (from Git/Helm/Kustomize/Terraform) and its **actual** live state — it
classifies drift key-by-key and PROPOSES (never executes) remediation runbooks.

## What it does

| Signal | Method |
|---|---|
| Changed | a key's value differs between desired and actual |
| Missing | a desired key is absent from the live state |
| Extra | an unmanaged key exists in the live state (drift when `CFG_TREAT_EXTRA_AS_DRIFT=true`) |
| Immutable violation | a key listed in `immutableKeys` changed or went missing → **CRITICAL** |

Ignored keys (`CFG_IGNORE_KEYS`, e.g. `resourceVersion`, `status`) are stripped
before comparison so server-managed noise never reports as drift. Each resource
is `IN_SYNC` / `DRIFTED` / `CRITICAL`; `allInSync` is true only when every
resource matches desired.

## Propose-only runbooks

| Runbook | Trigger |
|---|---|
| `RB-CFG-REVERT-IMMUTABLE-001` | an immutable key drifted (highest priority) |
| `RB-CFG-RECONCILE-RESOURCE-001` | mutable keys hold the wrong value |
| `RB-CFG-ADOPT-DESIRED-001` | desired keys missing from the live state |
| `RB-CFG-PRUNE-UNMANAGED-001` | extra unmanaged keys in the live state |

Each proposal carries the exact phrase `CONFIRM RUNBOOK EXECUTION: <id>`. The
service executes nothing; the runbook executor enforces the confirmation phrase
plus the PNR preflight gate.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | liveness |
| GET | `/readyz` | readiness (LICK / auth / persistence / upstream) |
| POST | `/api/v1/configdrift/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/configdrift/report` | analyze the live upstream snapshot |
| POST | `/api/v1/configdrift/resources` | per-resource drift detail |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-config-drift-intelligence-server`)

`cfg_getReport`, `cfg_analyze`, `cfg_resources` — all READ-ONLY / PROPOSE-ONLY.

## Doctrine

- Read-only / propose-only; executes nothing.
- LICK-signed authoritative outputs (`NO_SIGNATURE_NO_TRUST`); fail-closed if
  the signing key is not provisioned.
- Deterministic comparison — same inputs always produce the same verdict.
- `correlationId` on every request/log/event; errors routed to
  `korenet-infrastructure-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `CFG_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega20/config-drift-intelligence/.env.example)
for the full knob set (`CFG_TREAT_EXTRA_AS_DRIFT`, `CFG_IGNORE_KEYS`).

## Test / lint

```bash
cd services/omega20/config-drift-intelligence
pip install -r requirements.txt pytest black isort
black --check cfg tests && isort --check-only --profile black cfg tests
CFG_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
