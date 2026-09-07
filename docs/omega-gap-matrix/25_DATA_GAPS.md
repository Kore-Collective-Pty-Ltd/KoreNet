# 25 — DATA GAPS

Stores, quality, lineage, residency and the data platform

**Generated:** 2026-09-07T01:11:40Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Store inventory and standing

| Store | Rows | Standing |
|---|---|---|
| `public.settlement_transactions` | 1,084 | Populated, not canonical |
| `public.transactions` | 851 | Populated, proposed canonical |
| `ledger_finality.transactions` | 844 | Populated, PascalCase, minor-units bigint |
| `public.rail_sync_ledger` | 507 | Populated |
| `public.transaction_legs` | 491 | Populated |
| `payments_sa.transactions` | 234 | Populated |
| `settlement.payment` | **0** | Correct schema, no producer |
| `settlement.bank_ack` | **0** | Correct schema, no producer |
| `public."Transactions"` | **0** | The EF entity is **not** the live writer, contrary to what the code implies |
| `genesis_core.genesis_runs` | **0** | Never invoked |
| `readiness_core.readiness_runs` | 230,996 | Runs constantly |
| `public.nostro_accounts` | 408 | 374 placeholder account numbers |
| `public."Vaults"` | — | ~USD 3.77 quadrillion internal |
| Bank statements | **table does not exist** | The root data gap |
| `korenet_crm` | separate database | One narrow push linkage |

## Convergence measurement

1,184 distinct UETRs across the four populated transaction stores. **145 (12%)** appear in all
four. **470 (40%)** appear in exactly one. No store is complete: settlement 957, core 850,
finality 717, SA 233.

A read-only convergence reporter exists and correctly treats CRM projection as shadow-mode. It
remains a reporter: there is no write-back and no canonical enforcement.

## Data quality defects

| Defect | Detail |
|---|---|
| Self-asserted reconciliation | `is_reconciled` set at insert, microseconds after `created_at`, on 396 of 408 nostro rows |
| Balance-encoding identifiers | `WF-SPV-40B-USD-001` encodes its own balance; real account numbers are numeric |
| Duplicate rows carrying full balances | Account numbers repeat 7-9 times, so any `SUM` double-counts heavily |
| Category error in a data field | `jurisdiction = OFAC` — a sanctions authority, not a jurisdiction |
| Fabricated identifiers reaching authoritative tables | The ABOR BIC family reached `ops.bank_profile`; corrected, with zero residual |
| Float money in a live path | `ledger_fabric.py` holds money in an in-memory dict using `float` |
| Non-UTF-8 source | `Common.Fabric` C# files contain bare non-UTF-8 bytes; a naive round-trip silently corrupts them |

## Lineage and platform

Microsoft Fabric substrate is provisioned — capacity `korenetfabric01` (F2, South Africa North),
workspace `KoreNet`, lakehouse `KoreNetLakehouse` with a successful SQL endpoint, and all six
OneLake domains. **Zero pipelines, warehouses, dataflows or dashboards exist.** Substrate is no
longer the blocker; onboarding is.

Note for anyone re-checking this: a Premium-Per-User capacity does **not** carry Fabric
workloads, which is why an earlier enumeration correctly returned zeros everywhere. That was
affirmative evidence of absence, not a permission failure — the identity was Admin and every call
returned 200.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-019 — Fabricated ABOR BIC family contaminated authoritative bank-profile tables | **P0** | CLOSED | 0 | REUSE | ENGINEERING |
| G-P0-012 — Key Vault audit logging absent on all 21 vaults | **P0** | OPEN | 1 | CREATE | OPERATOR |
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | **P0** | PARTIAL | 2 | EXTEND | ENGINEERING |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | **P0** | PARTIAL | 2 | REFACTOR | HUMAN |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | **P0** | OPEN | 5 | REPAIR | HUMAN |
| G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | **P1** | PARTIAL | 3 | EXTEND | ENGINEERING |
| G-P1-013 — Three services have zero implementation behind live public hostnames | **P1** | OPEN | 3 | DEPRECATE | HUMAN |
| G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows | **P1** | PARTIAL | 4 | EXTEND | ENGINEERING |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | OPEN | 4 | CREATE | ENGINEERING |
| G-P2-001 — 17 families have no owning component directory | **P2** | OPEN | 3 | REFACTOR | ENGINEERING |
| G-P2-010 — CRM is an independent data island with only a narrow push linkage | **P2** | OPEN | 4 | INTEGRATE | ENGINEERING |
| G-P2-008 — Continuous drift detection (architecture, security, data, operations) does not exist | **P2** | OPEN | 6 | CREATE | ENGINEERING |
| G-P4-001 — Fabric capacity billed hourly should be paused between uses | **P4** | OPEN | 6 | REUSE | OPERATOR |

