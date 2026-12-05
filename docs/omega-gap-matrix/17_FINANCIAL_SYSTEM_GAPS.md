# 17 — FINANCIAL SYSTEM GAPS

Ledger integrity, settlement state, reserves, treasury and liquidity

**Generated:** 2026-12-05T09:29:20Z  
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
| Collateral | OWNED DIRECTORY | services/korecollateral owns the family; 379 source mentions, capability verification outstanding |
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
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | PARTIAL | 0 | EXTEND | ENGINEERING |
| G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work | **P0** | CLOSED | 0 | REPAIR | ENGINEERING |
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | **P0** | PARTIAL | 2 | EXTEND | ENGINEERING |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | **P0** | PARTIAL | 2 | REPAIR | ENGINEERING |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | **P0** | PARTIAL | 2 | REFACTOR | HUMAN |
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | **P0** | OPEN | 3 | REUSE | EXTERNAL |
| G-P1-016 — Six unremediated forced-acknowledgement scripts remain | **P1** | CLOSED | 0 | REPAIR | HUMAN |
| G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers | **P1** | CLOSED | 2 | INTEGRATE | ENGINEERING |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | PARTIAL | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P2-006 — PayShap is limited to ZAR 3,000 per transaction and per day | **P2** | CLOSED | 3 | REUSE | ENGINEERING |

## Detail

### G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days

| | |
|---|---|
| Severity | **P0** |
| State | PARTIAL |
| Families | F59 BANK INTEGRATION, F60 PAYMENT RAILS, F64 SETTLEMENT, F92 EVENT PLATFORM |
| Brownfield mode | EXTEND |
| Wave | 0 |
| Blocked by | G-P0-003 |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Wired 2026-12-02 (repo; not yet deployed): MapCallbackIngress() is now called in Program.cs (POST /api/v1/callbacks, POST /api/v1/callback, GET /api/v1/callbacks/{correlationId}) with HmacCallbackSignatureVerifier DI from Callbacks:SigningSecret/CALLBACK_SIGNING_SECRET — absent secret fails closed 503, present-but-short rejected at ctor. ICallbackArchive (SqlCallbackArchive, durable dbo.jpm_callback_archive on Azure SQL, no TTL) is registered and InitializeAsync runs at startup; CallbackUnifierService.ProcessCallbackAsync now archives every non-HTTP-ingress callback before processing (archive-before-ack, archive failure propagates fail-closed; HTTP path skips via archiveCallbackId marker — no double-archive). Both helm charts' ingresses corrected grpcPort/GRPC → httpPort/HTTP; umbrella values.yaml adds optional Callbacks__SigningSecret secretKeyRef (jpm-callback-secrets/CALLBACK_SIGNING_SECRET). 9/9 JPMHandlers.Tests pass incl. 5 new ingress tests (signed→202+archive, unsigned→401 dead-letter, unconfigured→503, GET 200/404). Remaining: image build+deploy, secret provisioning, live ingress dedupe, and the JPMorgan wire contract is still unconfirmed (endpoints deliberately schema-agnostic; RequireAuthorization means JPM must present a korenet-fleet JWT AND X-Signature HMAC).

**Evidence.**

- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Program.cs — MapCallbackIngress() + ICallbackSignatureVerifier + ICallbackArchive registrations
- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Endpoints/CallbackIngressEndpoints.cs — archive-before-2xx, HMAC verify, dead-letter malformed, 503 when secret unconfigured
- KoreNet.JPM.Totality/kore-jpm-callback-unifier/Services/CallbackUnifierService.cs — ArchiveReceivedAsync archives gRPC/internal callbacks (correlationId else callbackId, SHA-256 digest)
- Infrastructure/helm/korenet-umbrella/charts/kore-jpm-callback-unifier/{templates/ingress.yaml,values.yaml} — httpPort + optional signing-secret env
- KoreNet.JPM.Totality/JPMHandlers.Tests/CallbackIngressTests.cs — 5 TestServer tests, 9/9 suite green, dotnet build clean
- Still outstanding: deploy, jpm-callback-secrets/CALLBACK_SIGNING_SECRET provisioning (>=32 bytes, Key Vault-sourced), duplicate-ingress reconciliation on jpm-callback.korenet.cloud

**Impact.** Closed in code: callbacks now have an authenticated, signature-verified HTTP surface with durable SQL archive (no expiry) ahead of any Redis caching. Not closed in production until deployed and the counterparty contract confirmed.

