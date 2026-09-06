# 28 — DISASTER RECOVERY GAPS

Backup, restore, failover, replay and continuity

**Generated:** 2026-09-06T12:13:54Z  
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
| G-P0-004 — jpm-callback.korenet.cloud acknowledges and discards inbound bank callbacks | **P0** | OPEN | 0 | REPAIR | ENGINEERING |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | OPEN | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | OPEN | 6 | CREATE | ENGINEERING |

## Detail

### G-P0-004 — jpm-callback.korenet.cloud acknowledges and discards inbound bank callbacks

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F64 SETTLEMENT, F92 EVENT PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** default/kore-jpm-callback-unifier (3 replicas, public host) returns 200 {"status":"ok"} to POST / , /api/v1/callback and /jpm/payment-status while discarding the request body entirely.

**Evidence.**

- Recorded finding: CRITICAL-fake-health-responder-52-workloads, section 'MOST SEVERE' (verified by POST)
- KoreNet.JPM.Totality/kore-jpm-callback-unifier — real implementation exists and builds clean

**Impact.** External-counterparty financial data loss masked by a 200. Payment/settlement callbacks from a counterparty bank are being ACKed as received and dropped.

**Remediation risk.** Deploying a live bank-callback processor is a real change to an external counterparty path.

**Done when.**

- Callback payload persisted and retrievable by correlation id
- Malformed payload dead-lettered, never 200-ACKed
- Counterparty-visible acknowledgement matches internal persistence

### G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F78 DISASTER RECOVERY, F91 DATA PLATFORM, F64 SETTLEMENT |
| Brownfield mode | CREATE |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** No RPO/RTO declaration, no exercised restore and no failover evidence was located for the settlement, ledger or vault data stores.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — F78 has no owning component directory
- Capability probe: disaster-recovery keywords appear in source but no owning component exists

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
| State | OPEN |
| Families | F92 EVENT PLATFORM, F64 SETTLEMENT, F65 RECONCILIATION |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Peek-lock discipline is documented in AGENTS.md, but no replay harness or idempotency proof was located for the settlement event flow.

**Evidence.**

- AGENTS.md — Peek-Lock Receive Discipline section
- ControlPlaneEvents/ (verified present as a component directory)

**Impact.** OMEGA ULTRA PRIME INFINITY requires event replay and deterministic recovery.

**Remediation risk.** Replaying financial events without idempotency proof risks duplicate effects.

**Done when.**

- Replay of a captured event window reproduces identical terminal state
- Duplicate delivery produces no second effect
