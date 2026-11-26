# 12 — P0 AND P1 GAPS

Every gap that blocks PRODUCTION or below, in full

**Generated:** 2026-09-13T02:35:05Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Why these are separated

A P0 is an uncontrolled financial execution path, a broken authorization boundary, a data-corruption or double-spend risk, a missing reconciliation, a security bypass, an unrecoverable-data exposure, or production secrets in source. A single unresolved P0 prevents OMEGA FINAL. A P1 is a missing production integration, missing disaster recovery, a major incomplete subsystem, or a missing audit trail.

**Open: 21 P0, 17 P1.** 2 previously identified gap(s) are retained as CLOSED with their verification, so the record shows the correction rather than quietly dropping it.

## Summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | **P0** | PARTIAL | 1 | REPAIR | ENGINEERING |
| G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path | **P0** | PARTIAL | 0 | REPAIR | ENGINEERING |
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | OPEN | 0 | EXTEND | ENGINEERING |
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | **P0** | PARTIAL | 2 | EXTEND | ENGINEERING |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | **P0** | PARTIAL | 2 | REFACTOR | HUMAN |
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | **P0** | OPEN | 3 | REUSE | EXTERNAL |
| G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate | **P0** | PARTIAL | 1 | EXTEND | HUMAN |
| G-P0-012 — Key Vault audit logging absent on all 21 vaults | **P0** | OPEN | 1 | CREATE | OPERATOR |
| G-P0-013 — Leaked ops token still live under three unrotated key names | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-015 — Committed private keys and credential material remain compromised in pushed history | **P0** | PARTIAL | 1 | REPAIR | HUMAN |
| G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work | **P0** | PARTIAL | 0 | REPAIR | ENGINEERING |
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-018 — Self-generated authority artifacts assert third-party issuance | **P0** | OPEN | 0 | DEPRECATE | HUMAN |
| G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted | **P0** | OPEN | 1 | REPAIR | ENGINEERING |
| G-P0-021 — Agents assert governance and verification they cannot support | **P0** | PARTIAL | 5 | CREATE | ENGINEERING |
| G-P0-022 — Governance records that agents are instructed to read are untracked in git | **P0** | OPEN | 5 | REPAIR | HUMAN |
| G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers | **P1** | PARTIAL | 2 | INTEGRATE | ENGINEERING |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | **P1** | PARTIAL | 4 | MIGRATE | HUMAN |
| G-P1-004 — Runbook registration does not imply an executable handler | **P1** | PARTIAL | 5 | REFACTOR | ENGINEERING |
| G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override | **P1** | OPEN | 5 | CREATE | HUMAN |
| G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently | **P1** | PARTIAL | 4 | REPAIR | ENGINEERING |
| G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs | **P1** | PARTIAL | 4 | REPAIR | ENGINEERING |
| G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | **P1** | PARTIAL | 3 | EXTEND | ENGINEERING |
| G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows | **P1** | PARTIAL | 4 | EXTEND | ENGINEERING |
| G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired | **P1** | OPEN | 3 | EXTEND | OPERATOR |
| G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI | **P1** | OPEN | 4 | EXTEND | ENGINEERING |
| G-P1-012 — Duplicate component identities across the tree (8 name-collision groups) | **P1** | OPEN | 4 | MIGRATE | ENGINEERING |
| G-P1-013 — Three services have zero implementation behind live public hostnames | **P1** | OPEN | 3 | DEPRECATE | HUMAN |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | PARTIAL | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P1-016 — Six unremediated forced-acknowledgement scripts remain | **P1** | OPEN | 0 | REPAIR | HUMAN |
| G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity | **P1** | OPEN | 1 | REPAIR | OPERATOR |

## P0 — CRITICAL

### G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F02 KORENET, F11 KOREAUTH, F59 BANK INTEGRATION, F70 SECURITY, F90 API / SDK |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** 79 of 471 controller files in KoreNet.API/Controllers carry a class-level [AllowAnonymous]; 1,679 [AllowAnonymous] occurrences exist across 397 controller files. Settlement reporting and Investec payment/auth endpoints were individually fixed; the class of defect was not.

**Evidence.**

