# 30 — OMEGAFINAL ACCEPTANCE TESTS

The gate that must be passed before OMEGA FINAL may be declared

**Generated:** 2026-09-07T00:58:38Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Result

| Outcome | Count |
|---|---|
| PASS (scoped) | 1 |
| PARTIAL | 7 |
| FAIL | 17 |
| CANNOT ASSERT | 6 |

**OMEGA FINAL is not achievable today.**

## On "CANNOT ASSERT"

This is deliberately distinguished from FAIL. FAIL means the check was evaluated and did not
pass. CANNOT ASSERT means no evidence was located either way — and it must **never** be recorded
as a pass. Converting an unknown into a pass is the exact failure mode this whole assessment
exists to prevent.

## The suite

| # | Check | Requirement | Current | Basis |
|---|---|---|---|---|
| 1 | BUILD | `dotnet build` on `KoreNet.Solution.sln` and every service image builds from a clean clone of `origin/main` | **CANNOT ASSERT** | Historical evidence of main being left in a half-migrated non-compiling state. Requires a clean-clone build gate. |
| 2 | UNIT TESTS | Full unit suite green | PARTIAL | 205 of 730 components have any test evidence (G-P1-011). A green run over 28% coverage is not the assertion required here. |
| 3 | INTEGRATION TESTS | Service-to-service integration suite green | **CANNOT ASSERT** | No estate-wide integration suite located. |
| 4 | E2E TESTS | End-to-end payment lifecycle green | **CANNOT ASSERT** | Requires a working rail (G-P0-010) and a canonical payment store (G-P0-009). |
| 5 | SECURITY TESTS | No class-level anonymous financial surface; no plaintext secret in any spec | **FAIL** | G-P0-001, G-P0-002. |
| 6 | DEPENDENCY SCANS | No critical advisories | **CANNOT ASSERT** | No estate-wide scan result located. |
| 7 | CONTAINER SCANS | No critical findings | **CANNOT ASSERT** | No estate-wide scan result located. |
| 8 | DATABASE MIGRATIONS | Migrations apply cleanly from empty | PARTIAL | Schemas are fully migrated in the live database. An already-applied migration will not re-run, so a repository fix does not correct live rows — that has already bitten once. |
| 9 | DISASTER RECOVERY | Documented, exercised | **FAIL** | G-P1-014 — no exercised restore or failover. |
| 10 | BACKUP RESTORE | Restore drill evidenced | **FAIL** | G-P1-014. |
| 11 | EVENT REPLAY | Replay reproduces identical terminal state | **FAIL** | G-P1-015. |
| 12 | IDEMPOTENCY | Duplicate delivery produces no second effect | PARTIAL | Genuine in the reservation service; unproven across the event path. |
| 13 | RECONCILIATION | Internal state reconciles to bank statements | **FAIL** | G-P0-007 — no statement table exists. Structurally impossible today. |
| 14 | LEDGER INTEGRITY | Chain integrity verified | PASS* | Zero orphan chain links measured over 196 shadow ledger entries. Scoped to that population only. |
| 15 | AUTHORIZATION | Every state-changing route authenticated and authorized | **FAIL** | G-P0-001. |
| 16 | POLICY | Policy engine evaluates and enforces | **FAIL** | G-P0-020 — `triggersConfigured: 0` in production. |
| 17 | AUDIT | Complete, immutable, queryable | **FAIL** | G-P0-012 — secret access is entirely unaudited. |
| 18 | OBSERVABILITY | Signals reflect reality | **FAIL** | G-P0-003 — 50 workloads fabricate health. |
| 19 | FAILOVER | Exercised | **FAIL** | G-P1-014. |
| 20 | ROLLBACK | Verified | PARTIAL | Practice exists; no rehearsed financial rollback. |
| 21 | MONITORING | Covers every production workload | **FAIL** | Most spoofed workloads have no probes at all. |
| 22 | ALERTING | Routed and acknowledged | PARTIAL | EventBus error topics and Teams routing exist and are used. |
| 23 | NO P0 GAPS | Zero open P0 | **FAIL** | 21 open. |
| 24 | NO UNCONTROLLED PRIVILEGED PATHS | None | **FAIL** | 79 anonymous controllers; a shared identity holds vault-scope write. |
| 25 | NO SILENT DATA LOSS | None | **FAIL** | G-P0-004 — bank callbacks acknowledged and discarded. |
| 26 | NO UNVERIFIED EXTERNAL CLAIMS | None | **FAIL** | G-P0-018 — self-generated licences, AP/ASN and BIC attributed to third parties. |
| 27 | NO PRODUCTION SIMULATION CONTAMINATION | None | PARTIAL | Guards now block the main fabrication paths; 6 unremediated scripts remain (G-P1-016). |
| 28 | NO UNCONTROLLED MINTING | None | PARTIAL | Governed path is gated; `_run_sovereign_stack.py` bypasses it for M1 deploy and monetary orchestrate. |
| 29 | NO UNCONTROLLED BURNING | None | **CANNOT ASSERT** | Burn/retirement is an un-owned family. |
| 30 | NO UNCONTROLLED FINANCIAL TRANSFERS | None | **FAIL** | G-P0-001 plus G-P1-001 — anonymous surfaces and unreserved dispatch. |
| 31 | NO UNDOCUMENTED ADMINISTRATIVE OVERRIDES | None | **FAIL** | `x-superadmin-override` header pattern; `ConfirmShadowAttestation` arming override; GodMode bypass counting. |

## How to run this as a gate, not a document

Each row must become an executable check emitting machine-readable evidence with a
`correlationId`, following the pattern already established by
`docs/runbooks/tools/golive_readiness_check.py` — read-only, fail-closed, exit 0/2, and it never
arms anything.

Three properties are non-negotiable for each check:

1. **It computes truth without agent cooperation.** A check an agent can talk its way past is not
   a check.
2. **It has a baseline that only shrinks.** The fabricated-acknowledgement regression test is the
   model: `BASELINE_UNREMEDIATED_COUNT = 6`, and it may only go down.
3. **It is validated against a known planted true positive before it is trusted.** A detector that
   silently skips a file it cannot parse reports zero findings and is worse than no detector —
   that has already happened once here, on the single most important file in the scan.

## Pre-declaration checklist

Before anyone declares OMEGA FINAL:

- [ ] Zero open P0 gaps in `06_OMEGA_GAP_MATRIX.json`
- [ ] Zero open P1 gaps
- [ ] Every CANNOT ASSERT resolved to PASS or FAIL by real evidence
- [ ] Every external dependency in `29_EXTERNAL_DEPENDENCY_REGISTER.json` at VERIFIED or explicitly out of scope
- [ ] Every family's `currentTier` equal to 14
- [ ] The acceptance suite runs green from a clean clone, unattended, twice
- [ ] A human signs the result — and the signature is a real signature, not a filename string
