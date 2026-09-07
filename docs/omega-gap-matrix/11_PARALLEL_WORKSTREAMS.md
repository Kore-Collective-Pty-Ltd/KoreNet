# 11 — PARALLEL WORKSTREAMS

Which gaps can be worked simultaneously, and which must not be

**Generated:** 2026-09-07T01:58:39Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Parallelisation rule applied

Two gaps may run in parallel only when neither changes a contract the other depends on.
Where that condition fails, the dependency is recorded in `blockedBy` and the gaps are placed
in different waves.

## Explicit anti-parallel constraints

These pairs **must not** run concurrently. Each has already caused a real incident in this
repository.

| Do not parallelise | Reason |
|---|---|
| G-P0-009 (canonical payment store) with G-P1-001 (reservation wiring) or G-P2-010 (CRM convergence) | Both consume the payment contract that G-P0-009 defines. Wiring against a contract that is about to change guarantees rework. |
| G-P0-003 (de-spoof health) with G-P1-003 (stray Helm cleanup) | Both mutate the same live deployments. Concurrent mutation is how the 44-hostname outage risk materialises. |
| G-P0-011 (PKI) with G-P0-015 (key rotation) | Rotation requires an issuing CA. This is the recorded circular dependency; break it by standing up the two-tier PKI first. |
| G-P0-007 (statement store) with G-P0-006 (nostro correction) | Correcting reconciliation flags before statements exist replaces one self-asserted value with another. |
| Any two edits to `Tools/runbook-executor/src/index.ts` | Concurrent edits to this file have already clobbered a registration once. Serialise it. |
| Any two edits to `KoreNet.API/Controllers/*` during G-P0-001 | Concurrent modification of these files by other processes has already produced a false-positive regression report. |

## Waves

## WAVE 0 — CONTAINMENT AND TRUTH

Stop the system asserting things that are not true. Nothing here waits on anything else, and everything later depends on these being done first.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | P0 | REPAIR | HIGH | - | G-P0-004, G-P1-003, G-P1-013 | ENGINEERING |
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | P0 | BUILD | MEDIUM | G-P0-003 | - | ENGINEERING |
| G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | P0 | REPAIR | MEDIUM | - | - | HUMAN |
| G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work | P0 | REPAIR | MEDIUM | - | - | ENGINEERING |
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | P0 | REPAIR | MEDIUM | - | G-P3-001 | HUMAN |
| G-P0-018 — Self-generated authority artifacts assert third-party issuance | P0 | DEPRECATE | LOW | - | - | HUMAN |
| G-P1-016 — Six unremediated forced-acknowledgement scripts remain | P1 | REPAIR | LOW | - | - | HUMAN |

## WAVE 1 — AUTHORIZATION, SECRETS AND IDENTITY

Close the credential and authorization surface. Runs fully in parallel with Wave 0 — different files, different systems.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | P0 | REPAIR | HIGH | - | - | ENGINEERING |
| G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads | P0 | REPAIR | HIGH | - | - | OPERATOR |
| G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate | P0 | EXTEND | HIGH | - | G-P0-015, G-P1-010 | HUMAN |
| G-P0-012 — Key Vault audit logging absent on all 21 vaults | P0 | CREATE | LOW | - | G-P1-017 | OPERATOR |
| G-P0-013 — Leaked ops token still live under three unrotated key names | P0 | REPAIR | LOW | - | - | OPERATOR |
| G-P0-015 — Committed private keys and credential material remain compromised in pushed history | P0 | REPAIR | HIGH | G-P0-011 | - | HUMAN |
| G-P0-020 — KRPT trigger registry is empty in production — zero triggers active | P0 | REPAIR | LOW | - | - | ENGINEERING |
| G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity | P1 | REPAIR | MEDIUM | G-P0-012 | - | OPERATOR |

## WAVE 2 — LEDGER AND SOURCE OF TRUTH

Establish what is true about money. This is the largest single body of work and the one that unblocks the most downstream tiers.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | P0 | EXTEND | MEDIUM | - | - | ENGINEERING |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | P0 | REPAIR | MEDIUM | G-P0-007 | - | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | P0 | REPAIR | HIGH | - | G-P0-006, G-P0-008, G-P1-008 | ENGINEERING |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | P0 | REPAIR | HIGH | G-P0-007 | - | ENGINEERING |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | P0 | REFACTOR | VERY_HIGH | - | G-P1-001, G-P1-009, G-P1-015, G-P2-001, G-P2-010 | HUMAN |
| G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers | P1 | INTEGRATE | MEDIUM | G-P0-009 | - | ENGINEERING |

## WAVE 3 — EXTERNAL RAILS AND OWNERSHIP

