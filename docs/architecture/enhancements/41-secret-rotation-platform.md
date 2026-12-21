# Rank 40 · #64 — Secret Rotation Platform

**TITLE:** Secret Rotation Platform
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.80

## A. Business Value
Automated, zero-downtime rotation of all secrets/keys/certs (signing keys, DB creds, API
tokens, mTLS certs) on schedule and on-demand (post-incident) — shrinks credential-exposure
windows and satisfies PCI-DSS key-management mandates.

## B. Technical Purpose
Orchestrate rotation across Key Vault, PostgreSQL, mTLS CA, and LICK/JWT signing keys with
dual-secret overlap (new active + old valid) to avoid outage, and revocation on compromise.

## C. Architecture Design
- **Control plane:** rotation orchestrator.
- **Data plane:** KV secret versions + consumer refresh.
- **Security:** dominant.
- **Observability:** secret age + rotation success metrics.

```mermaid
sequenceDiagram
  participant Rot as Rotation Orchestrator
  participant KV as Key Vault
  participant Con as Consumers
  Rot->>KV: create new secret version
  Rot->>Con: refresh (both versions valid - overlap)
  Rot-->>Rot: verify consumers on new
  Rot->>KV: disable old version
```

## D. Components
Rotation orchestrator, per-secret-type rotation handlers, dual-secret overlap manager,
consumer-refresh notifier (CSI driver / IOptionsMonitor), age monitor.

## E. APIs
```
POST /api/v1/secrets/{id}/rotate       # gated on-demand
GET  /api/v1/secrets/age               # secrets exceeding max age
POST /api/v1/secrets/{id}/revoke       # emergency (gated) -> immediate invalidate
```

## F. Event Contracts
`korenet.secret.rotated.v1`, `korenet.secret.rotation.failed.v1` → `korenet-vault-errors`,
`korenet.secret.revoked.v1`.

## G. Data Models
```sql
CREATE TABLE vault.secret_rotation (
  secret_id TEXT, version TEXT, rotated_at TIMESTAMPTZ, rotated_by TEXT, status TEXT,
  PRIMARY KEY(secret_id, version));
```

## H. Security Controls
Secrets never leave KV (WI references); overlap window bounded; emergency revoke bypasses
overlap (accepts brief outage over exposure).

## I. Governance Controls
On-demand/emergency rotation gated (#63); schedules are policy; failed rotation blocks age SLO.

## J. Audit Controls
Every rotation/revoke anchored; secret age SLO breach alerts.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** scheduled rotation of DB creds with dual-secret overlap.
**Phase 2 — Production:** mTLS cert + API token rotation; consumer auto-refresh; age monitor.
**Phase 3 — Scale:** signing-key rotation (JWT/LICK) with key-ID overlap; emergency revoke.
**Phase 4 — Enterprise:** HSM key rotation; vault federation (#65); post-incident auto-rotate (#66).

## L. Test Strategy
Rotation causes no request failures (overlap works); consumers pick up new version; emergency
revoke invalidates immediately; failed rotation alerts + retries safely.

## M. Rollout Strategy
DB creds → certs/tokens → signing keys.

## N. Risk Analysis
Rotation without overlap → outage; missed consumer → auth failures — **HIGH**.

## O. Safer Alternative
Always overlap (dual-valid) except emergency; verify every consumer on the new version before
disabling old; canary one consumer first; signing keys use key-ID so old-signed artifacts still verify.
