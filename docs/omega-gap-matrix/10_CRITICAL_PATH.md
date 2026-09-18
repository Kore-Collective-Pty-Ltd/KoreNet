# 10 — OMEGAFINAL CRITICAL PATH

Shortest defensible path from the current state to OMEGA FINAL

**Generated:** 2026-09-07T01:58:39Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Current position

**TIER 0 DISCOVERY** — set by the weakest family, capped by open P0 gaps.

```
CURRENT (tier 0)
  -> FOUNDATION -> CORE -> INTEGRATED -> PRODUCTION -> SOVEREIGN
  -> OMEGA -> OMEGA PRIME -> OMEGA ULTRA -> OMEGA ULTRA PRIME
  -> INFINITY -> INFINITY+ -> INFINITY++ -> INFINITY+++ -> OMEGA FINAL
```

## The one thing that must be true first

Nothing above INTEGRATED is meaningful while health, reconciliation and payment-state signals can
be fabricated. Tier progression measured against a lying substrate is worse than no measurement,
because it manufactures confidence. **Wave 0 and Wave 2 are therefore not optional prerequisites —
they are what makes every later measurement mean anything.**

## Transitions

### TIER 0 DISCOVERY -> TIER 1 FOUNDATION

Already met by every owned family. The 17 un-owned families reach it only when a component owns them (G-P2-001).

### TIER 1 FOUNDATION -> TIER 2 CORE

Blocked by every open P0 with tierCap 2: G-P0-001, G-P0-002, G-P0-004, G-P0-006, G-P0-008, G-P0-009, G-P0-014, G-P0-016, G-P0-018. Also needs TEST >= 15 on families where it is currently 0 (G-P1-011).

### TIER 2 CORE -> TIER 3 INTEGRATED

Requires real service-to-service integration and a security baseline: G-P0-003 (honest health), G-P0-005 (ack persistence), G-P0-007 (statement store), G-P0-010 (rail credentials), G-P0-011 (PKI), G-P0-013 (token rotation), G-P0-020 (KRPT activation), G-P0-021 (agent assertion provenance).

### TIER 3 INTEGRATED -> TIER 4 PRODUCTION

Requires CI/CD, monitoring, alerting, backup, rollback and an operational runbook: G-P0-012 (vault audit logging), G-P1-002 (CronJob duplication), G-P1-003 (deploy split-brain), G-P1-006 (ingress ownership), G-P1-011 (tests/CI coverage), G-P1-014 (disaster recovery), G-P0-022 (governance records in git).

### TIER 4 PRODUCTION -> TIER 5 SOVEREIGN

Requires policy enforcement, immutable audit, multi-party authorization, evidence management and high-integrity state: G-P1-001 (reservation on dispatch), G-P1-004 (runbook handler integrity), G-P1-005 (measured shadow rehearsal), G-P1-007 (readiness registry truth), G-P1-008 (genesis run), G-P1-010 (HSM), G-P1-012 (duplicate identities), G-P1-013 (empty services), G-P1-016 (forced acks), G-P1-017 (identity segregation).

### TIER 5 SOVEREIGN -> TIER 6 OMEGA

Requires full ecosystem integration and a complete event/policy/risk/audit model: G-P1-009 (Fabric pipelines), G-P1-015 (event replay), G-P2-001 (family ownership), G-P2-002 (UNKNOWN components), G-P2-003 (documentation), G-P2-004 (bypass counting), G-P2-005 (source encoding).

### TIER 6 OMEGA -> TIER 7 OMEGA PRIME

Requires continuous validation, bounded self-healing, automated anomaly and dependency analysis, and cross-system state verification: G-P2-007 (agent grant vs served catalogue), G-P2-010 (CRM convergence).

### TIER 7 OMEGA PRIME -> TIER 8 OMEGA ULTRA

Requires continuous architecture, security and data-quality validation plus automated resilience testing: G-P2-006 (rail-limit enforcement), G-P2-009 (oracle consensus and bridge finality).

### TIER 8 OMEGA ULTRA -> TIER 9 OMEGA ULTRA PRIME

Requires real-time system-wide state correlation, cross-domain policy evaluation, automated exception management and predictive failure detection. No component owns this today; it is new build on top of a converged ledger.

### TIER 9 OMEGA ULTRA PRIME -> TIER 10 OMEGA ULTRA PRIME INFINITY

Requires bounded autonomous operation, system-wide observability, event replay, deterministic recovery, cross-region resilience, cryptographic evidence and continuous compliance verification: G-P1-015, G-P1-014, G-P1-010.

### TIER 10 OMEGA ULTRA PRIME INFINITY -> TIER 11 OMEGA ULTRA PRIME INFINITY+

Requires advanced autonomous remediation, dynamic workload management, predictive scaling and anomaly correlation. Prerequisite: honest health signals (G-P0-003) — autonomous remediation driven by fabricated health is actively dangerous.

### TIER 11 OMEGA ULTRA PRIME INFINITY+ -> TIER 12 OMEGA ULTRA PRIME INFINITY++

Requires cross-family autonomous orchestration, policy-driven resource optimisation, system-wide dependency intelligence and production-isolated simulation.

### TIER 12 OMEGA ULTRA PRIME INFINITY++ -> TIER 13 OMEGA ULTRA PRIME INFINITY+++