**Remediation risk.** Deploying changes an external counterparty path. The JPMorgan wire contract (path variants, payload schema, JWT expectation) is not in the repo — endpoints are schema-agnostic by design, but owner/counterparty confirmation is required before go-live.

**Done when.**

- Callback payload persisted to a durable store with a retention period set by policy, not a 30-day cache TTL — code done (dbo.jpm_callback_archive), pending deploy
- Callback retrievable by correlation id after the cache would have expired — GET endpoint live post-deploy
- Malformed payload dead-lettered, never 200-ACKed — verified in tests
- Counterparty-visible acknowledgement matches internal persistence — archive-before-ack verified in tests
- Exactly one ingress claims jpm-callback.korenet.cloud, and its backend-protocol matches the port it targets — chart fixed; live dedupe pending deploy

### G-P0-016 — Fabricated write endpoints assert financial outcomes while performing no work

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F94 ADMINISTRATION, F10 KOREPAY, F58 UV VERIFICATION |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** Earlier audits found fabricated financial success responses. Verification-portal persona, transaction orchestration and validation routes now refuse unsupported actions rather than assert compliance, signatures or finality. Audit is wired into CI with a shrink-only baseline (fabricated-write-endpoints-audit.yml, baseline 0). Live edge verified 2026-12-03: anonymous POST /api/v1/payments/initiate -> 401 on superadmin.korenet.cloud and admin.korenet.cloud, and 401 in-pod on korenet-superadmin-dashboard. CLOSED 2026-12-04: image provenance resolved — every live pod serves gunicorn truthful_app:app (dynamic Flask backend, truthful_app.py and truthful_pages.py md5-identical to repo HEAD); the fabricated static activity feed exists only in unserved app.py dead code. Duplicate ingresses removed, failed helm release 'superadmin-dashboard' uninstalled, orphaned default-ns deployment deleted; single canonical backend per tier remains (korenet-akskoreneet umbrella at the edge, korenet-superadmin-dashboard internal). Evidence: docs/omega-gap-matrix/evidence/G-P0-016-image-provenance-20261204.json.

**Evidence.**

- Scripts/audit_fabricated_write_endpoints.py (read-only, AST-based; verified present 2026-09-05)
- services/superadmin-dashboard/app.py — /api/v1/payments/initiate, /api/v1/cards/issue, /api/v1/crypto/trade
- services/verification-portal/app.py — unsupported orchestration and verification actions refuse success
- tests/test_no_fabricated_write_endpoints.py — isolated handler regression tests
- .github/workflows/fabricated-write-endpoints-audit.yml + config/audit/fabricated-write-endpoints-baseline.json (baseline 0, shrink-only) — commit 9a6c8f3755
- Live verification 2026-12-03: POST /api/v1/payments/initiate -> 401 {"detail":"Authentication required"} on superadmin.korenet.cloud, admin.korenet.cloud and in-pod korenet-superadmin-dashboard; repo handlers return unimplemented_write refusal
- Provenance verification 2026-12-04: all live pods run 'gunicorn truthful_app:app'; truthful_app.py md5 d25e6fbe33d9865b132e08f2fe99d22f and truthful_pages.py md5 7c5186d3bb1161ab861ce16e9ba6146c byte-identical to repo HEAD; live /health returns the truthful observability payload; docs/omega-gap-matrix/evidence/G-P0-016-image-provenance-20261204.json

**Impact.** A verification portal fabricating transaction hashes is the most direct contradiction of the estate's purpose.

**Remediation risk.** RESOLVED 2026-12-04: provenance established — the running pods were always the repo-built truthful_app entrypoint (md5-verified against HEAD); app.py was dead code. Original risk note: live and repo behaviour appeared divergent because app.py in the image still carried the fabricated feed while never being served.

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

**Claim.** Code-complete since 2026-09-13 (commit 9d4d48db8b): StandardBankIso20022LedgerAckStore is the DI-registered production store (Program.cs:2351/2553) — durable settlement.payment + settlement.bank_ack writes via FabricDbContext, upsert-per-family idempotency, unknown-UETR acks create ACK_RECEIVED_UNMATCHED payment rows (never dropped), TryGet survives restart. The in-memory ConcurrentDictionary store is no longer DI-registered (unit tests only). 58/58 ack-store tests pass. Deployed: default/korenet-korenet-api runs korenet-api:20261201-282d5a977e — post-dates the 2026-09-13 commit, so the durable store is live. Remaining: observe a real ack row in settlement.bank_ack (requires a live Standard Bank pain.002/pacs.002 or bank poll).

**Evidence.**