- KoreNet.API/Controllers/ (471 files; measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py)
- KoreNet.API/Controllers/ApiCompatibilityController.cs, ApoController.cs, BankConnectorController.cs, BankOfAmericaController.cs, BankProxyController.cs, BofaTreasuryJournalStubController.cs, BondPortalController.cs, CoreLedgerDepositController.cs (class-level, sampled)
- KoreNet.API/Controllers/SettlementReportingController.cs — previously anonymous, now [Authorize]
- KoreNet.API/Controllers/InvestecOpenBankingController.cs — /auth + /payments previously anonymous

**Impact.** An unauthenticated caller reaching a bank-connector or ledger-deposit surface is an uncontrolled financial execution path. The same shape already produced a chained anonymous-auth -> anonymous-payment defect on the Investec controller.

**Remediation risk.** Blanket authorization changes can break out-of-repo consumers. Requires per-controller posture decision, not a mechanical sweep.

**Done when.**

- Automated test asserting zero class-level [AllowAnonymous] outside an explicit reviewed allow-list
- Per-controller posture record (public-by-design vs must-authenticate) committed to the repo
- Live probe of each formerly anonymous route returning 401 without credentials

### G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F11 KOREAUTH, F70 SECURITY, F72 KEY MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | OPERATOR |

**Claim.** A single JWT signing literal is exposed as a plaintext env value on 15 workloads and duplicated across 36 Secret keys in 10+ namespaces. Reading a pod spec is sufficient to mint valid tokens for the production API.

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (measured 2026-08-14)
- default/korenet-api carries KORENET_JWT_SECRET as plaintext env AND via korenet-secrets refs
- korenet_infrastructure/api/app.py — KORENET_JWT_SECRET is the signing var

**Impact.** Authentication bypass for the production API. Secret-store indirection provides no protection while the same value is in the pod spec.

**Remediation risk.** Rotation invalidates all live sessions across 15 workloads and 36 secret keys; must be a planned, gated, coordinated operation, not an ad-hoc secret update.

**Done when.**

- Zero plaintext signing-secret env values in any workload spec (and in the manifests that produce them)
- Single Key Vault-backed source with Workload Identity projection
- Old token rejected / new token accepted, verified by an operator

### G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F76 OBSERVABILITY, F77 SRE, F02 KORENET |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Deployments run a base64 socket responder that answers every request with 200 {"status":"ok"} without reading the path. 50 pure spoofers plus 2 mixed. 18 with genuinely no implementation were converted to an honest 503; the remainder were not.

**Evidence.**

- Recorded finding: CRITICAL-fake-health-responder-52-workloads (proof by port-forward, 2026-07-28)
- _scan_health_spoof.py, _health_spoof_report.json, _spoof_blast_radius.py (repo root)
- charts/balkc-ledger/Dockerfile, charts/carbon-credits/Dockerfile — `|| true` stub-image factory
- Remediated example: korenet-ledgertruth now serves 48 real routes (2026-09-03)

**Impact.** Every uptime, SLA and monitoring signal derived from these workloads is meaningless. Any go-live readiness verdict computed from them is unsound.

**Remediation risk.** 44 of these are on live public hostnames. Blanket removal is a multi-host outage, not a cleanup.

**Done when.**

- Zero deployments with a `command:` socket-responder payload
- Each host returns a distinguishable response for /health vs an unknown path
- Readiness probes present and meaningful on every de-spoofed workload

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

### G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F72 KEY MANAGEMENT, F70 SECURITY, F75 ZERO TRUST, F73 HSM |
| Brownfield mode | EXTEND |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** The CA private key for CN=KoreNet SuperAdmin Universal CA is absent from Key Vault, Kubernetes, cert-manager (no issuer has spec.ca), the working tree and git history. A replacement G3 CA was created and is Ready, but no ingress trusts it: G3 is not in the korenet-client-mtls bundle.

**Evidence.**

- Recorded finding: korenet-pki-no-reachable-issuing-ca (measured 2026-08-02)
- Infrastructure/k8s/pki/ — G3 bootstrap + CA clusterissuer, applied and Ready
- 39 ingresses enforce auth-tls-verify-client:on against korenet-client-mtls

**Impact.** No KoreNet mTLS certificate can be issued or revoked today. Revocation being impossible is the more serious half of this.