## Detail

### G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F95 REPORTING, F13 KORECOMPLIANCE, F96 LEGAL / CONTRACT MANAGEMENT, F64 SETTLEMENT |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** 12 bank-issued proof-of-payment files, 421 blackscreen proof-of-reserves/funds files and 3 balance screenshots name real individuals, banks and account numbers with amounts into the trillions. The generator black_screen_capture_service.py computed balances as amount*10/9/2/3 with hardcoded VERIFIED/CLEARED; it is now fail-closed. A fail-closed custody guard covers 56 of 61 generators.

**Evidence.**

- black_screen_capture_service.py — now raises FabricationProhibitedError (verified present 2026-09-05)
- services/shared/custody_registration_guard.py, services/shared/bank_acknowledgement_guard.py
- tests/test_no_fabricated_bank_acknowledgements.py — repo-wide regression, baseline only shrinks

**Impact.** The artifacts are evidence of a control failure and must be preserved as such, never distributed. Six unremediated acknowledgement scripts remain (all currently uncompilable).

**Remediation risk.** Deleting artifacts destroys audit evidence. Quarantine, do not purge.

**Done when.**

- Zero ungated proof emitters (custody + acknowledgement guards)
- Artifacts quarantined under legal review, distribution blocked
- Six remaining unremediated scripts resolved by owner decision

### G-P0-019 — Fabricated ABOR BIC family contaminated authoritative bank-profile tables

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F59 BANK INTEGRATION, F62 SWIFT CONNECTIVITY, F91 DATA PLATFORM |
| Brownfield mode | REUSE |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 14 OMEGA FINAL |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** ~70 BIC tokens containing 'ABOR' were fabricated; 94 live database rows across 6 columns were corrected against verified genuine BICs, with each update bound to both the bad BIC and the expected bank name. A post-scan of all 61 BIC/SWIFT columns returned no residual.

**Evidence.**

- Recorded finding: fabricated-abor-bic-family (2026-09-05)
- Common.Fabric/SettlementTruth/GlobalUetrSyncService.cs — source of truth for AE bank BICs
- Tools/seed_nostro_and_payments.py — root cause of the seeded rows

**Impact.** Closed. Retained because it also fixed a silent last-wins dictionary-key collision that made Barclays Africa, Barclays UK, Standard Chartered HK and ABSA unreachable in routing.

**Remediation risk.** None outstanding. Historical payment artifacts deliberately left unmodified — rewriting them would falsify evidence.

**Done when.**

- Substring test for 'ABOR' across all BIC columns returns zero

### G-P0-012 — Key Vault audit logging absent on all 21 vaults

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F95 REPORTING, F13 KORECOMPLIANCE |
| Brownfield mode | CREATE |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** az monitor diagnostic-settings list returns [] for all 21 Key Vaults in the subscription, including koreconfigsa (746 secrets, bank credentials) and the six per-bank edge vaults. 55 Log Analytics workspaces exist; nothing was ever wired to them.

**Evidence.**

- Recorded finding: keyvault-audit-logging-absent (measured 2026-08-02)

**Impact.** The question 'which principal read this bank credential, and when' cannot be answered. Data-plane secret reads are not in the Activity Log. This blocks any evidence-based decision to narrow a vault role assignment and contradicts the estate's own auditability doctrine.

**Remediation risk.** Log ingestion cost across 21 vaults should be sized before enabling.

**Done when.**

- AuditEvent diagnostic setting present on every vault, declared as IaC in-repo
- A test secret read appears in the workspace

### G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F64 SETTLEMENT, F65 RECONCILIATION, F91 DATA PLATFORM |
| Brownfield mode | EXTEND |
| Wave | 2 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Both tables exist with DbSets on FabricDbContext and hold 0 rows. The FNB ack store was moved to the ledger; the Standard Bank twin remains an in-memory ConcurrentDictionary.

**Evidence.**

