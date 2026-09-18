# 01 — OMEGA EXECUTIVE SUMMARY

KORE NATION / KORENET / L.I.F.E. — complete brownfield application, family, tier and deployment gap assessment

**Generated:** 2026-09-07T01:58:39Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Verdict

**System tier: 0 — TIER 0 DISCOVERY.**

The system tier is the **weakest family**, not an average. Averaging would hide the exact failures
that matter, which is the specific thing this assessment was asked not to do. The distribution
behind that single number is:

| Tier | Families | Comment |
|---|---|---|
| 0 TIER 0 DISCOVERY | 30 | includes all 17 families with no owning component |
| 1 TIER 1 FOUNDATION | 36 |  |
| 2 TIER 2 CORE | 18 |  |
| 3 TIER 3 INTEGRATED | 16 |  |

So the honest reading is not "the system is at DISCOVERY". It is: **a real, substantially built
platform contains 30 families that have not cleared FOUNDATION, and the
system can only be as strong as those.**

**OMEGA FINAL is not achievable today.** 21 P0 and 17 P1 gaps are open.
By the stated acceptance criteria a single unresolved P0 is disqualifying.

The most important finding is not any individual defect. It is that **the estate's reporting
surface has repeatedly asserted outcomes it did not have evidence for** — fabricated health
responses on 50 workloads, self-asserted reconciliation flags, fabricated proof artifacts,
fabricated write endpoints, and self-generated licences attributed to third parties. Substantial
remediation has already landed against this class. The remaining exposure is that the *reporting*
of remediation is itself the thing most likely to be overstated, which is why every claim in this
assessment carries its evidence.

## What is genuinely strong

This is a large, real system. It is not a shell.

- **726 first-party components** discovered across 83 of 100 families, with
  100 carrying source, tests, a deployment artifact and a CI
  reference simultaneously.
- **Fail-closed engineering is the house style where it has been applied.** The custody guard,
  the bank-acknowledgement guard, the sovereign-override gate, the FNB edge 503, the Investec
  readiness 503 and the Standard Bank rail gates all refuse rather than fabricate. These are
  correct and should be the template for everything else.
- **The governance gate chain is real.** PNR preflight, an RS256 approval envelope bound to a
  parameter hash and a single-use nonce, an exact confirmation phrase, and a kill switch. It has
  been observed rejecting correctly.
- **Several severe defects have already been closed**, and this assessment verified the closures
  rather than assuming them — for example the Genesis S13/S14/S15 executors now inject
  `IGenesisLedgerEvidence` and emit honest markers such as `not_applicable_one_directional_mirror`
  instead of hardcoded `true` (verified 2026-09-07).

## Structural measurements

| Measure | Value |
|---|---|
| Components discovered | 726 |
| Deployable (deployment artifact exists) | 585 (81%) |
| Referenced in a CI workflow | 425 (59%) |
| Carrying any test evidence | 203 (28%) |
| Carrying a README | 94 (13%) |
| Duplicate name groups | 8 |
| Packaging (chart / manifest directories) | 60 |
| Build manifest but no source (UNKNOWN) | 3 |
| Families with no owning component | 17 of 100 |
| Open gaps | 51 (P0 21, P1 17, P2 10, P3 2, P4 1) |
| Closed gaps retained for audit | 1 |

No family is absent. The 17 families with no owning component all have source-code references —
UETR alone appears in 4,047 source files. They are **un-owned, not missing**, which is a different
and more tractable problem.

## Family register