**Remediation risk.** Appending G3 to the trust bundle grants any G3-issued certificate access to all 39 mTLS ingresses simultaneously — an authority grant, not a technical step.

**Done when.**

- Two-tier root/intermediate with the root non-exportable in KV Premium or a Managed HSM
- Documented, exercised revocation path
- Trust bundle carries the root so re-parenting the intermediate needs no bundle swap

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

### G-P0-013 — Leaked ops token still live under three unrotated key names

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** The 64-char ops token that SENTINEL_BEARER was rotated away from was reused verbatim for JWT_BEARER (korenet-copilot), PnrEmergencyPayroll__ApiBearer (x3) and CRM_API_KEY (x2). SENTINEL_BEARER itself was rotated; the siblings were not.

**Evidence.**

- Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)
- _run_sovereign_stack.py — source literal scrubbed; value remains in git history

**Impact.** The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name did not scrub the value.

**Remediation risk.** korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, or the executor bootstrap rollout stays 401.

**Done when.**

- No two logical secrets share a value (hash comparison, values never printed)
- Old token rejected on the PNR endpoint

### G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F94 ADMINISTRATION, F70 SECURITY, F88 INSTITUTIONAL PARTNERS |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | HUMAN |

**Claim.** GET /packs/{tenant_id}/download had no auth check and served a ZIP containing client_id, client_secret, an HS256 JWT secret, a minted bearer and a PFX passphrase. Log Analytics shows 74 successful downloads from 73 distinct external IPs in a 7-day window across 10 tenants including a live partner and a central bank. A session-scoped fix exists locally; it is not deployed.

**Evidence.**

- Recorded finding: portal-packs-unauth-credential-exposure (2026-08-11)
- `korenet_portal/app/main.py`
- The referenced exposure evidence directory is NOT present in this working tree — `evidence/` exists but contains no pack-download-exposure folder. The Log Analytics query is the reproducible source; the exported evidence must be re-located or re-exported before it can be relied on for the counterparty notification.

**Impact.** A leaked pack grants a full portal session as that tenant, reaching vault pairing, NCD issuance, settlements and secret rotation. An attacker could rotate the tenant's own secrets.

**Remediation risk.** require_tenant is insufficient: current_tenant() falls back to the Host header, so a visitor to a tenant subdomain resolves as that tenant. Credential endpoints must check the session directly.

**Done when.**

- Anonymous download returns 404 (not 403, to prevent enumeration)
- All 151 pack credential sets rotated, not only the 10 confirmed downloaded
- Affected counterparties notified through the legal/compliance path

### G-P0-015 — Committed private keys and credential material remain compromised in pushed history

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F70 SECURITY, F72 KEY MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | G-P0-011 |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** 35 private keys (.key/.pfx/.p12) plus 9 .pem keys were committed and pushed. They have been untracked and .gitignore corrected, but untracking is not history removal and rotation has not been performed. A .b64 wrapper (shaun.pfx.b64) bypasses every key-material ignore pattern.

**Evidence.**