- Recorded finding: settlement-payment-tables-empty-no-producer (verified live 2026-09-04)
- FnbIso20022LedgerAckStore (writes settlement.payment + bank_ack)
- StandardBankIso20022AckStore — still ConcurrentDictionary

**Impact.** Acknowledgements do not survive a pod restart and are invisible outside KoreNet.API. The reconciler reporting scanned:0 is correct behaviour against an empty table, not a bug.

**Remediation risk.** Ack rows for unknown UETRs must create a payment row in ACK_RECEIVED_UNMATCHED rather than being discarded; discarding an ack is worse than the current gap.

**Done when.**

- Standard Bank ack persisted to settlement.bank_ack with an FK-valid payment row
- Ack survives pod restart and is queryable via the reconciler
- Unmatched ack produces ACK_RECEIVED_UNMATCHED, never a silent drop

### G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F66 RESERVE MANAGEMENT, F38 TREASURY, F65 RECONCILIATION, F91 DATA PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 2 |
| Blocked by | G-P0-007 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Of 408 nostro rows, 374 carry placeholder account numbers that encode their own balance (WF-SPV-40B-USD-001): 270 hyphenated labels and 104 that embed a magnitude. Only 34 rows carry a bank-shaped all-digit account number. is_reconciled=true on ALL 408 rows, including those 34 - not 396 as previously recorded - while settlement.inward_statement_entries, the table that would justify the flag, holds zero rows. The 408 rows share only 148 distinct account numbers, up to 9 copies each, every copy carrying the full balance: summing current_balance returns 5,415,425,507,000 against 1,683,825,507,000 once duplicate account_number+currency pairs are collapsed, an inflation of 3.22x before considering that the sum spans 12 currencies as though they were one unit. current_balance is double precision, so the figure is a float regardless.

**Evidence.**

- Recorded finding: nostro-balances-are-seeded-placeholders (verified live 2026-09-05, korenet_fabric)
- Tools/seed_nostro_and_payments.py — the seeding source
- config/accounts/_bank_accounts_*.yaml — 6 files carry `treasury_stub: confirm account with bank ops` (verified present 2026-09-05)
- Live re-measure 2026-09-07: 408 rows, 408 is_reconciled=true, 148 distinct account_number, max 9 copies of one number, naive/deduped balance ratio 3.22, 12 distinct currencies, current_balance typed double precision

**Impact.** Any dashboard, SITREP or liquidity view summing nostro current_balance reports fiction and overstates by 3.22x from duplicates alone, before the cross-currency addition and the float type. A payment sourced from such a row has no funding.

**Remediation risk.** Correcting the flag will drop reported liquidity to near zero; that is the correct outcome and must be communicated before it surprises a downstream consumer. is_reconciled cannot become derivable until a statement feed exists, so this depends on G-P0-007 rather than standing alone.

**Done when.**

- is_reconciled derivable only from a bank-originated statement line
- Placeholder-format account numbers rejected at write time
- Duplicate account numbers de-duplicated or explicitly modelled so sums cannot double-count
- Balances held as exact decimal rather than double precision
- No total presented across mixed currencies without conversion at a stated rate

### G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F65 RECONCILIATION, F59 BANK INTEGRATION, F91 DATA PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 2 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** The previously recorded claim - that no statement table exists - searched for BankStatements, BankTransactions, StatementLines and bank_statements and missed the tables that are there. settlement.inward_statements and settlement.inward_statement_entries exist across the 41-schema estate and are properly modelled: statement_reference, sequence_number, opening and closing balance with dates, raw_payload_hash and evidence_ref for provenance, and per-entry value_date vs entry_date, credit_debit, is_reversal, account_servicer_reference and uetr. Both hold ZERO rows. The conclusion therefore stands - every is_reconciled flag in the estate is self-asserted, including all 408 nostro rows - but the missing work is a bank feed, not a schema.

**Evidence.**

- Recorded finding: vault-balances-are-not-bank-funds (verified live 2026-09-04)
- korenet_infrastructure/banking_rails/bank_ledger_ingestion.py — ingestion is faithful but has no live source feeding it
- Live re-measure 2026-09-07: information_schema scan across all 41 non-system schemas returns exactly two statement tables, settlement.inward_statements and settlement.inward_statement_entries, both count(*) = 0

**Impact.** Reconciliation is unattainable in practice while the statement store is empty, so no reconciliation flag anywhere in the estate is evidence-backed. The blocker is narrower than recorded: the modelling is done and the remaining work is connecting a real bank channel to it.