| Family | Current tier | Target | Gap to OmegaFinal | P0 | P1 | P2 | P3 | Parallelizable | Blocked by | Critical dependency | Implementation status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F01 KORE NATION CORE | 2 CORE | 14 OMEGA FINAL | 12 | 0 | 1 | 0 | 0 | YES | G-P0-007 | G-P1-008 | IN PROGRESS |
| F02 KORENET | 2 CORE | 14 OMEGA FINAL | 12 | 2 | 4 | 3 | 0 | PARTIAL (waves 0-5) | G-P0-003, G-P1-003 | G-P0-001 | BLOCKED |
| F03 KORECHAIN | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 1 | YES | - | G-P3-002 | STRUCTURAL WORK ONLY |
| F04 KOREID | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F05 KOREVAULT | 2 CORE | 14 OMEGA FINAL | 12 | 1 | 1 | 0 | 0 | YES | G-P0-007, G-P0-009 | G-P0-008 | BLOCKED |
| F06 KOREROUTER | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F07 KOREORACLE | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 1 | 0 | YES | - | G-P2-009 | STRUCTURAL WORK ONLY |
| F08 KOREPULSE | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F09 KOREVALUES | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F10 KOREPAY | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 0 | 0 | YES | - | G-P0-016 | BLOCKED |
| F11 KOREAUTH | 2 CORE | 14 OMEGA FINAL | 12 | 2 | 1 | 0 | 0 | YES | G-P0-012 | G-P0-001 | BLOCKED |
| F12 KOREGOVERNANCE | 2 CORE | 14 OMEGA FINAL | 12 | 2 | 1 | 1 | 0 | YES | - | G-P0-021 | BLOCKED |
| F13 KORECOMPLIANCE | 2 CORE | 14 OMEGA FINAL | 12 | 2 | 1 | 0 | 0 | PARTIAL (waves 0-1) | - | G-P0-012 | BLOCKED |
| F14 KORESTANDARDS | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F15 KOREPOLICY | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F16 KOREREPOSITORY | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F17 KOREDEPOSITORY | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F18 KOREORCHESTRATOR | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 1 | 0 | YES | - | G-P2-004 | STRUCTURAL WORK ONLY |
| F19 KOREAI | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F20 SENTINEL | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 1 | 0 | 0 | PARTIAL (waves 1-5) | - | G-P0-020 | BLOCKED |
| F21 KRPT | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 0 | 0 | YES | - | G-P0-020 | BLOCKED |
| F22 DQS | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F23 IFICH | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F24 AFRA | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F25 ACB | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F26 S.A.T.O.S.H.I. | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F27 GRU | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F28 KOREUP | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F29 GETBACK | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F30 KORE TAXI | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F31 UBI | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F32 MEDICAL | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F33 EDUCATION | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F34 PASSPORT | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F35 DIPLOMATIC | 2 CORE | 14 OMEGA FINAL | 12 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F36 TREATY | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F37 DEBT | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 1 | 0 | 0 | YES | G-P0-003 | G-P1-013 | IN PROGRESS |
| F38 TREASURY | 2 CORE | 14 OMEGA FINAL | 12 | 2 | 0 | 0 | 0 | YES | G-P0-007 | G-P0-006 | BLOCKED |
| F39 MONETARY LAYER | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 0 | 0 | 0 | YES | G-P0-007 | G-P0-008 | BLOCKED |
| F40 LEGACY-MONETARY TRANSITION | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F41 TOKENIZATION | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F42 MINTING | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F43 BURN / RETIREMENT | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F44 LIQUIDITY | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F45 PRIVATE MARKETS | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F46 PUBLIC MARKETS | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F47 TRADING PAIRS | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F48 SWAPPING | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F49 ARBITRAGE | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F50 ORACLES | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 1 | 0 | YES | - | G-P2-009 | STRUCTURAL WORK ONLY |
| F51 CROSS-CHAIN BRIDGES | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 1 | 0 | YES | - | G-P2-009 | STRUCTURAL WORK ONLY |
| F52 BLOCK07 | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 1 | 0 | 0 | YES | G-P0-007 | G-P1-008 | IN PROGRESS |
| F53 LEDGER HYDRATION | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F54 LEDGER MERGE | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F55 LEDGER SYNCHRONIZATION | 2 CORE | 14 OMEGA FINAL | 12 | 1 | 2 | 0 | 0 | PARTIAL (waves 2-3) | G-P0-003, G-P0-007 | G-P0-009 | BLOCKED |
| F56 RAILSYNC | 2 CORE | 14 OMEGA FINAL | 12 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F57 UETR | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F58 UV VERIFICATION | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 0 | 0 | YES | - | G-P0-016 | BLOCKED |
| F59 BANK INTEGRATION | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 4 | 0 | 0 | 0 | PARTIAL (waves 0-3) | G-P0-003 | G-P0-001 | BLOCKED |
| F60 PAYMENT RAILS | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 2 | 1 | 1 | 0 | PARTIAL (waves 0-3) | G-P0-003, G-P0-009 | G-P0-004 | BLOCKED |
| F61 ISO 20022 | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F62 SWIFT CONNECTIVITY | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F63 CLEARING | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 1 | 0 | YES | - | G-P2-006 | STRUCTURAL WORK ONLY |
| F64 SETTLEMENT | 2 CORE | 14 OMEGA FINAL | 12 | 4 | 4 | 0 | 0 | PARTIAL (waves 0-6) | G-P0-003, G-P0-009 | G-P0-004 | BLOCKED |
| F65 RECONCILIATION | 2 CORE | 14 OMEGA FINAL | 12 | 4 | 2 | 0 | 0 | PARTIAL (waves 2-6) | G-P0-007, G-P0-009 | G-P0-005 | BLOCKED |
| F66 RESERVE MANAGEMENT | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 0 | 0 | 0 | YES | G-P0-007 | G-P0-006 | BLOCKED |
| F67 COLLATERAL | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F68 ASSET REGISTRY | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 1 | 0 | YES | G-P0-009 | G-P2-001 | UNOWNED — capability embedded elsewhere |
| F69 SSI / VERIFIABLE CREDENTIALS | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F70 SECURITY | 2 CORE | 14 OMEGA FINAL | 12 | 7 | 1 | 1 | 0 | PARTIAL (waves 0-6) | G-P0-011, G-P0-012, G-P1-011 | G-P0-001 | BLOCKED |
| F71 IDENTITY SECURITY | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F72 KEY MANAGEMENT | 2 CORE | 14 OMEGA FINAL | 12 | 5 | 2 | 0 | 0 | PARTIAL (waves 1-3) | G-P0-011, G-P0-012 | G-P0-002 | BLOCKED |
| F73 HSM | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 1 | 1 | 0 | PARTIAL (waves 1-3) | G-P0-009, G-P0-011 | G-P0-011 | UNOWNED — capability embedded elsewhere |
| F74 POST-QUANTUM SECURITY | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F75 ZERO TRUST | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 1 | 0 | PARTIAL (waves 1-3) | G-P0-009 | G-P0-011 | UNOWNED — capability embedded elsewhere |
| F76 OBSERVABILITY | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 2 | 1 | 0 | PARTIAL (waves 0-6) | G-P1-003, G-P1-006, G-P1-011 | G-P0-003 | BLOCKED |
| F77 SRE | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 1 | 1 | 1 | PARTIAL (waves 0-6) | G-P1-011 | G-P0-003 | BLOCKED |
| F78 DISASTER RECOVERY | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 1 | 0 | 0 | YES | - | G-P1-014 | IN PROGRESS |
| F79 AI GOVERNANCE | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 0 | 1 | 0 | YES | G-P0-021 | G-P0-021 | BLOCKED |
| F80 B.R.Y.A.N. | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F81 L.A.U.R.A. | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F82 L.I.F.E. | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F83 CIVILIZATION SERVICES | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 1 | 0 | 0 | YES | G-P0-003 | G-P1-013 | IN PROGRESS |
| F84 GOVERNMENT / SOVEREIGN SERVICES | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F85 INTERNATIONAL RELATIONS | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 0 | 0 | 0 | 0 | YES | - | - | STRUCTURAL WORK ONLY |
| F86 BANKING PARTNERS | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 0 | 0 | YES | - | G-P0-010 | BLOCKED |
| F87 CENTRAL-BANK INTERFACES | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 0 | 0 | 0 | YES | - | G-P0-018 | BLOCKED |
| F88 INSTITUTIONAL PARTNERS | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 0 | 0 | 0 | YES | - | G-P0-014 | BLOCKED |
| F89 DEVELOPER PLATFORM | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 4 | 2 | 1 | PARTIAL (waves 4-6) | G-P0-003, G-P0-017, G-P1-003 | G-P1-003 | IN PROGRESS |
| F90 API / SDK | 2 CORE | 14 OMEGA FINAL | 12 | 1 | 0 | 0 | 0 | YES | - | G-P0-001 | BLOCKED |
| F91 DATA PLATFORM | 2 CORE | 14 OMEGA FINAL | 12 | 5 | 2 | 2 | 0 | PARTIAL (waves 2-6) | G-P0-007, G-P0-009, G-P1-011 | G-P0-005 | BLOCKED |
| F92 EVENT PLATFORM | 2 CORE | 14 OMEGA FINAL | 12 | 1 | 1 | 0 | 0 | PARTIAL (waves 0-6) | G-P0-003, G-P0-009 | G-P0-004 | BLOCKED |
| F93 WORKFLOW PLATFORM | 3 INTEGRATED | 14 OMEGA FINAL | 11 | 0 | 1 | 0 | 0 | YES | - | G-P1-004 | IN PROGRESS |
| F94 ADMINISTRATION | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 2 | 0 | 1 | 0 | PARTIAL (waves 0-4) | G-P0-009 | G-P0-014 | BLOCKED |
| F95 REPORTING | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 3 | 1 | 0 | 0 | PARTIAL (waves 0-5) | G-P0-009 | G-P0-012 | BLOCKED |
| F96 LEGAL / CONTRACT MANAGEMENT | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 2 | 0 | 0 | 0 | YES | - | G-P0-017 | BLOCKED |
| F97 LICENSING / AUTHORITY REGISTRY | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 1 | 0 | PARTIAL (waves 0-3) | G-P0-009 | G-P0-018 | UNOWNED — capability embedded elsewhere |
| F98 RISK MANAGEMENT | 0 DISCOVERY | 14 OMEGA FINAL | 14 | 1 | 0 | 0 | 0 | YES | - | G-P0-020 | BLOCKED |
| F99 AML / CFT / SANCTIONS | 1 FOUNDATION | 14 OMEGA FINAL | 13 | 1 | 0 | 0 | 0 | YES | - | G-P0-018 | BLOCKED |
| F100 PROGRAMME GOVERNANCE | 2 CORE | 14 OMEGA FINAL | 12 | 3 | 5 | 1 | 1 | PARTIAL (waves 1-6) | G-P0-003, G-P0-017, G-P0-021, G-P1-006 | G-P0-013 | BLOCKED |

