# 28 — DISASTER RECOVERY GAPS

Backup, restore, failover, replay and continuity

**Generated:** 2026-09-13T02:35:05Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Standing

**No RPO or RTO declaration, no exercised restore and no failover evidence was located for any
critical financial store.** `DisasterRecovery` has no owning component; the family is
un-owned with capability references scattered across other components.

This is not a low-probability concern. `korenet_fabric` holds the settlement, vault, nostro and
genesis schemas in a single database. A `DeadManSwitch.Module` exists, and backup manifests exist,
but neither constitutes an exercised recovery capability.

## Requirement-by-requirement

| OMEGA FINAL requirement | State | Note |
|---|---|---|
| BACKUP RESTORE = PASS | **CANNOT ASSERT** | No exercised restore located |
| FAILOVER = PASS | **CANNOT ASSERT** | No exercised failover located |
| EVENT REPLAY = PASS | **CANNOT ASSERT** | No replay harness located (G-P1-015) |
| IDEMPOTENCY = PASS | PARTIAL | Genuine idempotency exists in the reservation service on `(IdempotencyKey, RequestHash)`; not proven across the event path |
| ROLLBACK = PASS | PARTIAL | Rollback scripts and snapshot practice exist; no rehearsed rollback of a financial state change |
| Cross-region resilience | PARTIAL | Regional Helm values exist for several regions; no evidenced regional failover |

## Continuity capabilities that do exist

`QuantumSovereignLauncher/` and `SatelliteMesh.Module/` provide an out-of-band relay concept for
continuity when terrestrial infrastructure is unavailable. This is a genuine architectural asset.
It has not been exercised, and an unexercised continuity path is a plan, not a capability.

## Minimum credible programme

1. Declare RPO and RTO per critical store. Without a target, "recovered" is undefined.
2. Exercise a restore of `korenet_fabric` into an isolated environment and reconcile row counts
   against the source.
3. Exercise a rollback of one non-financial deployment end to end, then one financial one under
   the governed gate.
4. Build the event-replay harness (G-P1-015) — it is a prerequisite for tier 10 and above.
5. Exercise a region-loss failover.
6. Only then assert the DR line in the acceptance suite.

Each step produces evidence. Until it does, the honest answer to "is DR tested" is **no**.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | OPEN | 0 | EXTEND | ENGINEERING |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | PARTIAL | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |

## Detail

### G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F64 SETTLEMENT, F92 EVENT PLATFORM |
| Brownfield mode | EXTEND |
| Wave | 0 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The originally recorded defect — a fake responder returning 200 {"status":"ok"} on every path while discarding the body — is no longer present. default/kore-jpm-callback-unifier runs the real ASP.NET Core service (image jwt-failclosed-20260731-1551, 3/3 ready) behind a zero-trust ingress auth-url, and every unauthenticated path now returns 401 from nginx. Two defects remain. First, the service defines no HTTP POST route at all: Program.cs calls MapControllers() but the project has no controllers and no MapPost, so the only HTTP surface is MapGet("/"), /health and Swagger. An authenticated POST to /api/v1/callback reaches a 404, not a handler; inbound callbacks are accepted only over gRPC. Second, CallbackUnifierService.SaveCallbackAsync writes to Redis with TimeSpan.FromDays(30) and to no durable store, so a counterparty bank's record of a payment or settlement is deleted by design 30 days after receipt.

**Evidence.**

- KoreNet.JPM.Totality/kore-jpm-callback-unifier — no Controllers directory; no MapPost or HttpPost anywhere in the project
- kore-jpm-callback-unifier/Services/CallbackUnifierService.cs:258-261 — StringSetAsync with a 30-day TTL is the only persistence
- Live ns=default: image jwt-failclosed-20260731-1551, ASP.NET Core request logs, ingress auth-url to korenet-api zero-trust validate; GET / and GET /health both return nginx 401
- Duplicate ingress on the same public host in ns=korenet declares backend-protocol=HTTP but targets port 50051 (gRPC), which can serve neither protocol correctly
- KoreNet.JPM.Totality/helm/kore-jpm-callback-unifier/values.yaml — the chart's own ingress sets backend-protocol GRPC on grpcPort 50051, matching neither live ingress

**Impact.** A counterparty bank posting a payment or settlement callback over HTTPS reaches a service with no route to receive it. Callbacks that do arrive over gRPC are retained for 30 days and then removed, so the evidence of what the bank told us expires well inside any financial retention obligation.

**Remediation risk.** Blocked on a fact that is not in the repository: the protocol, path and payload JPMorgan actually posts. Building an HTTP endpoint without the counterparty integration specification would be inventing the contract. Confirm whether the bank was ever intended to call gRPC, or whether an HTTP endpoint was assumed and never written, before any code is added. Changing the ingress or deploying a callback processor is a change to an external counterparty path.

**Done when.**

- Callback payload persisted to a durable store with a retention period set by policy, not a 30-day cache TTL
- Callback retrievable by correlation id after the cache would have expired
- Malformed payload dead-lettered, never 200-ACKed
- Counterparty-visible acknowledgement matches internal persistence
- Exactly one ingress claims jpm-callback.korenet.cloud, and its backend-protocol matches the port it targets

### G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F78 DISASTER RECOVERY, F91 DATA PLATFORM, F64 SETTLEMENT |
| Brownfield mode | CREATE |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** An offline restore-drill evaluator now rejects unratified objectives and invalid elapsed measurements. Local tests validate that behavior; owner-approved recovery objectives, production-store restore evidence and regional failover evidence remain unverified.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — F78 has no owning component directory
- Capability probe: disaster-recovery keywords appear in source but no owning component exists
- Scripts/dr/restore_drill.py; tests/test_dr_restore_drill.py

**Impact.** OMEGA FINAL explicitly requires verified restore and verified failover. Neither can be asserted.

**Remediation risk.** A restore drill against production data must be performed into an isolated environment.

**Done when.**

- Declared RPO/RTO per critical store
- Restore drill executed and evidenced
- Region-loss failover exercised

### G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F92 EVENT PLATFORM, F64 SETTLEMENT, F65 RECONCILIATION |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** A deterministic offline replay harness now binds duplicate identity to both request hash and lifecycle operation, refusing conflicting reuse without a second effect. Synthetic regressions pass; replay of an approved captured production window and live consumer idempotency remain unverified.

**Evidence.**

- AGENTS.md — Peek-Lock Receive Discipline section
- ControlPlaneEvents/ (verified present as a component directory)
- Scripts/settlement_replay_harness.py; tests/test_settlement_replay_harness.py

**Impact.** OMEGA ULTRA PRIME INFINITY requires event replay and deterministic recovery.

**Remediation risk.** Replaying financial events without idempotency proof risks duplicate effects.

**Done when.**

- Replay of a captured event window reproduces identical terminal state
- Duplicate delivery produces no second effect