**Remediation risk.** Populating the store from anything other than a bank-originated message would recreate the problem it exists to solve. raw_payload_hash and evidence_ref are the columns that make that detectable and must be populated from the received payload, never derived after the fact.

**Done when.**

- Statement lines ingested from a real bank channel with provenance (source, channel, message type)
- raw_payload_hash computed over the received payload, not over a reconstruction of it
- Reconciliation match rate reported against statement lines, not internal rows
- Zero reconciliation flags settable without a matching statement line

### G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F05 KOREVAULT, F38 TREASURY, F39 MONETARY LAYER, F91 DATA PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 2 |
| Blocked by | G-P0-007 |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Confirmed and understated. public."Vaults" holds USD 3,770,646,076,682,050 across 85 USD vaults - the 3.77 quadrillion figure is exact - plus EUR 2.03tn, ZAR 1.6tn and a USDT line of 77.3tn that was not previously recorded. The balance is carried twice and the two copies disagree: "Vaults".Balance is double precision, "VaultBalances".AvailableBalance is numeric, and across the 85 USD vaults that pair on Id and Currency, 16 hold different values, totalling 60,655,376,282 USD with a largest single divergence of 6,037,437,628. That is not float representation error at this magnitude, and it is not the one vault absent from "VaultBalances" - that vault holds zero. A snake_case twin public.vaults (143 rows) exists alongside public."Vaults" (821 rows). In linked_bank_accounts, of ZAR 1,500,567,000,000 linked, ZAR 1,500,000,000,000 - 99.96 percent - sits in the two rows whose linked_by is recorded literally as 'unknown'; every other ZAR row together accounts for 567,000,000. 14 of the 20 rows carry is_reconciled=true while settlement.inward_statement_entries is empty.

**Evidence.**

- Recorded finding: vault-balances-are-not-bank-funds (measured 2026-09-04)
- deliverables/bank-onboarding/2026-08-26/SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826.md §3-§9 — the estate's own document states a subledger must not establish an independent balance and confers no payment authority
- Live re-measure 2026-09-07: "Vaults" 821 rows / vaults 143 rows / "VaultBalances" 820 rows; USD sum 3,770,646,076,682,050 vs 3,770,585,421,305,768 across the two stores; 16 of 85 paired USD vaults disagree; linked_bank_accounts 20 rows, 14 is_reconciled, ZAR 1,500,000,000,000 of 1,500,567,000,000 attributed to linked_by='unknown'

**Impact.** Treating a vault row as spendable converts an internal ledger entry into a real payment instruction. Attribution is one-directional: bank money may be attributed to a vault; a vault row can never become bank money. Because the balance is stored twice and the copies disagree, there is additionally no single answer to what a vault is even asserted to hold.

**Remediation risk.** Any UI or API that currently sums vault balances will change materially. Picking either store as authoritative silently rewrites 16 USD vault balances, so the divergence needs resolving per vault rather than by choosing a side.

**Done when.**

- Vault balance and bank-confirmed balance are separate, non-summable fields everywhere they surface
- No payment path can select a vault-only balance as a funding source
- Subledger constraints from the permission document enforced in code
- One store of record for a vault balance, held as exact decimal rather than double precision
- linked_by carries an accountable identity; 'unknown' rejected at write time

### G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores)

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F64 SETTLEMENT, F65 RECONCILIATION, F91 DATA PLATFORM, F55 LEDGER SYNCHRONIZATION |
| Brownfield mode | REFACTOR |
| Wave | 2 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | VERY_HIGH |
| Closable by | HUMAN |

**Claim.** 1,184 distinct UETRs span settlement_transactions (1084), public.transactions (851), ledger_finality.transactions (844), rail_sync_ledger (507), transaction_legs (491) and payments_sa.transactions (234). Only 145 (12%) appear in all four populated txn stores; 470 (40%) appear in exactly one. A read-only convergence reporter exists; no canonical store is enforced.

**Evidence.**

- Recorded finding: payments-source-of-truth-fragmentation (verified live 2026-07-20)
- korenet_infrastructure/reconciliation/payments_convergence.py — reporter only, no write-back
- korenet_infrastructure/services/ledger_fabric.py — in-memory dict, float money

**Impact.** No store can answer 'what is the state of this payment'. Forty percent of payment records are orphaned in a single store.

**Remediation risk.** Selecting the money record-of-truth is an owner decision, not an engineering one.