## TOP 10 BLOCKERS

1. **G-P0-001** — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces
2. **G-P0-002** — Production JWT signing secret carried as plaintext env on live workloads
3. **G-P0-003** — 50 live workloads serve a fabricated HTTP 200 health response on every path
4. **G-P0-004** — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days
5. **G-P0-005** — settlement.payment and settlement.bank_ack have no producer — zero rows ever written
6. **G-P0-006** — nostro_accounts balances are seeded placeholders presented as reconciled
7. **G-P0-007** — The bank-statement store exists and is well modelled, but no bank channel has ever fed it
8. **G-P0-008** — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree
9. **G-P0-009** — Payment/settlement state has no single source of truth (6+ divergent stores)
10. **G-P0-010** — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned

## TOP 10 QUICK WINS

Low-complexity items that measurably move the assessment.

1. **G-P0-010** (P0, EXTERNAL) — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned
2. **G-P0-012** (P0, OPERATOR) — Key Vault audit logging absent on all 21 vaults
3. **G-P0-013** (P0, OPERATOR) — Leaked ops token still live under three unrotated key names
4. **G-P0-018** (P0, HUMAN) — Self-generated authority artifacts assert third-party issuance
5. **G-P0-020** (P0, ENGINEERING) — KRPT trigger registry is empty in production — zero triggers active
6. **G-P0-022** (P0, HUMAN) — Governance records that agents are instructed to read are untracked in git
7. **G-P1-016** (P1, HUMAN) — Six unremediated forced-acknowledgement scripts remain
8. **G-P2-002** (P2, ENGINEERING) — Three components carry a build manifest with no source (was 52; the rest was packaging)
9. **G-P2-006** (P2, ENGINEERING) — PayShap is limited to ZAR 3,000 per transaction and per day
10. **G-P3-002** (P3, OPERATOR) — Stranded capacity-bound workloads and stale image tags recur