- Recorded finding: settlement-payment-tables-empty-no-producer (verified live 2026-09-04)
- KoreNet.API/Services/StandardBankIso20022LedgerAckStore.cs + IStandardBankIso20022AckStore.cs — durable ledger store, DI-registered at Program.cs:2351 and :2553 (duplicate, harmless)
- KoreNet.API/Controllers/StandardBankIso20022Controller.cs:135,156 — pain.002/pacs.002 webhooks call UpsertAck + StandardBankBankAckPersister (dedupes via raw_payload_hash)
- Tests: KoreNet.API.Tests/StandardBankIso20022LedgerAckPersistenceTests.cs — 58/58 pass incl. restart-survival, unknown-UETR unmatched, non-UUID UETR, per-family idempotency
- 2026-12-03 deployment: KoreNet.API image 20261203-f65f0b4271 rolled out to the four primary API deployments (2/2 ready each). The new core-ledger write path is present behind authorization; this is a producer-path milestone but not yet payment/bank_ack closure because no real bank ack or owner-approved ledger posting has been observed.
- 2026-12-05 verification: edge deployment default/korenet-korenet-api (api.korenet.cloud, image 20261204-bd53938913) carries STANDARD_BANK_ISO20022_LIVE=1, STANDARD_BANK_H2H_ARMED=true, STANDARD_BANK_ARMED=true. STANDARD_BANK_WEBHOOK_SECRET is provisioned nowhere (KV koreconfigsa checked) — the push path fails closed 401 by design; the poll path needs no webhook secret. Dual-writer dedupe VERIFIED safe: UpsertAck (EF) and StandardBankBankAckPersister (raw SQL) emit identical SHA-256 lowercase-hex payload hashes and same message_type, so the persister's WHERE NOT EXISTS matches the EF row and inserts nothing — no double-write on one webhook. Non-UUID UETR rejection confirmed correct per ISO 20022 (UETR is defined as UUID). Remaining is purely external: one owner-approved Standard Bank dispatch so a real pain.002/pacs.002 or poll lands an ack row.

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
- Write-path remediation verified 2026-12-05: NostroAccountIntegrity rejects WF-SPV-* placeholders and non-digit account numbers; IsReconciled/LastReconciliationDate are insert/update-immutable; MarkReconciledAsync is the only flag-setter, gated by AutonomyLatch + statement reference. NEW 2026-12-05: migrations-sql/nostro-integrity-constraints.sql adds NOT VALID CHECK constraints on fabric.nostro_accounts — bank-issued digit-only account_number and is_reconciled=>=last_reconciliation_date — closing the raw-SQL bypass-writer hole at the store (constraints reject all new/updated rows immediately; existing 408 rows grandfathered until the gated data-repair runbook quarantines them, after which they can be VALIDATEd).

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
| State | PARTIAL |
| Families | F65 RECONCILIATION, F59 BANK INTEGRATION, F91 DATA PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 2 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Bridge built AND deployed 2026-12-03 (commit 5bce21c79a): producers emit full-fidelity BankStatementIngest messages (source_sha256 over raw received bytes, period dates, booking_date/end_to_end_id/bank_reference/remittance per entry); KoreNet.Ops.Workers hosts BankStatementBridgeWorker consuming banking-rail-events -> IngestBankStatementRequest -> korenet-azuresql-host:8081 with RecordCollectionAttempt + dead-letter/abandon discipline. DEPLOYED: SB subscription korenet-ops-bank-statement-bridge on korenet-servicebus-premium/banking-rail-events; korenet-ops-ops-workers rolled to korenet-ops-workers@sha256:93c4ff74 (logs: 'BankStatementBridgeWorker listening on banking-rail-events/korenet-ops-bank-statement-bridge -> http://korenet-azuresql-host:8081'); bank-ledger-puller CronJob on bank-ledger-puller@sha256:e491bfcb, manual job Completed cleanly (ingested:0 — honest, no bank channel delivers yet). Remaining: first real bank-originated statement — still requires owner-side bank material (KSSCP 46 bindings PROVISIONED_AWAITING_ENDPOINT, SFTP/EBICS credentials pending). Original finding: the previously recorded claim - that no statement table exists - missed settlement.inward_statements and settlement.inward_statement_entries (41-schema estate, properly modelled with raw_payload_hash/evidence_ref provenance) — both hold ZERO rows; inward-confirmation-ingestor does write them (traffic issue, not missing producer). Every is_reconciled flag in the estate therefore remains self-asserted.

**Evidence.**