**Done when.**

- Named canonical store with every other store projecting into or reconciling against it
- Orphan rate reported and trending to zero
- Drift published to korenet-settlement-errors with correlationId

### G-P0-022 — Governance records that agents are instructed to read are untracked in git

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F95 REPORTING |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** 17 of 25 files in docs/runbooks/registration/ are untracked, including the canonical boundary packet AGENTS.md instructs every agent to read, plus QUORUM_REQUEST_*, ATTESTATION_SIGN_REQUEST_* and WITNESS_DECISION_LOG_*.

**Evidence.**

- Recorded finding: active-governance-model, section 2026-08-01
- AGENTS.md — references docs/runbooks/registration/korenet_agent_staff_file_location_and_boundary_packet.json

**Impact.** The evidence chain for authority decisions exists on one workstation. A fresh clone cannot see it, so an agent that cannot resolve its governance is operating ungoverned.

**Remediation risk.** Registration is human-gated; agents must not mass-commit governance records unilaterally.

**Done when.**

- Every referenced governance record resolvable from a clean clone
- Agent fails closed and reports when governance cannot be resolved

### G-P1-008 — Genesis chain cannot run end to end and has produced zero runs

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F52 BLOCK07, F01 KORE NATION CORE, F55 LEDGER SYNCHRONIZATION |
| Brownfield mode | EXTEND |
| Wave | 3 |
| Blocked by | G-P0-007 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** genesis_core.genesis_runs holds 0 rows because the service was a stub image with no genesis routes. The ledgertruth workload has since been rebuilt and serves 48 real routes. The fabricated literals in S13/S14/S15 have been remediated: IGenesisLedgerEvidence is injected and the executors now emit honest markers such as not_applicable_one_directional_mirror and not_verified_no_peer_node (verified 2026-09-05).

**Evidence.**

- src/modules/KoreNet.GenesisFinalization/.../Executors/S13,S14,S15 (verified 2026-09-05)
- GenesisBlock07.Module/Services/GenesisBlock07Service.cs — anchor acknowledgement now required
- readiness_core.readiness_runs = 230,996 by contrast

**Impact.** The finalisation chain is materially repaired but unexercised. 70 of 71 orchestrators still count GodMode bypasses as completed phases.

**Remediation risk.** The GodMode bypass counting is not mechanically uniform across the 70 files; do not bulk-transform.

**Done when.**

- A full genesis run persists section results and fails closed where evidence is unreachable
- Bypassed phases counted separately from completed phases in all 71 orchestrators

### G-P1-013 — Three services have zero implementation behind live public hostnames

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F37 DEBT, F55 LEDGER SYNCHRONIZATION, F83 CIVILIZATION SERVICES |
| Brownfield mode | DEPRECATE |
| Wave | 3 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** acquisition-bond, balkc-ledger and carbon-credits have zero source files. Only Helm charts, bicep and stub Dockerfiles exist. Three further placeholders (network-token-service, celestial-quantum-orchestrator, bank-onboarding) DO have real implementations already served inside korenet-api and Common.Fabric.

**Evidence.**

- charts/balkc-ledger/Dockerfile (verified present 2026-09-05)
- Common.Fabric/Services/CelestialQuantumOrchestrator.cs (verified present 2026-09-05)
- Recorded finding: six-placeholder-services-CORRECTED

**Impact.** Three need a decommission-or-route decision, not a build. Three need requirements that do not exist. acquisition-bond specifies a USD 450m automated payout — never agent-implementable without policy terms and legal sign-off.

**Remediation risk.** Building standalone duplicates of logic already live in korenet-api would recreate split-brain.

**Done when.**

- Each hostname either decommissioned, routed to the owning service, or backed by a real implementation
- No new duplicate of an existing core service

### G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F91 DATA PLATFORM, F95 REPORTING |
| Brownfield mode | EXTEND |
| Wave | 4 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Capacity korenetfabric01 (F2, South Africa North), workspace KoreNet and lakehouse KoreNetLakehouse were provisioned under human authorization on 2026-08-06, with 6/6 OneLake domains. warehouses, pipelines, dataflows and dashboards remain zero.

**Evidence.**

- Recorded finding: active-governance-model, section 2026-08-06 REPAIRED

**Impact.** Substrate is no longer the blocker; data onboarding is. Every Fabric-dependent reporting claim remains unsupported until pipelines exist.