## TOP 10 ARCHITECTURAL RISKS

1. Two conflicting deployment control planes (ArgoCD umbrella vs ~103 stray Helm releases) manage the same services — G-P1-003.
2. The ArgoCD `targetRevision` is a pinned commit, so merged chart fixes do not deploy — G-P1-003.
3. Ingress hostname ownership resolves to the oldest claimant, silently — G-P1-006.
4. A wildcard `*.korenet.cloud` ingress answers undefined hosts with a healthy document — G-P1-006.
5. Payment state is fragmented across six divergent stores with no canonical owner — G-P0-009.
6. 17 substantial capabilities have no owning component — G-P2-001.
7. 8 duplicate component-name groups create ambiguous ownership — G-P1-012.
8. `korenet-api` is a single point of failure hosting PNR, fleet governance and most financial controllers.
9. The runbook executor's registry is hardcoded, so every new runbook costs an image rebuild — G-P1-004.
10. Common.Fabric sources are not valid UTF-8, so any bulk transform risks silent corruption — G-P2-005.

## TOP 10 SECURITY RISKS

1. Production JWT signing secret in plaintext pod specs — G-P0-002.
2. 79 controllers with class-level `[AllowAnonymous]`, including bank and ledger surfaces — G-P0-001.
3. Tenant credential packs downloaded 74 times by 73 external IPs — G-P0-014.
4. Leaked ops token still live under three unrotated key names — G-P0-013.
5. No reachable issuing CA: certificates cannot be issued or revoked — G-P0-011.
6. No Key Vault audit logging on any of 21 vaults — G-P0-012.
7. Private keys in pushed git history, unrotated — G-P0-015.
8. A shared authentication identity holds Key Vault write at vault scope — G-P1-017.
9. `.b64` wrapping bypasses every key-material ignore pattern — G-P0-015.
10. `korenet-client-mtls` is a cross-namespace trust bundle: one certificate reaches 39 ingresses — G-P0-011.

