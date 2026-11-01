# Node Recovery & Acceptance Plan

Proposed verification of recovery behaviour after restart, credential expiry and
connection loss. Tests are read-only where possible; mutation tests are
**proposed only** — do not execute against production without approval.

Conventions: ✅ can be verified read-only now · 🧪 requires a controlled test
(mutation/simulation) · 🔒 requires credential/bank access · 📋 requires runtime
access not currently held.

---

## A. Restart resilience

| # | Node / surface | What to verify | How | Type |
|---|---|---|---|---|
| A1 | `fnb-ledger-sync-worker` | SequenceTracker resumes from `shadow_ledger` SQL store (no gap flagged falsely after restart) | Inspect `shadow_ledger.highest_sequence` before/after a controlled restart; confirm no spurious `gap` verdict | 🧪 |
| A2 | `bank-agent-node` SB loop | Reconnects after SB drop with exponential backoff up to `_SB_BACKOFF_MAX_S`; `sb_connected` flag recovers | Observe `sb_connected` + `last_error` across a namespace kill | 🧪 |
| A3 | `benjii-prime` VectorMesh | `VECTORMESH_PATH` snapshot restores state after restart; failure emits event | Restart with snapshot present/absent; check restore event | 🧪 |
| A4 | `korenet-prime` registry | Registrations **persist** across restart (currently in-memory → they don't) | Restart; `GET /api/v1/agents` before/after | 🧪 (expected FAIL today → GAP-005) |
| A5 | `agent-heartbeat` store | With Redis absent, heartbeat state is lost on restart; with Redis, retained | Restart korenet-api with/without Redis; query `/api/v1/fleet/agents/{id}/status` | 🧪 |
| A6 | `QuantumHandshake.Module` sessions | Sessions survive restart (currently in-memory → they don't) | Restart; query a prior session id | 🧪 (expected FAIL today → GAP-007) |
| A7 | `fnb-bank-node` | Restart re-reads creds from env/Key Vault; pending state recovers when creds provisioned | Toggle secret presence; observe readiness/callback acceptance | 🧪🔒 |

## B. Credential expiry / rotation

| # | Node | What to verify | How | Type |
|---|---|---|---|---|
| B1 | `fnb-edge` | Expired/rotated transport cert or OAuth secret is detected and surfaced as `degraded`+`unmetRequirements`, not a crash or silent 503 | Rotate secret (test env); confirm `/readyz` names the gap and proxied calls fail 503 with named requirement | 🧪🔒 |
| B2 | KSSCP delegation/mandate expiry | `KoreQuantumHandshake` returns `Expired`/`Revoked` when delegation/mandate lapses | Point registry at an expired delegation record; execute handshake; assert verdict | 🧪 |
| B3 | Certificate expiry | Handshake returns `Expired` when node cert `CertificateExpiresAt <= now` | Expired cert in registry → `HandshakeResult.Expired` | 🧪 |
| B4 | `ICI_WEBHOOK_SECRET` rotation | Old signature rejected; new accepted; fail-closed | Rotate secret; replay a signed request | 🧪 |

## C. Connection loss

| # | Path | What to verify | How | Type |
|---|---|---|---|---|
| C1 | bank-agent → ICI | Non-2xx ingestor response does NOT complete the SB message (post-GAP-001 fix) | Stub ingestor 500; confirm abandon/dead-letter not complete | 🧪 |
| C2 | SB → bank-agent | Message lock expiry returns message to queue (peek-lock discipline) | Hold processing > lock duration; observe redelivery | 🧪 |
| C3 | bank-agent → universal-settlement | RTN callback failure counted (`rtn_callbacks_failed`), not retried into a false `DELIVERED` | Block endpoint; check counters | 🧪 |
| C4 | fnb-bank-node → fnb-agent-node | Agent unreachable → 503 + "not stored, bank should retry" | Stop agent; POST callback | 🧪 |
| C5 | edge-gateway → upstream | Missing upstream → 503; upstream fail → 502; denied pairing → 403 | Three probes against desired service | 🧪 (blocked until edge-gateway deployed → GAP-010) |

## D. Subscription & initial-sync recovery

| # | Node | What to verify | How | Type |
|---|---|---|---|---|
| D1 | `fnb-ledger-sync-worker` | `maxDeliveryCount`=5 poison → dead-letter (not infinite redelivery) | Publish malformed event; confirm DLQ | 🧪 |
| D2 | `bank-agent-node` | `bankId` filter: event with missing/wrong `bankId` is completed without forwarding (unattributable) | Publish wrong-bank event; confirm complete + `last_error` note | 🧪 |
| D3 | Shadow-ledger watermark | `highest_sequence` is the durable checkpoint for INITIAL SYNC resume | Read `railsync.bank_shadow_ledger` before/after restart | ✅📋 |

## E. Deactivation / revocation

| # | Node | What to verify | How | Type |
|---|---|---|---|---|
| E1 | KSSCP node revocation | `Node.Revoked=true` → handshake `Revoked` verdict | Revoke node record; execute handshake | 🧪 |
| E2 | Delegation revocation | `Delegation.Revoked` → `Revoked`/`MandateMismatch` | Revoke delegation; execute handshake | 🧪 |
| E3 | `bank_vault_binding` revocation | `revoked_at` set → RECONCILE denied in `_destination_exception` | Set `revoked_at`; run find() → `DESTINATION_UNRESOLVED` | 🧪 |
| E4 | Deactivation path | No node type shows a deactivation/lease-expiry path in code — confirm whether one exists elsewhere | 📋 search + runtime | ✅📋 |

## F. Acceptance gates for "registered" claims

Before any node is reported `Active`/`Ready`, require:

| Dimension | Check | Passes today? |
|---|---|---|
| Process health | liveness probe | ✅ (all) |
| Internal registration | registry write confirmed + read-back | ❌ (GAP-002: assumed after write) |
| Counterpart authentication | live credential-bound call succeeded | 🔒 UNVERIFIED (fnb-edge only real path) |
| Session readiness | session/token live | 🔒 UNVERIFIED |
| Inbound-channel readiness | subscription active + consumer running | ✅ internal (fnb-agent, generic agent) |
| Synchronisation freshness | watermark advancing | 📋 (check `bank_shadow_ledger`) |
| Verified functional capability | counterpart accepted a real op | 🔒 UNVERIFIED |

> Only require the dimensions relevant to each node type — a conduit
> (`bank-agent-node`) has no counterpart-authentication dimension; the honest
> answer is `n/a`, not a fabricated pass.