- Recorded finding: vault-balances-are-not-bank-funds (verified live 2026-09-04)
- korenet_infrastructure/banking_rails/bank_ledger_ingestion.py — ingestion is faithful but has no live source feeding it
- Live re-measure 2026-09-07: information_schema scan across all 41 non-system schemas returns exactly two statement tables, settlement.inward_statements and settlement.inward_statement_entries, both count(*) = 0
- Full producer-path audit 2026-12-03: a SECOND statement store exists — src/KoreNet.AzureSql BankStatement/BankStatementEntry/BankStatementCollection (KoreNetSqlDbContext DbSets, migration 20260921020524, gRPC IngestBankStatement/GetBankStatement/ListStatements/FindEntryByUetr/RecordCollectionAttempt in korenet_data.proto, idempotent on (BankBic, StatementId)) — and NO client anywhere in the repo calls the ingest RPC
- Existing pipelines (bank_ledger_ingestion -> banking-rail-events Service Bus topic, h2h_statement_channel MT940/camt.053, standard_bank/csob_sk collectors, KSSCP feed sweep 46 bindings all PROVISIONED_AWAITING_ENDPOINT, Correspondent MirrorStatement store, inward-collector -> ICI) all write elsewhere — none reach either statement store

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
- 2026-12-03 deployment: POST /api/universal/ledger/post is live behind authorization and the Service Bus core-ledger-entries topic plus universal-settlement-oracle subscription now exist. This establishes a candidate canonical write/fanout path, but convergence is not proven: no owner-approved financial write was executed and the legacy divergent stores remain populated.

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
- Full per-bank audit 2026-12-03 (config/banking/rails-credentials-audit.md + cronjob SPC mappings): Standard Bank H2H is the provisioned-pattern reference (KV STANDARD-BANK-* -> SPC + dedicated CSI secret-provider-standardbank.yaml -> sb-edge allowlisted egress); Capitec best-covered; FNB/Absa/Nedbank/Investec/TymeBank/BankZero PARTIAL (client-id/secret only, endpoint registry defaults); Stanlib + EFG LU + Morgan Stanley/ABN AMRO/Clearstream/Euroclear/Aceudo placeholders REPLACE_ME; CSOB-SK SFTP/EBICS/FTPS mapped but values pending (private-key path incomplete); SGBD BH has no SPC/KV mapping or feed binding at all; ~20 US/international stubs unmapped
- KSSCP feeds.v1.json: 46 bank bindings ALL PROVISIONED_AWAITING_ENDPOINT — no bank-side channel material delivered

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
| State | CLOSED |
| Families | F64 SETTLEMENT, F13 KORECOMPLIANCE |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** RESOLVED: all six named scripts no longer fabricate a counterparty acknowledgement. absa_treasury_mj_laas_100m_gfo, absa_treasury_mj_laas_30m_gfo, comprehensive_forced_operations and wells_fargo_cottonwood_title_500m_gfo were converted to hash-bound offline proposal adapters (no execution capability, no ack literals). absa_uganda_treasury_transfer_150k_usd_joel_cox now records ack_type UNVERIFIED with every ack detail already UNVERIFIED; hamilton_150m_kip_resync now reports funds_credited/funds_spendable as NOT_EVIDENCED, matching its own _w12_defabricate convention. Both removed from tests/test_no_fabricated_bank_acknowledgements.py UNREMEDIATED.

**Evidence.**

- tests/test_no_fabricated_bank_acknowledgements.py — burn-down list no longer contains any of the six
- services/shared/bank_acknowledgement_guard.py — the fail-closed guard to apply
- Scripts/convert_offline_financial_proposals.py + docs/omega-gap-matrix/REMAINING_INPUT_BLOCKERS.json — the conversion path used for the four non-compiling scripts

**Impact.** They cannot run today, but they remain in the tree as a template for the exact defect the guard exists to prevent.

**Remediation risk.** None outstanding — no deletion was required; scripts were de-fabricated in place or already converted to offline proposal adapters.

**Done when.**

- None of the six named scripts appears in tests/test_no_fabricated_bank_acknowledgements.py UNREMEDIATED and none matches FABRICATION_PATTERN

### G-P1-001 — Vault reservation is not wired into the direct ISO 20022 bank controllers

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F05 KOREVAULT, F60 PAYMENT RAILS, F64 SETTLEMENT |
| Brownfield mode | INTEGRATE |
| Wave | 2 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** TreasuryReservationService is a correct two-phase service (SELECT FOR UPDATE, idempotent on (IdempotencyKey, RequestHash), TTL expiry). It is called by TreasuryReservationsController, TreasuryWebhookController and SettlementRelayService (Prepare+Commit, verified 2026-09-05). It is not called from the FNB / Standard Bank / ABN AMRO dispatch paths. RESOLVED 2025-12-03 (commit b1bd1f0fff): all four direct ISO 20022 dispatch paths now reserve.