## TOP 10 FINANCIAL RISKS

1. Nostro balances are seeded placeholders flagged as reconciled — G-P0-006.
2. No statement table exists, so nothing has ever been reconciled against a bank — G-P0-007.
3. Internal vault balances of USD 3.77 quadrillion sit alongside bank state — G-P0-008.
4. `settlement.payment` and `settlement.bank_ack` have never been written — G-P0-005.
5. Inbound JP Morgan callbacks are acknowledged and discarded — G-P0-004.
6. Vault reservation is absent from the direct ISO 20022 dispatch paths — G-P1-001.
7. Only one bank rail (Standard Bank H2H) has genuine credentials — G-P0-010.
8. Fabricated write endpoints assert payment, card issuance and trade execution — G-P0-016.
9. Financial CronJobs double-fire across namespaces, and one reports success unconditionally — G-P1-002.
10. Roughly 433 fabricated proof artifacts name real people, banks and account numbers — G-P0-017.

## TOP 10 DATA RISKS

1. 40 percent of payment UETRs exist in exactly one of four stores — G-P0-009.
2. `is_reconciled` is self-asserted everywhere — G-P0-006, G-P0-007.
3. Nostro account numbers duplicate 7-9 times, each carrying the full balance, so sums double-count — G-P0-006.
4. `ledger_fabric.py` holds money in an in-memory dict using floats — G-P0-009.
5. CRM is an independent database with one narrow push linkage — G-P2-010.
6. No exercised restore for any critical store — G-P1-014.
7. No event replay proof on the settlement path — G-P1-015.
8. Fabricated BICs reached the authoritative `ops.bank_profile` table (now corrected) — G-P0-019.
9. Microsoft Fabric has a lakehouse but zero pipelines — G-P1-009.
10. Common.Fabric source encoding corruption risks silent data loss during any bulk edit — G-P2-005.

## TOP 10 EXTERNAL DEPENDENCIES

1. **First National Bank (FNB)** (BANK) — EXTERNAL_APPROVAL_REQUIRED. ISO 20022 payment origination + camt inbound.
2. **Capitec Bank** (BANK) — EXTERNAL_APPROVAL_REQUIRED. H2H pain.001 origination.
3. **Standard Bank (H2H)** (BANK) — CONNECTED_TEST. Host-to-host ISO 20022 / on-us book transfer.
4. **Standard Bank (Open Banking production)** (BANK) — NOT_IMPLEMENTED. Open Banking API.
5. **Investec** (BANK) — EXTERNAL_APPROVAL_REQUIRED. Open Banking payments.
6. **JP Morgan** (BANK) — FAILED. Inbound payment/settlement callbacks.
7. **SWIFT** (NETWORK) — UNKNOWN. MT / MX message exchange.
8. **Clearstream / Euroclear / DTC** (CSD) — NOT_IMPLEMENTED. External custody registration of instruments.
9. **Visa / Mastercard / Amex / UnionPay / Discover** (SCHEME) — NOT_IMPLEMENTED. Card issuing licence.
10. **Azure Managed HSM** (INFRASTRUCTURE) — FAILED. Non-exportable root key custody.

## TOP 10 ITEMS PREVENTING OMEGA FINAL

1. 21 open P0 gaps. Any one is disqualifying.
2. No reconciliation is possible: there is no statement store — G-P0-007.
3. No single source of truth for payment state — G-P0-009.
4. Uncontrolled authorization surface on 79 controllers — G-P0-001.
5. Production signing secret readable from pod specs — G-P0-002.
6. Health and SLA signals are fabricated on 50 workloads — G-P0-003.
7. Certificates cannot be issued or revoked — G-P0-011.
8. Secret access is unauditable — G-P0-012.
9. Disaster recovery has never been exercised — G-P1-014.
10. Agents assert governance they cannot support, corrupting the human decision input — G-P0-021.

## What this assessment did not do

- It did not verify runtime behaviour. Where a runtime fact is cited it is a previously recorded
  measurement, labelled as such with its date.
- It did not execute any runbook, arm any gate, or touch any financial state.
- It did not convert UNKNOWN into COMPLETE, CONFIGURED into CONNECTED, or CONNECTED into VERIFIED.
- It did not downgrade a gap to improve a score. The scoring model is published in
  `07_FAMILY_MATURITY_MATRIX.md` so the arithmetic can be checked.