Everything requiring an external party or a structural ownership decision. Start the external requests in Wave 0 — lead time, not effort, is the constraint.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | P0 | EXTERNAL_DEPENDENCY | LOW | - | - | EXTERNAL |
| G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | P1 | EXTEND | HIGH | G-P0-007 | - | ENGINEERING |
| G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired | P1 | EXTEND | HIGH | G-P0-011 | - | OPERATOR |
| G-P1-013 — Three services have zero implementation behind live public hostnames | P1 | DEPRECATE | MEDIUM | G-P0-003 | - | HUMAN |
| G-P2-001 — 17 families have no owning component directory | P2 | REFACTOR | HIGH | G-P0-009 | - | ENGINEERING |
| G-P2-002 — Three components carry a build manifest with no source (was 52; the rest was packaging) | P2 | DEPRECATE | LOW | - | - | ENGINEERING |
| G-P2-006 — PayShap is limited to ZAR 3,000 per transaction and per day | P2 | REUSE | LOW | - | - | ENGINEERING |
| G-P2-009 — Oracle price integrity and bridge finality are asserted, not independently proven | P2 | EXTEND | HIGH | - | - | ENGINEERING |

## WAVE 4 — OPERATIONS, DEPLOYMENT AND RECOVERY

Make the platform operable and recoverable. Depends on Wave 0 because you cannot build monitoring on fabricated health.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | P1 | REPAIR | MEDIUM | - | - | OPERATOR |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | P1 | MIGRATE | VERY_HIGH | G-P0-003 | G-P1-006 | HUMAN |
| G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | P1 | REPAIR | HIGH | G-P1-003 | G-P1-007 | ENGINEERING |
| G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | P1 | REPAIR | MEDIUM | G-P1-006 | - | ENGINEERING |
| G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows | P1 | EXTEND | MEDIUM | G-P0-009 | - | ENGINEERING |
| G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI | P1 | EXTEND | VERY_HIGH | - | G-P2-008 | ENGINEERING |
| G-P1-012 — Duplicate component identities across the tree (8 name-collision groups) | P1 | MIGRATE | MEDIUM | - | - | ENGINEERING |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | P1 | CREATE | HIGH | - | - | ENGINEERING |
| G-P2-003 — Only 94 of 730 components carry a README | P2 | EXTEND | MEDIUM | - | - | ENGINEERING |
| G-P2-010 — CRM is an independent data island with only a narrow push linkage | P2 | INTEGRATE | MEDIUM | G-P0-009 | - | ENGINEERING |

## WAVE 5 — GOVERNANCE AND EVIDENCE INTEGRITY

Make governance claims checkable rather than asserted. Depends on Wave 1 for identity.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P0-021 — Agents assert governance and verification they cannot support | P0 | CREATE | HIGH | - | G-P2-007 | ENGINEERING |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | P0 | REPAIR | LOW | - | - | HUMAN |
| G-P1-004 — Runbook registration does not imply an executable handler | P1 | REFACTOR | MEDIUM | - | - | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | P1 | CREATE | HIGH | - | - | HUMAN |
| G-P2-004 — GodMode bypass counting still inflates completion in 70 orchestrators | P2 | REPAIR | HIGH | - | - | ENGINEERING |
| G-P2-005 — Common.Fabric sources are not valid UTF-8, and several files carry corrupted line endings | P2 | REPAIR | MEDIUM | - | - | ENGINEERING |
| G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change | P2 | EXTEND | MEDIUM | G-P0-021 | - | ENGINEERING |

## WAVE 6 — AUTONOMY, DRIFT DETECTION AND HYGIENE

Continuous validation and drift detection. Requires a stable baseline from Waves 0-4.

| Gap | Sev | Mode | Complexity | Blocked by | Blocks | Closable by |
|---|---|---|---|---|---|---|
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | P1 | CREATE | HIGH | G-P0-009 | - | ENGINEERING |
| G-P2-008 — Continuous drift detection (architecture, security, data, operations) does not exist | P2 | CREATE | HIGH | G-P1-011 | - | ENGINEERING |
| G-P3-001 — Repository root holds thousands of one-off execution scripts and artifacts | P3 | MIGRATE | MEDIUM | G-P0-017 | - | HUMAN |
| G-P3-002 — Stranded capacity-bound workloads and stale image tags recur | P3 | REPAIR | LOW | - | - | OPERATOR |
| G-P4-001 — Fabric capacity billed hourly should be paused between uses | P4 | REUSE | LOW | - | - | OPERATOR |

## Cross-wave concurrency

| Concurrent | Safe? | Note |
|---|---|---|
| Wave 0 + Wave 1 | Yes | Disjoint file sets and disjoint systems. |
| Wave 0 + Wave 3 external requests | Yes | Wave 3 is lead-time bound; issue the requests immediately. |
| Wave 1 + Wave 2 | Partially | Both touch `KoreNet.API`. Serialise per-file, not per-wave. |
| Wave 2 + Wave 4 | No | Wave 4 monitoring should be built against the converged ledger, not the fragmented one. |
| Wave 5 + Wave 6 | Yes | Governance provenance and drift detection are independent. |