**Evidence.**

- `KoreNet.API/Services/TreasuryReservationService.cs`
- KoreNet.API/Services/SettlementRelayService.cs:193-194 — PrepareReservationAsync + CommitReservationAsync
- Measured 2026-09-05 by Scripts/omega_gap_matrix/verify_p0_claims.py
- b1bd1f0fff: FNB/StandardBank/Capitec orchestration services already wired (prior waves, verified); AbnAmroApiService.InitiateAsync now calls ReserveAsync before any network I/O, releases on failure, resolves commit/release on polled bank status (ACCC/SETTLED->commit, RJCT/DECLIN->release, ambiguous->stays reserved). Fail-closed via AbnAmroApi:RequireReservation (default true), 72h TTL parity. 20/20 AbnAmro + 78/78 Iso20022 tests green.
- Residual: paymentId->reservationId mapping is in-memory (pod restart loses it; reservation stays RESERVED until TTL sweep — funds held not lost); reserved amount comes from request field not pain.001 XML (future hardening: cross-check).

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

**Claim.** Root cause identified 2026-12-03: there is no korenetprod NAMESPACE — 'korenetprod' is the AKS resource group/cluster identity. The real duplication is default<->korenet on akskoreneet: default holds a stale REVISION-1 helm release 'korenet' from 2026-04-14 never uninstalled, while korenet is the ArgoCD-managed umbrella (installed 2026-10-20, ApplicationSet korenet-umbrella-multicluster). Duplicated firing pairs confirmed live: credit-settlement (*/15 both), credit-reconciler (*/10 both), lick-autofix TRIPLE-firing (default + two korenet copies). Inverted ownership: default/korenet-ledger-monitor runs the real ledger_monitor.py while the korenet twin is an exit-0 stub. The recorded pay-recon 'mutating POST + || true' object does NOT exist live or in repo — repo copy is a suspended health-check GET. One real || true success-masker WAS found and fixed: sentinel-trigger-checks-cronjob.yaml ran sentinel_trigger_checks.py || true, hiding T01-T04 security findings — exit code now propagates (manifest fix committed; apply is owner-gated).

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (2026-08-14)
- Live analysis 2026-12-03: helm list -A shows default fleet rev1 2026-04-14 vs korenet rev3+ 2026-10-20 ArgoCD-managed; 78 cronjobs enumerated, duplication matrix built
- deploy/k8s/sentinel/sentinel-trigger-checks-cronjob.yaml — || true removed from sentinel_trigger_checks.py invocation (exits 1 on T01-T04 findings)
- Owner decision needed: uninstall/suspend stale default-ns helm release 'korenet' — resolves all default<->korenet duplication but default-only jobs (broker-bridge-sync, lick-key-sync, crm-crypto-reconciliation, intel/omega jobs) target default-ns resources and must be verified first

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
| State | CLOSED |
| Families | F60 PAYMENT RAILS, F63 CLEARING |
| Brownfield mode | REUSE |
| Wave | 3 |
| Blocked by | nothing |
| Tier cap while open | TIER 8 OMEGA ULTRA |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** PayShapController declares dailyLimitZar=3000 and perTransactionLimitZar=3000. RESOLVED as correct-constraint documentation: enforcement verified in committed code.

**Evidence.**

- `KoreNet.API/Controllers/PayShapController.cs:157`
- PayShapService.cs:26,65-67,82-83,109-110 — MaxTxnAmountZar=3000m, ArgumentException above limit
- Workers/Rails/PayShapRailProvider.cs:22,53-55,67-76 — CanHandle refuses >R3,000 ZAR so over-limit value falls through to the next rail; explicit PayShap instructions fail visibly
- MovementOrchestratorWorker.cs:179-189 + TransferRailRoutingService.cs:36-49 — CanHandle-gated selection, unmatched transfers DLQ not PayShap
- Caveat: dailyLimitZar is declared metadata only — no cumulative daily tracking exists; per-transaction enforcement satisfies the stated validation.

**Impact.** Any treasury-value proposal routed over PayShap is off by roughly six orders of magnitude. The Standard Bank H2H on-us book transfer is the correct rail for that value band.

**Remediation risk.** None — this is a correct constraint that must be respected, not removed.

**Done when.**

- Rail selection logic rejects PayShap above the declared limit