Requires continuous optimisation and automated architecture, security, data and operational drift detection: G-P2-008, G-P3-001, G-P3-002.

### TIER 13 OMEGA ULTRA PRIME INFINITY+++ -> TIER 14 OMEGA FINAL

Requires all of the above plus zero unresolved P0, zero unresolved high-risk production defects, zero undocumented privileged pathways, zero uncontrolled financial execution paths, zero unverified external-status assumptions, zero silent reconciliation failures, tested disaster recovery, no production secrets in source, and verified rollback, restore, reconciliation, policy enforcement, authorization boundaries, integration health and operational ownership.

## Ordered critical path

The shortest ordering that respects the blocking dependencies in
`09_DEPENDENCY_GRAPH.json`:

| # | Gap | Severity | Wave | Why it is on the critical path |
|---|---|---|---|---|
| 1 | G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | P0 | 0 | caps affected families at TIER 3 INTEGRATED |
| 2 | G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | P0 | 0 | caps affected families at TIER 2 CORE |
| 3 | G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | P0 | 0 | caps affected families at TIER 2 CORE |
| 4 | G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work | P0 | 0 | caps affected families at TIER 2 CORE |
| 5 | G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | P0 | 0 | caps affected families at TIER 3 INTEGRATED |
| 6 | G-P0-018 — Self-generated authority artifacts assert third-party issuance | P0 | 0 | caps affected families at TIER 2 CORE |
| 7 | G-P1-016 — Six unremediated forced-acknowledgement scripts remain | P1 | 0 | caps affected families at TIER 5 SOVEREIGN |
| 8 | G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | P0 | 1 | caps affected families at TIER 2 CORE |
| 9 | G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads | P0 | 1 | caps affected families at TIER 2 CORE |
| 10 | G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate | P0 | 1 | caps affected families at TIER 3 INTEGRATED |
| 11 | G-P0-012 — Key Vault audit logging absent on all 21 vaults | P0 | 1 | caps affected families at TIER 4 PRODUCTION |
| 12 | G-P0-013 — Leaked ops token still live under three unrotated key names | P0 | 1 | caps affected families at TIER 3 INTEGRATED |
| 13 | G-P0-015 — Committed private keys and credential material remain compromised in pushed history | P0 | 1 | caps affected families at TIER 3 INTEGRATED |
| 14 | G-P0-020 — KRPT trigger registry is empty in production — zero triggers active | P0 | 1 | caps affected families at TIER 3 INTEGRATED |
| 15 | G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity | P1 | 1 | caps affected families at TIER 5 SOVEREIGN |
| 16 | G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | P0 | 2 | caps affected families at TIER 3 INTEGRATED |
| 17 | G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | P0 | 2 | caps affected families at TIER 2 CORE |
| 18 | G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | P0 | 2 | caps affected families at TIER 2 CORE |
| 19 | G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | P0 | 2 | caps affected families at TIER 2 CORE |
| 20 | G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | P0 | 2 | caps affected families at TIER 2 CORE |
| 21 | G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers | P1 | 2 | caps affected families at TIER 4 PRODUCTION |
| 22 | G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | P0 | 3 | caps affected families at TIER 3 INTEGRATED |
| 23 | G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | P1 | 3 | caps affected families at TIER 5 SOVEREIGN |
| 24 | G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired | P1 | 3 | caps affected families at TIER 5 SOVEREIGN |
| 25 | G-P1-013 — Three services have zero implementation behind live public hostnames | P1 | 3 | caps affected families at TIER 5 SOVEREIGN |
| 26 | G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | P1 | 4 | caps affected families at TIER 4 PRODUCTION |
| 27 | G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | P1 | 4 | caps affected families at TIER 4 PRODUCTION |
| 28 | G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | P1 | 4 | caps affected families at TIER 4 PRODUCTION |
| 29 | G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | P1 | 4 | caps affected families at TIER 5 SOVEREIGN |
| 30 | G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows | P1 | 4 | caps affected families at TIER 6 OMEGA |
| 31 | G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI | P1 | 4 | caps affected families at TIER 4 PRODUCTION |
| 32 | G-P1-012 — Duplicate component identities across the tree (8 name-collision groups) | P1 | 4 | caps affected families at TIER 5 SOVEREIGN |
| 33 | G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | P1 | 4 | caps affected families at TIER 4 PRODUCTION |
| 34 | G-P0-021 — Agents assert governance and verification they cannot support | P0 | 5 | caps affected families at TIER 3 INTEGRATED |
| 35 | G-P0-022 — Governance records that agents are instructed to read are untracked in git | P0 | 5 | caps affected families at TIER 4 PRODUCTION |
| 36 | G-P1-004 — Runbook registration does not imply an executable handler | P1 | 5 | caps affected families at TIER 5 SOVEREIGN |
| 37 | G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | P1 | 5 | caps affected families at TIER 5 SOVEREIGN |
| 38 | G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | P1 | 6 | caps affected families at TIER 6 OMEGA |

## Honest note on duration

This assessment deliberately does not estimate elapsed time. Several items on the critical path
are not engineering-bound at all: bank credential issuance (G-P0-010), CA key custody
(G-P0-011), the money record-of-truth decision (G-P0-009), and legal assessment of prior
artifact distribution (G-P0-018) are gated on external parties or on the owner. Publishing a
schedule for those would be exactly the kind of unfounded assertion this assessment exists to
eliminate.