**Remediation risk.** Capacity bills hourly and is pausable; leaving it running between uses is avoidable cost.

**Done when.**

- At least one pipeline landing canonical settlement data with lineage
- Reports sourced from the lakehouse, not from hand-built JSON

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

### G-P2-001 — 17 families have no owning component directory

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F16 KOREREPOSITORY, F17 KOREDEPOSITORY, F22 DQS, F28 KOREUP, F29 GETBACK, F30 KORE TAXI, F40 LEGACY-MONETARY TRANSITION, F43 BURN / RETIREMENT, F45 PRIVATE MARKETS, F49 ARBITRAGE, F53 LEDGER HYDRATION, F54 LEDGER MERGE, F57 UETR, F68 ASSET REGISTRY, F73 HSM, F75 ZERO TRUST, F97 LICENSING / AUTHORITY REGISTRY |
| Brownfield mode | REFACTOR |
| Wave | 3 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** These families are referenced by source code but no component directory owns them. The capability probe found source-file mentions for every one of them, so none is absent — each is un-owned. UETR (4,047 mentions), LICENSING (2,511), LEDGER HYDRATION (1,625) and ASSET REGISTRY (1,471) are substantial capabilities with no home.

**Evidence.**

- Scripts/omega_gap_matrix/capability_probe.json (generated 2026-09-05, 21,729 source files scanned)
- Scripts/omega_gap_matrix/discovery.json — componentCount=0 for each of the 17

**Impact.** Un-owned capability cannot be versioned, tested, deployed or held to an SLA independently. This is why UETR handling is spread across six divergent stores.

**Remediation risk.** Extracting a component from embedded code can create the duplicate it was meant to remove.

**Done when.**

- Each of the 17 has either an owning component or a recorded decision that it stays embedded

### G-P2-010 — CRM is an independent data island with only a narrow push linkage

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F91 DATA PLATFORM, F94 ADMINISTRATION |
| Brownfield mode | INTEGRATE |
| Wave | 4 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 7 OMEGA PRIME |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** korenet_crm is a separate database with its own crm_payments table. The only linkage is a push-based payroll status update; there is no event subscription, scheduled pull or shared schema.

**Evidence.**

- Recorded finding: payments-source-of-truth-fragmentation
- services/crm-portal/app.py (~L6932) — the single push linkage

**Impact.** Customer-facing payment state can diverge from settlement state indefinitely.

**Remediation risk.** Must run shadow-mode first (crm_payments_shadow) before writing to live CRM.

**Done when.**

- Shadow projection matches live CRM before any write-back is enabled

### G-P2-008 — Continuous drift detection (architecture, security, data, operations) does not exist

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F76 OBSERVABILITY, F70 SECURITY, F91 DATA PLATFORM, F77 SRE |
| Brownfield mode | CREATE |
| Wave | 6 |
| Blocked by | G-P1-011 |
| Tier cap while open | TIER 12 OMEGA ULTRA PRIME INFINITY++ |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** No automated architecture-drift, security-drift, data-drift or operational-drift detector was located. Drift is currently found by ad-hoc investigation.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — no owning component for drift detection
- Precedents that could be generalised: _scan_health_spoof.py, Scripts/audit_fabricated_write_endpoints.py, docs/runbooks/tools/golive_readiness_check.py

**Impact.** OMEGA ULTRA PRIME INFINITY+++ requires all four. Every drift finding in this assessment was discovered manually, which does not scale.

**Remediation risk.** A detector with a wrong baseline creates false confidence — the same failure mode as the health spoof.

**Done when.**

- Each detector runs on a schedule, emits evidence, and has a baseline that only shrinks
- Each detector validated against a known planted true positive before being trusted

### G-P4-001 — Fabric capacity billed hourly should be paused between uses

| | |
|---|---|
| Severity | **P4** |
| State | OPEN |
| Families | F91 DATA PLATFORM |
| Brownfield mode | REUSE |
| Wave | 6 |
| Blocked by | nothing |
| Tier cap while open | TIER 14 OMEGA FINAL |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** Capacity korenetfabric01 (F2) bills hourly and is pausable.

**Evidence.**

- Recorded finding: active-governance-model, 2026-08-06 REPAIRED section

**Impact.** Avoidable recurring cost with no functional effect.

**Remediation risk.** Pausing mid-pipeline would fail a run.

**Done when.**

- Documented pause/resume procedure tied to pipeline scheduling
