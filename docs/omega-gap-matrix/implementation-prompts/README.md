# Implementation prompts

_Generated 2026-09-13T00:54:27Z._

One repository-specific implementation prompt per open P0, P1 and P2 gap (48 prompts). Each is scoped to this codebase — no generic instructions.

| Gap | Severity | Wave | Closable by | Prompt |
|---|---|---|---|---|
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | P0 | 1 | ENGINEERING | [G-P0-001.md](implementation-prompts/G-P0-001.md) |
| G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads | P0 | 1 | OPERATOR | [G-P0-002.md](implementation-prompts/G-P0-002.md) |
| G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | P0 | 0 | ENGINEERING | [G-P0-003.md](implementation-prompts/G-P0-003.md) |
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | P0 | 0 | ENGINEERING | [G-P0-004.md](implementation-prompts/G-P0-004.md) |
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | P0 | 2 | ENGINEERING | [G-P0-005.md](implementation-prompts/G-P0-005.md) |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | P0 | 2 | ENGINEERING | [G-P0-006.md](implementation-prompts/G-P0-006.md) |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | P0 | 2 | ENGINEERING | [G-P0-007.md](implementation-prompts/G-P0-007.md) |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | P0 | 2 | ENGINEERING | [G-P0-008.md](implementation-prompts/G-P0-008.md) |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | P0 | 2 | HUMAN | [G-P0-009.md](implementation-prompts/G-P0-009.md) |
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | P0 | 3 | EXTERNAL | [G-P0-010.md](implementation-prompts/G-P0-010.md) |
| G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate | P0 | 1 | HUMAN | [G-P0-011.md](implementation-prompts/G-P0-011.md) |
| G-P0-012 — Key Vault audit logging absent on all 21 vaults | P0 | 1 | OPERATOR | [G-P0-012.md](implementation-prompts/G-P0-012.md) |
| G-P0-013 — Leaked ops token still live under three unrotated key names | P0 | 1 | OPERATOR | [G-P0-013.md](implementation-prompts/G-P0-013.md) |
| G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | P0 | 0 | HUMAN | [G-P0-014.md](implementation-prompts/G-P0-014.md) |
| G-P0-015 — Committed private keys and credential material remain compromised in pushed history | P0 | 1 | HUMAN | [G-P0-015.md](implementation-prompts/G-P0-015.md) |
| G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work | P0 | 0 | ENGINEERING | [G-P0-016.md](implementation-prompts/G-P0-016.md) |
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | P0 | 0 | HUMAN | [G-P0-017.md](implementation-prompts/G-P0-017.md) |
| G-P0-018 — Self-generated authority artifacts assert third-party issuance | P0 | 0 | HUMAN | [G-P0-018.md](implementation-prompts/G-P0-018.md) |
| G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted | P0 | 1 | ENGINEERING | [G-P0-020.md](implementation-prompts/G-P0-020.md) |
| G-P0-021 — Agents assert governance and verification they cannot support | P0 | 5 | ENGINEERING | [G-P0-021.md](implementation-prompts/G-P0-021.md) |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | P0 | 5 | HUMAN | [G-P0-022.md](implementation-prompts/G-P0-022.md) |
| G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers | P1 | 2 | ENGINEERING | [G-P1-001.md](implementation-prompts/G-P1-001.md) |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | P1 | 4 | OPERATOR | [G-P1-002.md](implementation-prompts/G-P1-002.md) |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | P1 | 4 | HUMAN | [G-P1-003.md](implementation-prompts/G-P1-003.md) |
| G-P1-004 — Runbook registration does not imply an executable handler | P1 | 5 | ENGINEERING | [G-P1-004.md](implementation-prompts/G-P1-004.md) |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | P1 | 5 | HUMAN | [G-P1-005.md](implementation-prompts/G-P1-005.md) |
| G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | P1 | 4 | ENGINEERING | [G-P1-006.md](implementation-prompts/G-P1-006.md) |
| G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | P1 | 4 | ENGINEERING | [G-P1-007.md](implementation-prompts/G-P1-007.md) |
| G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | P1 | 3 | ENGINEERING | [G-P1-008.md](implementation-prompts/G-P1-008.md) |
| G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows | P1 | 4 | ENGINEERING | [G-P1-009.md](implementation-prompts/G-P1-009.md) |
| G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired | P1 | 3 | OPERATOR | [G-P1-010.md](implementation-prompts/G-P1-010.md) |
| G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI | P1 | 4 | ENGINEERING | [G-P1-011.md](implementation-prompts/G-P1-011.md) |
| G-P1-012 — Duplicate component identities across the tree (8 name-collision groups) | P1 | 4 | ENGINEERING | [G-P1-012.md](implementation-prompts/G-P1-012.md) |
| G-P1-013 — Three services have zero implementation behind live public hostnames | P1 | 3 | HUMAN | [G-P1-013.md](implementation-prompts/G-P1-013.md) |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | P1 | 4 | ENGINEERING | [G-P1-014.md](implementation-prompts/G-P1-014.md) |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | P1 | 6 | ENGINEERING | [G-P1-015.md](implementation-prompts/G-P1-015.md) |
| G-P1-016 — Six unremediated forced-acknowledgement scripts remain | P1 | 0 | HUMAN | [G-P1-016.md](implementation-prompts/G-P1-016.md) |
| G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity | P1 | 1 | OPERATOR | [G-P1-017.md](implementation-prompts/G-P1-017.md) |
| G-P2-001 — 17 families have no owning component directory | P2 | 3 | ENGINEERING | [G-P2-001.md](implementation-prompts/G-P2-001.md) |
| G-P2-002 — Three components carry a build manifest with no source (was 52; the rest was packaging) | P2 | 3 | ENGINEERING | [G-P2-002.md](implementation-prompts/G-P2-002.md) |
| G-P2-003 — Only 94 of 730 components carry a README | P2 | 4 | ENGINEERING | [G-P2-003.md](implementation-prompts/G-P2-003.md) |
| G-P2-004 — GodMode bypass counting still inflates completion in 70 orchestrators | P2 | 5 | ENGINEERING | [G-P2-004.md](implementation-prompts/G-P2-004.md) |
| G-P2-005 — Common.Fabric sources are not valid UTF-8, and several files carry corrupted line endings | P2 | 5 | ENGINEERING | [G-P2-005.md](implementation-prompts/G-P2-005.md) |
| G-P2-006 — PayShap is limited to ZAR 3,000 per transaction and per day | P2 | 3 | ENGINEERING | [G-P2-006.md](implementation-prompts/G-P2-006.md) |
| G-P2-007 — Agent tool grants and hub visibility can widen without a corresponding gate change | P2 | 5 | ENGINEERING | [G-P2-007.md](implementation-prompts/G-P2-007.md) |
| G-P2-008 — Continuous drift detection (architecture, security, data, operations) does not exist | P2 | 6 | ENGINEERING | [G-P2-008.md](implementation-prompts/G-P2-008.md) |
| G-P2-009 — Oracle price integrity and bridge finality are asserted, not independently proven | P2 | 3 | ENGINEERING | [G-P2-009.md](implementation-prompts/G-P2-009.md) |
| G-P2-010 — CRM is an independent data island with only a narrow push linkage | P2 | 4 | ENGINEERING | [G-P2-010.md](implementation-prompts/G-P2-010.md) |
