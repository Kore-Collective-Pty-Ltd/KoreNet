# 17 — FINANCIAL SYSTEM GAPS

Ledger integrity, settlement state, reserves, treasury and liquidity

**Generated:** 2026-09-13T02:35:05Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## The four state domains, kept strictly separate

This is the discipline the assessment applies throughout, because conflating them is the root of
most findings in this document.

| Domain | What it is | Current evidential standing |
|---|---|---|
| **INTERNAL LEDGER STATE** | KoreNet's own rows | Present, large, and internally inconsistent across six stores (G-P0-009) |
| **EXTERNAL BANK STATE** | What a bank's book says | **No statement store exists.** Nothing has ever been read from a bank statement (G-P0-007) |
| **EXTERNAL SETTLEMENT STATE** | What a rail or scheme confirms | One rail has genuine credentials; acknowledgements are largely not persisted (G-P0-005, G-P0-010) |
| **BLOCKCHAIN STATE** | What a chain confirms | Anchor acknowledgement is now required before success is reported; independent finality attestation is absent (G-P2-009) |

**No external financial event in this estate may be treated as verified on the strength of an
internal row.** That rule is not a style preference; it is the direct lesson of the fabricated
proof artifacts, the self-asserted reconciliation flags and the self-issued acknowledgements.

## Assessment by capability

| Capability | State | Evidence |
|---|---|---|
| Ledger integrity | PARTIAL | Chain-link integrity is now measured by `ShadowLedgerEvidenceProvider`; live data shows 196 entries with 0 orphan chain links |
| Double-entry accounting | NOT APPLICABLE AS ASSUMED | `ShadowLedgerEntries` mirrors the **bank's** book, so all-CREDIT is correct. A debit/credit sum-parity check on this table would fail a correct ledger permanently and must never be built |
| Transaction state | FRAGMENTED | Six stores, 40% single-store orphans (G-P0-009) |
| Settlement state | UNPOPULATED | `settlement.payment` and `settlement.bank_ack` hold zero rows (G-P0-005) |
| Posting / availability state | NOT EVIDENCED | Depends on the absent statement store |
| Reconciliation | STRUCTURALLY IMPOSSIBLE | No statement table exists (G-P0-007) |
| Reserve accounting | NOT EVIDENCED | 374 of 408 nostro rows carry placeholder account numbers (G-P0-006) |
| Collateral | UNOWNED | 379 source mentions, no owning component (G-P2-001) |
| Treasury | PRESENT, UNVERIFIED | Reservation service is correct; not wired to direct dispatch (G-P1-001) |
| Liquidity | PRESENT | Classify -> haircut -> pools -> pairs implemented with `Decimal` money and a 1% initial release |
| Bank reconciliation | ABSENT | G-P0-007 |

## The single most consequential correction

The proposition that "merging the vault and the common account makes the funds interchangeable"
is **false and must be contradicted whenever it resurfaces.** Attribution is one-directional:
bank-confirmed money may be attributed to a vault; a vault row can never become money in the
common account. Merging changes representation, not existence.

The estate's own permission document already says exactly this — a subledger must not establish
an independent cleared balance, is not a separate bank account, transfers no legal or beneficial
title, is administratively segregated only, recognises an amount once only, fabricates no bank
balance, and confers no payment or debit authority.

Acting on the interchangeability reading converts internal ledger rows — currently totalling
about USD 3.77 quadrillion, roughly 37 times world GDP — into real payment instructions.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | OPEN | 0 | EXTEND | ENGINEERING |
| G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work | **P0** | PARTIAL | 0 | REPAIR | ENGINEERING |
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | **P0** | PARTIAL | 2 | EXTEND | ENGINEERING |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | **P0** | PARTIAL | 2 | REFACTOR | HUMAN |
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | **P0** | OPEN | 3 | REUSE | EXTERNAL |
| G-P1-016 — Six unremediated forced-acknowledgement scripts remain | **P1** | OPEN | 0 | REPAIR | HUMAN |
| G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers | **P1** | PARTIAL | 2 | INTEGRATE | ENGINEERING |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | PARTIAL | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P2-006 — PayShap is limited to ZAR 3,000 per transaction and per day | **P2** | OPEN | 3 | REUSE | ENGINEERING |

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

### G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F94 ADMINISTRATION, F10 KOREPAY, F58 UV VERIFICATION |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Earlier audits found fabricated financial success responses. Verification-portal persona, transaction orchestration and validation routes now refuse unsupported actions rather than assert compliance, signatures or finality. Local regression tests pass; estate-wide audit coverage and deployed behavior reconciliation remain unverified.

**Evidence.**

- Scripts/audit_fabricated_write_endpoints.py (read-only, AST-based; verified present 2026-09-05)
- services/superadmin-dashboard/app.py — /api/v1/payments/initiate, /api/v1/cards/issue, /api/v1/crypto/trade
- services/verification-portal/app.py — unsupported orchestration and verification actions refuse success
- tests/test_no_fabricated_write_endpoints.py — isolated handler regression tests

**Impact.** A verification portal fabricating transaction hashes is the most direct contradiction of the estate's purpose.

**Remediation risk.** The LIVE superadmin-dashboard image returns an honest 403 GATED for these three routes while the REPO source returns fabricated success. Deploying repo to live would be a regression. The running console is unsourced — it exists in no repository clone.

**Done when.**

- Every flagged handler either performs the real call or returns a fail-closed error
- Audit script wired into CI with a baseline that only shrinks
- Live and repo behaviour reconciled, with the running image's source recovered or replaced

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