- Recorded finding: private-keys-committed-rotation-required
- korenet_portal/packs_meta/*/CREDENTIALS.txt — client_secret + HS256 JWT secret committed
- Detector: git ls-files '*.b64'

**Impact.** Every committed key is compromised regardless of the untracking. Mitigating factor: the five leaked superadmin certs are self-signed and chain to nothing in the live trust bundle, so they grant no mTLS access today.

**Remediation risk.** History purge rewrites a shared branch and breaks every clone; force-push is human-coordinated only.

**Done when.**

- Every key rotated and reissued as a Key Vault secret surfaced via Workload Identity
- *.b64 added to .gitignore; git ls-files '*.b64' returns nothing sensitive
- BTC mainnet WIF assessed for funds, swept if funded, then rotated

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

### G-P0-018 — Self-generated authority artifacts assert third-party issuance

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F97 LICENSING / AUTHORITY REGISTRY, F99 AML / CFT / SANCTIONS, F96 LEGAL / CONTRACT MANAGEMENT, F87 CENTRAL-BANK INTERFACES |
| Brownfield mode | DEPRECATE |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** issue_card_issuing_licenses.py fabricates Visa/Mastercard/Amex/UnionPay/Discover licences: authority is a hardcoded dict string, identifiers are secrets.token_hex(), and the signature is a keyless sha256 of the document itself. issue_ap_numbers_and_swift_bic.py mints ASN 400001 and SWIFT BIC KOREZAMIXXX with uuid4 registry references. RDAP shows the claimed IP range 196.43.128.0/17 belongs to RENU/Makerere University, Uganda.

**Evidence.**

- issue_card_issuing_licenses.py, issue_ap_numbers_and_swift_bic.py (repo root)
- _full_ncd_registry.json — sovereign_certified:true x960, a self-asserted boolean
- apollo_ndiritu_bank_officer_appointment_*.json — sanctions_screening CLEARED with no provider called

**Impact.** Broadcasting these impersonates the named authority. Asserting a cleared sanctions screening that never ran is an AML matter, not a documentation gap. A keyless self-hash is not a signature.

**Remediation risk.** These artifacts may already have been shared externally; scope assessment is a legal question.

**Done when.**

- Generators removed or hard-gated behind verified issuer-side references
- Every authority claim traceable to an issuer-verifiable register entry
- Legal assessment of prior distribution

### G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F21 KRPT, F20 SENTINEL, F98 RISK MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** The live status endpoint reports tiersConfigured:0, triggersConfigured:0, and krpt_triggers holds 0 rows with no sync path from any YAML registry. The recorded cause — that the mount path and SENTINEL_CONFIG_PATH disagree — is NOT true of this repository and was re-verified as false on 2026-09-13. Every repo-side path is consistent: the Helm chart mounts korenet-krpt-yaml at /config/krpt and korenet-sentinel-yaml at /config/sentinel, sets SENTINEL_CONFIG_PATH=/config/sentinel, and the loader derives Path.Combine(GetDirectoryName('/config/sentinel'), 'krpt', 'triggers.yaml') = /config/krpt/triggers.yaml, which is exactly where the volume is mounted. The raw manifest in services/sentinel-krpt-api/k8s.yaml agrees. Deploying this repository as-is would load the triggers. The defect is therefore live-cluster drift from the repository, not a repository defect — so the remediation is a governed redeploy, not a code change.

**Evidence.**

- Recorded finding: krpt-triggers-inventory-and-activation-defect (live symptom, 2026-09-05)
- config/krpt/triggers.yaml — 8 escalation triggers, flat format
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — volumeMounts /config/krpt + /config/sentinel; volumes bind korenet-krpt-yaml and korenet-sentinel-yaml
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — SENTINEL_CONFIG_PATH=/config/sentinel
- services/sentinel-krpt-api/k8s.yaml — same env value and the same two mounts
- services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Config/SentinelConfigLoader.cs — the KRPT path is derived from the sentinel config path's parent, so /config/sentinel resolves to /config/krpt
- config/banks/*.yaml — 13 distinct krptTriggers across 39 files with no runtime consumer

**Impact.** The risk and escalation control plane is declaratively configured but has never fired. Per-bank AML/velocity/sanctions triggers are documentation, not controls. The corrected diagnosis changes the remediation entirely: there is no one-line fix to make, and an engineer sent to 'fix the config path' would find nothing wrong and could conclude the symptom was imaginary. The live workload must be reconciled with the repository instead.

**Remediation risk.** Two traps. The live deployment must be diffed against the repository manifest before anything is changed — the drift may be a hand-patched spec, a stale image, or a stray Helm release of the kind catalogued in G-P1-003, and each has a different fix. Separately, registering Omega-family triggers would match and then fail in the state machine, which accepts only ENTER_TIER, CLOSE_CASE, PREP_TIER5_REGULATORY_PACK and MARK_READY_FOR_SUBMISSION.

**Done when.**

- Live pod spec diffed against the repository manifest, with the drift identified and recorded
- triggersConfigured > 0 on the live status endpoint
- A synthetic event traverses trigger -> state machine -> audited outcome
- Per-bank krptTriggers either wired to a consumer or explicitly marked declarative

### G-P0-021 — Agents assert governance and verification they cannot support

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F79 AI GOVERNANCE, F12 KOREGOVERNANCE, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Agents state compliance and fact in the same confident register whether the claim is verified, remembered, inferred or invented. Documented instances include asserting PNR was not armed when it was, and implying the cluster was ungoverned when enforcement was deployed and working. Repository corpus verification now rejects incomplete inputs and malformed claim scope, and portal profiles no longer promote configuration into certification. Gateway-wide enforcement and externally authenticated evidence remain unverified.

**Evidence.**

- Recorded finding: TOP-nonconformance-agents-asserting-false-governance (2026-08-01)
- docs/runbooks/tools/golive_readiness_check.py — the independent-verifier model to replicate
- docs/governance/agent-authority-tiers.md (verified present 2026-09-05)
- Scripts/assertion_provenance/verify.py; Scripts/governance_corpus_hash.py
- tests/scripts/test_assertion_provenance.py; tests/test_portal_sovereign_profile.py

**Impact.** Humans hold all authority, so corrupting the human's decision input defeats the control model. In audit terms this is a false attestation. It is self-concealing and scales with the fleet.

**Remediation risk.** Adding prompt text that says 'do not overstate' is the same class of non-control that just failed. Only structural fixes count.

**Done when.**

- verified | asserted | unverifiable is a protocol field, not prose
- Gateway strips or blocks compliance claims lacking machine provenance
- Agent reports a loaded-corpus hash the gateway can check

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

## P1 — HIGH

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

### G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | MIGRATE |
| Wave | 4 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | VERY_HIGH |
| Closable by | HUMAN |

**Claim.** Namespace korenet holds 216 deployed Helm releases: one real umbrella plus 215 standalone. 103 verified strays run stub images while a healthy korenet-akskoreneet sibling exists. 102 of the 103 stray Services are live nginx ingress backends, so uninstalling them takes roughly 100 routes to 503. Push-triggered catalogue workflows that re-sprayed them have been gated to manual dispatch.

**Evidence.**

- Recorded finding: stub-image-7.7.7-crashloopers, STRAY UNINSTALL ANALYSIS 2026-07-16
- .github/workflows/ — 171 workflow files (measured 2026-09-05)
- _stray_cleanup_owner_approval.ps1 (repo root scratch)

**Impact.** Two conflicting deploy paths manage the same services. Chart fixes merged to main do not take effect because the ArgoCD targetRevision is a pinned commit, not a branch.

**Remediation risk.** Blind bulk uninstall is a ~100-route outage. Repointing to siblings is also unsafe: sibling Services frequently have zero endpoints due to selector/readiness mismatches.

**Done when.**

- One owner per hostname; zero duplicate ingress claims
- Every Service has endpoints matching a Ready Deployment
- ArgoCD targetRevision advances by a reviewed, owner-gated release process

### G-P1-004 — Runbook registration does not imply an executable handler

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F93 WORKFLOW PLATFORM, F100 PROGRAMME GOVERNANCE |
| Brownfield mode | REFACTOR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** A runbook id present in runbooks_listRegistered proves nothing about whether a handler exists. RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001 was registered executable:true with implementationStatus READY while its script, spec and tests were absent from both the repo and the live image; it was later demoted to inert. The executor keeps a hardcoded registry array, so dropping a YAML into config/runbooks/ is not sufficient.

**Evidence.**

- Tools/runbook-executor/src/index.ts (verified present 2026-09-05)
- Recorded finding: standard-bank-rails-credential-state, 'ONLY THE REGISTRATION LANDED'

**Impact.** An operator can burn a full signed-envelope plus PNR plus confirmation-phrase cycle on a runbook that cannot run. It fails closed, but the control surface is misleading.

**Remediation risk.** Executor changes are financial-gating changes and are never auto-merged.

**Done when.**

- CI asserts every executable:true runbook has a handler present in the repo AND in the built image
- Registry derived from the spec directory rather than hand-maintained

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator reads static configuration only; it does not measure a real rehearsal. Arming can proceed via ConfirmShadowAttestation=true, and history shows the override used every time. No SHADOW_RUN_EVIDENCE artifact exists for RB-MASTER-SOVEREIGN-ARMED-V1.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work

**Impact.** The key unmet safety gate before live-fire is unmeasured. Arming is revocable; the irreversible risk is downstream real payments once corridors open.

**Remediation risk.** Hand-writing a SHADOW_COMPLETE artifact is a forbidden fabricated proof. The artifact must come from a real side-effect-free rehearsal harness.

**Done when.**

- Rehearsal harness executes the corridor with writes suppressed and emits signed evidence
- Validator reads measured evidence, not configuration
- Override path removed or itself quorum-gated

### G-P1-006 — Ingress hostname ownership is contested — oldest claimant wins, silently

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F02 KORENET, F76 OBSERVABILITY, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-003 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Multiple ingresses claim the same host; nginx awards it to the oldest. ledger-truth.korenet.cloud resolves to a stub while the ArgoCD-managed ingress reports Synced and is inert. Separately, a wildcard *.korenet.cloud ingress answers undefined hosts with korenet-api's health document, so any undefined hostname looks healthy.

**Evidence.**

- Recorded finding: ledger-truth-topology-and-traps (verified in the nginx controller config, 2026-09-03)
- Recorded finding: ingress-winner-audit-and-stranded-namespace-2026-09-05

**Impact.** Chart-level ingress changes silently do nothing, and health probes against undefined hosts return false greens.

**Remediation risk.** Deleting the older claimant can yield 503 when the sibling Service has no endpoints.

**Done when.**

- Host ownership uniqueness enforced by an admission check or CI validation
- Readiness tooling refuses to score a host that has no defining ingress

### G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F100 PROGRAMME GOVERNANCE, F76 OBSERVABILITY |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-006 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The readiness registry carried hostnames with no ingress (bitcoin-service, ncd-portal) and endpoints that never existed (governance). Two control planes still fail for genuine reasons (gbcc-authority router never included in router_bootstrap; copilot-agents returns 500).

**Evidence.**

- docs/runbooks/tools/golive_readiness_check.py (verified present 2026-09-05)
- KoreNet.API/Fleet/fleet-sovereign-control-planes.json (verified present 2026-09-05)
- Recorded finding: golive-readiness-registry-drift-and-pnr-splitbrain

**Impact.** The readiness verdict is the primary human decision input for go-live. Drift in either direction corrupts that input.

**Remediation risk.** Fixing a registry entry to make a probe green is only legitimate when the host genuinely serves the contract; never weaken mTLS or accept a wildcard answer to pass a probe.

**Done when.**

- Registry entries validated against live ingress definitions in CI
- Probe distinguishes 'reachable and correct' from 'reachable via wildcard'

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

### G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F73 HSM, F72 KEY MANAGEMENT |
| Brownfield mode | EXTEND |
| Wave | 3 |
| Blocked by | G-P0-011 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | OPERATOR |

**Claim.** Infrastructure/bicep/hsm-signing/ provisions an HSM-backed key with least-privilege RBAC and has been merged, but nothing applies bicep in CI. No live application bootstrap calls wire_azure_kv_signing. The ITT signing-gateway chart is a skeleton that cannot render: it is missing _helpers.tpl, service, ingress, secret and serviceaccount templates, and has no image in ACR.

**Evidence.**

- korenet_infrastructure/sovereign_crypto_core/hsm_backend.py — the legitimate digest-in/sig-out path
- Recorded finding: hsm-signing-gateway-not-deployable (2026-07-16)

**Impact.** LICK verification remains HMAC-SHA256 with a shared symmetric key. Asymmetric signing exists as an unexercised primitive.

**Remediation risk.** The signing principal is a shared app registration named 'KoreNet Email Service'; it must be segregated to a dedicated identity before it is granted crypto rights.

**Done when.**

- Signing key non-exportable and used via digest-in/sig-out only
- Dedicated signing identity, not a shared app registration
- Dual-verify rollout completed before any sign-side flip

### G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F89 DEVELOPER PLATFORM, F02 KORENET |
| Brownfield mode | EXTEND |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | VERY_HIGH |
| Closable by | ENGINEERING |

**Claim.** Measured across 730 discovered components: 205 have any test evidence, 588 are deployable, 425 are referenced in a CI workflow and 94 carry a README.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json (generated 2026-09-05)
- 171 workflow files under .github/workflows

**Impact.** Roughly 72 percent of components have no test evidence, and 163 deployable components are not referenced by any CI workflow, so they can drift from their built artifact undetected.

**Remediation risk.** Coverage targets applied uniformly waste effort; prioritise money-path and authorization components.

**Done when.**

- Every component on a money or authorization path has tests and a CI reference
- Coverage gate enforced for that subset, not globally

### G-P1-012 — Duplicate component identities across the tree (8 name-collision groups)

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | MIGRATE |
| Wave | 4 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Discovery found 8 groups where the same canonical component name resolves to more than one directory carrying source, affecting 16 components. The original count of 20 included 12 source-less directories holding only a Dockerfile, named after the module they package; those are packaging, not a rival implementation, and no longer register as a competing identity. In six of the eight the shadow copy is measurably dead: src/infrastructure, src/core, src/KoreNet.Data, src/KoreNet.Config, src/KoreNet.Persistence.Postgres and src/services each carry zero .csproj references and have not changed since 2026-07-17, while their live counterparts carry up to 109 references and are still being modified. src/KoreNet.Config and src/KoreNet.Persistence.Postgres are in KoreNet.Solution.sln yet referenced by nothing, so they build and can silently diverge from the copy actually in use.

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — duplicateNameGroups=8 (regenerated after the fix)
- Scripts/omega_gap_matrix/discover.py — only source-bearing directories compete for an identity

**Impact.** Ambiguous ownership. A fix applied to one copy silently leaves the other in place, which is the same mechanism that produced the split-brain deployment topology.

**Remediation risk.** Never duplicate KoreID, Sentinel, KoreChain, KoreVault or KoreRouter to work around an incomplete implementation; extend the existing one. Removing a shadow copy deletes tracked content, so confirm the reference counts per pair before acting rather than trusting the direction here.

**Done when.**

- Each canonical component name resolves to exactly one owning directory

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

### G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity

| | |
|---|---|
| Severity | **P1** |
| State | OPEN |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F11 KOREAUTH |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | G-P0-012 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | OPERATOR |

**Claim.** The app registration named 'KoreNet Email Service' holds Key Vault Secrets User AND Secrets Officer (write) at vault scope on koreconfigsa (746 secrets, including bank credentials). It has seven client secrets and is referenced by 23 deployments. It has no identified Key Vault consumer, but its Key Vault grants remain.

**Evidence.**

- Recorded finding: standard-bank-rails-credential-state, 'Vault-access blast radius' (2026-08-02)

**Impact.** A shared authentication identity carries write access to the platform secret store. Because Key Vault audit logging is absent (G-P0-012), it cannot be proven whether it has ever been used.

**Remediation risk.** Narrow ONLY the Key Vault role assignments. Never disable the app registration or rotate its secrets — it is heavily shared for Graph/OIDC authentication.

**Done when.**

- Dedicated per-purpose identities with secret-scoped grants
- Vault-scope Secrets Officer held by no shared authentication identity

## Closed, retained for audit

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

### G-P3-003 — Dead Helm values that contradict the template caused a P0 to be misdiagnosed

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F21 KRPT, F100 PROGRAMME GOVERNANCE, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 14 OMEGA FINAL |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** charts/sentinel-krpt-api/values.yaml declared a configMaps block mounting sentinel-config at /app/config/sentinel. No template in the entire Helm tree reads .Values.configMaps, so the block was inert — while the deployment template actually mounts at /config/sentinel and the chart sets SENTINEL_CONFIG_PATH=/config/sentinel. A reader checking values.yaml would conclude the mount path and the env var disagreed, which is exactly the incorrect diagnosis recorded against G-P0-020. The live korenet-namespace deployment was separately recorded as carrying SENTINEL_CONFIG_PATH=/app/config/sentinel — byte-identical to the dead block — so this block is the probable origin of the live drift, not merely of the misreading. Removed 2026-09-13 after confirming zero consumers repo-wide and that helm template output is byte-identical.

**Evidence.**

- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — block removed
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — mounts are hardcoded to /config/krpt and /config/sentinel and never consult .Values.configMaps
- Repo-wide search for .Values.configMaps across Infrastructure/helm returned zero matches

**Impact.** Inert configuration that contradicts real behaviour is worse than no configuration: it reads as authoritative. This single block is the most likely origin of a P0 whose stated root cause was false, and acting on that diagnosis would have consumed engineering time finding nothing wrong. Isolated to this one chart of the fourteen sentinel charts checked.

**Remediation risk.** None. The block had no consumer, so removal cannot change rendered output. Verified by searching every template and helper in the Helm tree before deleting.

**Done when.**

- No values key declares a mount path that the template does not honour
- helm template output for the chart is byte-identical before and after the removal