### G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F86 BANKING PARTNERS |
| Brownfield mode | REUSE |
| Wave | 3 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | EXTERNAL |

**Claim.** FNB-CLIENT-ID and FNB-CLIENT-SECRET are byte-identical to each other (10 chars, no digits, created 3s apart); Capitec's pair matches the same value. Standard Bank production Open Banking credentials are likewise identical. Only Standard Bank H2H has distinct, digit-bearing credentials (35 / 64 / 22).

**Evidence.**

- Recorded finding: fnb-rail-credentials-are-placeholders (verified 2026-09-04, hash comparison only)
- Recorded finding: standard-bank-rails-credential-state
- services/fnb-edge — returns 503 transportConfigured:false, which is correct fail-closed behaviour
- korenet_infrastructure/banking_rails/ — connectors fail-gate rather than fabricate

**Impact.** No FNB or Capitec rail can authenticate. Presence of a secret name in Key Vault is not evidence of a usable rail. Wiring the placeholders in would turn an honest 503 into a false green.

**Remediation risk.** Generating a transport certificate without bank-side registration produces a false green: readiness passes while the TLS handshake still fails at the bank.

**Done when.**

- Credential-shape assertion in code: client id must not equal client secret
- Live authenticated call to the bank returning a bank-issued reference
- Rail marked live only after a bank-originated acknowledgement

### G-P1-016 — Six unremediated forced-acknowledgement scripts remain

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F64 SETTLEMENT, F13 KORECOMPLIANCE |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** Six scripts still assert a counterparty outcome without a verified acknowledgement: absa_treasury_mj_laas_100m/30m_gfo, absa_uganda_150k_usd_joel_cox, comprehensive_forced_operations, hamilton_150m_kip_resync, wells_fargo_cottonwood_title_500m_gfo. All currently fail to compile.

**Evidence.**

- tests/test_no_fabricated_bank_acknowledgements.py — BASELINE_UNREMEDIATED_COUNT=6
- services/shared/bank_acknowledgement_guard.py — the fail-closed guard to apply

**Impact.** They cannot run today, but they remain in the tree as a template for the exact defect the guard exists to prevent.

**Remediation risk.** Deletion needs owner approval; these are financial scripts.

**Done when.**

- BASELINE_UNREMEDIATED_COUNT reaches zero

### G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F05 KOREVAULT, F60 PAYMENT RAILS, F64 SETTLEMENT |
| Brownfield mode | INTEGRATE |
| Wave | 2 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** TreasuryReservationService is a correct two-phase service (SELECT FOR UPDATE, idempotent on (IdempotencyKey, RequestHash), TTL expiry). It is called by TreasuryReservationsController, TreasuryWebhookController and SettlementRelayService (Prepare+Commit, verified 2026-09-05). It is not called from the FNB / Standard Bank / ABN AMRO dispatch paths.

**Evidence.**

- `KoreNet.API/Services/TreasuryReservationService.cs`
- KoreNet.API/Services/SettlementRelayService.cs:193-194 — PrepareReservationAsync + CommitReservationAsync
- Measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py

**Impact.** A dispatched instruction on the direct bank paths reserves nothing, so funds can be committed twice against the same balance.

**Remediation risk.** DefaultTtl is 15 minutes; a bank ack can take days. Using the default on a payment reservation would release funds while the payment is in flight. Pass an explicit long TTL.

**Done when.**

- Dispatch path fails closed on InsufficientFunds / ReservationConflict
- Commit on pacs.002 ACCC, Release on RJCT
- Reserved balance non-zero for in-flight payments

### G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F77 SRE, F65 RECONCILIATION, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | MEDIUM |
| Closable by | OPERATOR |

**Claim.** pay-recon-reconciliation is suspend=true in default but suspend=false in korenetprod and has been succeeding every 15 minutes for about a month, POSTing a mutating reconcile call. Its command ends in `|| true`, so the Job reports success regardless of the result. 27 CronJobs are duplicated, all unsuspended, firing at identical timestamps — including credit settlement, credit reconciler and ledger monitor.

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (2026-08-14)

**Impact.** A deliberate operator control was silently defeated by a duplicate namespace, and the success signal is meaningless. Financial jobs are double-firing.

**Remediation risk.** A registered runbook exists but is not executable: the executor keeps a hardcoded registry and requires an image rebuild + rollout before any new runbook can run.

**Done when.**

- One owner namespace per scheduled financial job
- No `|| true` on any job that reports success
- Suspend state consistent across namespaces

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

### G-P2-006 — PayShap is limited to ZAR 3,000 per transaction and per day

| | |
|---|---|
| Severity | **P2** |
| State | OPEN |
| Families | F60 PAYMENT RAILS, F63 CLEARING |
| Brownfield mode | REUSE |
| Wave | 3 |
| Blocked by | nothing |
| Tier cap while open | TIER 8 OMEGA ULTRA |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** PayShapController declares dailyLimitZar=3000 and perTransactionLimitZar=3000.

**Evidence.**

- `KoreNet.API/Controllers/PayShapController.cs:161`

**Impact.** Any treasury-value proposal routed over PayShap is off by roughly six orders of magnitude. The Standard Bank H2H on-us book transfer is the correct rail for that value band.

**Remediation risk.** None — this is a correct constraint that must be respected, not removed.

**Done when.**

- Rail selection logic rejects PayShap above the declared limit
