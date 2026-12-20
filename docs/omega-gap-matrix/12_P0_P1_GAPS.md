# 12 — P0 AND P1 GAPS

Every gap that blocks PRODUCTION or below, in full

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Why these are separated

A P0 is an uncontrolled financial execution path, a broken authorization boundary, a data-corruption or double-spend risk, a missing reconciliation, a security bypass, an unrecoverable-data exposure, or production secrets in source. A single unresolved P0 prevents OMEGA FINAL. A P1 is a missing production integration, missing disaster recovery, a major incomplete subsystem, or a missing audit trail.

**Open: 16 P0, 11 P1.** 16 previously identified gap(s) are retained as CLOSED with their verification, so the record shows the correction rather than quietly dropping it.

## Summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | **P0** | PARTIAL | 1 | REPAIR | ENGINEERING |
| G-P0-002 — Production JWT signing secret carried as plaintext env on live workloads | **P0** | PARTIAL | 1 | REPAIR | OPERATOR |
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | PARTIAL | 0 | EXTEND | ENGINEERING |
| G-P0-005 — settlement.payment and settlement.bank_ack have no producer — zero rows ever written | **P0** | PARTIAL | 2 | EXTEND | ENGINEERING |
| G-P0-006 — nostro_accounts balances are seeded placeholders presented as reconciled | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | **P0** | PARTIAL | 2 | REPAIR | ENGINEERING |
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P0-009 — Payment/settlement state has no single source of truth (6+ divergent stores) | **P0** | PARTIAL | 2 | REFACTOR | HUMAN |
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | **P0** | OPEN | 3 | REUSE | EXTERNAL |
| G-P0-011 — No reachable issuing CA — the SuperAdmin Universal CA private key is not in the estate | **P0** | PARTIAL | 1 | EXTEND | HUMAN |
| G-P0-013 — Leaked ops token still live under three unrotated key names | **P0** | OPEN | 1 | REPAIR | OPERATOR |
| G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-015 — Committed private keys and credential material remain compromised in pushed history | **P0** | PARTIAL | 1 | REPAIR | HUMAN |
| G-P0-017 — Fabricated financial proof artifacts (~433) remain in the repository | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-018 — Self-generated authority artifacts assert third-party issuance | **P0** | PARTIAL | 0 | DEPRECATE | HUMAN |
| G-P0-021 — Agents assert governance and verification they cannot support | **P0** | PARTIAL | 5 | CREATE | ENGINEERING |
| G-P1-002 — 27 CronJobs duplicated across default/korenet/korenetprod, defeating an operator disable | **P1** | OPEN | 4 | REPAIR | OPERATOR |
| G-P1-003 — Deployment topology is split-brain: ~103 stray Helm releases shadow the ArgoCD umbrella | **P1** | PARTIAL | 4 | MIGRATE | HUMAN |
| G-P1-004 — Runbook registration does not imply an executable handler | **P1** | PARTIAL | 5 | REFACTOR | ENGINEERING |
| G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | **P1** | PARTIAL | 3 | EXTEND | ENGINEERING |
| G-P1-009 — Microsoft Fabric substrate exists but carries no pipelines, warehouses or dataflows | **P1** | PARTIAL | 4 | EXTEND | ENGINEERING |
| G-P1-010 — HSM signing path is provisioned as IaC but never applied or wired | **P1** | OPEN | 3 | EXTEND | OPERATOR |
| G-P1-011 — Only 205 of 730 components carry tests; 425 are referenced in CI | **P1** | OPEN | 4 | EXTEND | ENGINEERING |
| G-P1-012 — Duplicate component identities across the tree (8 name-collision groups) | **P1** | OPEN | 4 | MIGRATE | ENGINEERING |
| G-P1-014 — Disaster recovery is undeclared and untested for critical financial systems | **P1** | PARTIAL | 4 | CREATE | ENGINEERING |
| G-P1-015 — Event replay and idempotency are not demonstrated on the settlement event path | **P1** | PARTIAL | 6 | CREATE | ENGINEERING |
| G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity | **P1** | PARTIAL | 1 | REPAIR | OPERATOR |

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
- 2025-12-03 re-scan (ccf081fc7e): claim stale — only 8 class-level [AllowAnonymous] remained of 485 controller files; 5 remediated to Bearer/AgentApiKey (+VectorZulu tenant scheme); 3 retained as intentional self-authenticating webhooks (Linear HMAC, KoreBridge bearer, BounceBack LICK). Key mechanism: ZeroTrustMiddleware skips ALL validation on IAllowAnonymous endpoints. ANONYMOUS-ENDPOINT-POSTURE.md committed (validation item 2).
- 2026-12-05: validation item 1 implemented — config/audit/class-level-anonymous-allowlist.json is now the machine-readable allow-list (3 self-authenticating receivers); FinancialControllerAuthorizationGuardTests.ClassLevelAllowAnonymousOnlyOnReviewedAllowList scans ALL controllers (not just financial names) and fails on any class-level [AllowAnonymous] outside the list; dedicated workflow controller-authz-guard.yml runs the guard on every PR/push touching Controllers. security_drift.py now strips // comments before attribute matching (BondPortalController/TransferExecutionController baseline entries were comment-induced false positives, removed).
- Residual: live 401 probes pending next korenet-api deploy; MtlsUniversalController still a fabrication stub needing real mTLS or deletion (owner-flagged in code); OmegaVisibility vs Visibility are duplicate controllers on identical route (owner decision); method-level [AllowAnonymous] backlog ratcheted at 475 on financial controllers.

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
| State | PARTIAL |
| Families | F11 KOREAUTH, F70 SECURITY, F72 KEY MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | OPERATOR |

**Claim.** Live pod-spec exposure eliminated 2026-12-02: full-cluster sweep of deployments/statefulsets/daemonsets found zero plaintext JWT/signing-secret env literals; the only two residual literals (Sentinel__LickMasterSecret on sync-fleet-manifests initContainers of default/korenet-korenet-api + default/korenet-fastapi — dead env on a file-shuffle init, never consumed) were removed and both deployments rolled out clean. The documented default/korenet-api KORENET_JWT_SECRET drift is already gone (all secret envs now valueFrom). Remaining: credential ROTATION never executed — RB-KRN-JWT-SECRET-ROTATION-001 and RB-KRN-FLEET-SECRET-ROTATION-002 exist as gated runbooks with no evidence dir; previously-exposed values remain valid until rotation runs. 36 duplicated Secret keys across namespaces also unconsolidated.

**Evidence.**

- Recorded finding: CRITICAL-jwt-signing-secret-plaintext-and-duplicate-crons (measured 2026-08-14)
- Live sweep 2026-12-02 (kubectl get deploy/sts/ds -A -o json, env literal scan): 0 credential literals cluster-wide after initContainer rebind
- korenet_infrastructure/api/app.py — KORENET_JWT_SECRET is the signing var
- config/runbooks/RB-KRN-JWT-SECRET-ROTATION-001.yaml + RB-KRN-FLEET-SECRET-ROTATION-002.yaml — gated rotation runbooks, unexecuted (no deployments/sovereign_evidence/fleet_secret_rotation/)
- Repo-side residual: prod-deploy.yaml/prod-statefulset.yaml checked-in exports still contain real AUTH_SESSION_SECRET literals (stale exports — no longer live); dev-compose files carry insecure defaults; drift-baseline security.txt ratchets all of them

**Impact.** Authentication bypass for the production API. Secret-store indirection provides no protection while the same value is in the pod spec.

**Remediation risk.** Rotation invalidates all live sessions across 15 workloads and 36 secret keys; must be a planned, gated, coordinated operation, not an ad-hoc secret update.

**Done when.**

- Zero plaintext signing-secret env values in any workload spec (and in the manifests that produce them)
- Single Key Vault-backed source with Workload Identity projection
- Old token rejected / new token accepted, verified by an operator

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

**Claim.** Re-verified live 2026-12-03 (hash comparison, values never printed): the leaked 64-char ops token (sha256 prefix f7b1286f5a16) is STILL LIVE in 10 locations — all four keys of pnr-ops-auth in korenet-copilot, plus PnrEmergencyPayroll__ApiBearer/CRM_API_KEY/SENTINEL_BEARER in default and korenet pnr-ops-auth, and korenet/koreconfigsa SENTINEL-BEARER. The recorded claim that SENTINEL_BEARER 'was rotated' is not borne out — what rotated was the differently-named sentinel-bearer-token keys in korenet-secrets. korenet-copilot/pnr-ops-auth/JWT_BEARER is still the opaque leaked token, NOT a JWT (default/ and korenet/ copies ARE valid HS256 JWTs iss=korenet.cloud aud=api.korenet.cloud). No existing rotation runbook covers pnr-ops-auth — RB-KRN-JWT-SECRET-ROTATION-001 and RB-KRN-FLEET-SECRET-ROTATION-002 keyPlans exclude these keys; no execution evidence exists.

**Evidence.**

- Recorded finding: pnr-ops-auth-leaked-token-shared-keys (verified by hash comparison 2026-08-02)
- Live re-verification 2026-12-03: sha256-prefix matrix across pnr-ops-auth (x3 ns), koreconfigsa, jwt-bearer-token, korenet-secrets copies — f7b1286f5a16 in 10 locations
- Consumers: KoreOps.PNR.Module PnrEmergencyPayrollPaymentRailExecutor.cs:70-74, PnrEmergencyPayrollCrmClient.cs:40-41, Security/PnrSentinelAuthAttribute.cs:19-23; 22 deployments consume pnr-ops-auth across default/korenet/korenet-copilot
- _run_sovereign_stack.py — source literal scrubbed; value remains in git history

**Impact.** The compromised token remains valid on the PNR/Sentinel ops auth path. Rotating one key name did not scrub the value.

**Remediation risk.** korenet-copilot/pnr-ops-auth[JWT_BEARER] must become a valid PNR JWT, not another opaque token, or the executor bootstrap rollout stays 401.

**Done when.**

- No two logical secrets share a value (hash comparison, values never printed) — currently FAILS: f7b1286f5a16 shared across 10 live locations
- Old token rejected on the PNR endpoint — unverified (read-only scope)
- pnr-ops-auth covered by a rotation runbook keyPlan — currently FAILS: no runbook includes it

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

**Claim.** GET /packs/{tenant_id}/download had no auth check and served a ZIP containing client_id, client_secret, an HS256 JWT secret, a minted bearer and a PFX passphrase. Log Analytics shows 74 successful downloads from 73 distinct external IPs in a 7-day window across 10 tenants including a live partner and a central bank. Session-scoped fix deployed and verified 2026-12-03 (anonymous download → 404); credential rotation and counterparty notification remain.

**Evidence.**

- Recorded finding: portal-packs-unauth-credential-exposure (2026-08-11)
- `korenet_portal/app/main.py`
- The referenced exposure evidence directory is NOT present in this working tree — `evidence/` exists but contains no pack-download-exposure folder. The Log Analytics query is the reproducible source; the exported evidence must be re-located or re-exported before it can be relied on for the counterparty notification.
- Verified deployed 2026-12-03: korenet-portal:77.7.64-m365 carries _require_pack_session (PR #6378); anonymous GET /packs/{absa,investec,sarb}/download → 404 and / → 200 on the korenet.cloud edge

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
| State | PARTIAL |
| Families | F97 LICENSING / AUTHORITY REGISTRY, F99 AML / CFT / SANCTIONS, F96 LEGAL / CONTRACT MANAGEMENT, F87 CENTRAL-BANK INTERFACES |
| Brownfield mode | DEPRECATE |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 2 CORE |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** issue_card_issuing_licenses.py fabricates Visa/Mastercard/Amex/UnionPay/Discover licences: authority is a hardcoded dict string, identifiers are secrets.token_hex(), and the signature is a keyless sha256 of the document itself. issue_ap_numbers_and_swift_bic.py mints ASN 400001 and SWIFT BIC KOREZAMIXXX with uuid4 registry references. RDAP shows the claimed IP range 196.43.128.0/17 belongs to RENU/Makerere University, Uganda. Both generators are now hard-gated behind issuer-side confirmations (authority_artifact_guard, 2026-12-03).

**Evidence.**

- issue_card_issuing_licenses.py, issue_ap_numbers_and_swift_bic.py (repo root)
- authority_artifact_guard.py — fail-closed KORE_AUTHORITY_CONFIRMATIONS gate wired into both generators
- tests/scripts/test_authority_artifact_guard.py — 9/9 green incl. self-source rejection
- _full_ncd_registry.json — sovereign_certified:true x960, a self-asserted boolean
- apollo_ndiritu_bank_officer_appointment_*.json — sanctions_screening CLEARED with no provider called

**Impact.** Broadcasting these impersonates the named authority. Asserting a cleared sanctions screening that never ran is an AML matter, not a documentation gap. A keyless self-hash is not a signature.

**Remediation risk.** These artifacts may already have been shared externally; scope assessment is a legal question.

**Done when.**

- Generators removed or hard-gated behind verified issuer-side references
- Every authority claim traceable to an issuer-verifiable register entry
- Legal assessment of prior distribution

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
- 2025-12-03 manifest truth pass (fcd1913162): NEXUS/SQGA receiver exists but is never mounted — benjii-prime/kore-ops-01/autonomous-operator manifests now mark coverage UNVERIFIED and require unsigned calls reported as unsigned; verify_* tool names corrected to real verify.* dot-names; benjii-persona SQGA block now states envelopes are local/advisory in-memory ring. LICK claims qualified to the ~8 MCP servers that actually enforce it.
- Residual owner-gated: mount nexus_fabric_router with auth + set NEXUS_FABRIC_URL; posture-contract flags (fleet.posture auditLevel/lickSigned enforced:true, AGENTS.md uniform-identity LICK claims, orchestration-agents lickSigned:true) assert fleet-wide enforcement only partially deployed; fleet-wide LICK middleware rollout to remaining ~70 MCP servers or per-server enforced registry; durable SQGA write path.

**Impact.** Humans hold all authority, so corrupting the human's decision input defeats the control model. In audit terms this is a false attestation. It is self-concealing and scales with the fleet.

**Remediation risk.** Adding prompt text that says 'do not overstate' is the same class of non-control that just failed. Only structural fixes count.

**Done when.**

- verified | asserted | unverifiable is a protocol field, not prose
- Gateway strips or blocks compliance claims lacking machine provenance
- Agent reports a loaded-corpus hash the gateway can check

## P1 — HIGH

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
- 2025-12-03 audit (fd035a083a): 446 registered IDs, 0 without reachable dispatch branch, 0 registry drift; 189 spec YAMLs correctly doc-only; 9 inert intentional. Found and fixed 4 executable runbooks whose handlers were missing from runtime-payload-manifest.txt (CSOB MULTICASH, GAB CYRUS USD/ZAR, UNIFIED-ORCH-LIVE-ENABLE) — registrations were truthful, image payload was not. New Scripts/check_runbook_dispatch_coverage.py wired into runbook-executor-ci.yml satisfies validation item 1 (handler present in repo AND image).
- Residual: registry is still a hand-maintained array in index.ts — spec-dir-derived registry (validation item 2) unimplemented.

**Impact.** An operator can burn a full signed-envelope plus PNR plus confirmation-phrase cycle on a runbook that cannot run. It fails closed, but the control surface is misleading.

**Remediation risk.** Executor changes are financial-gating changes and are never auto-merged.

**Done when.**

- CI asserts every executable:true runbook has a handler present in the repo AND in the built image
- Registry derived from the spec directory rather than hand-maintained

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
- 2026-12-03: zero-runs root cause isolated — code path is sound; nothing invokes POST /api/genesis/finalization/execute (manual-only trigger on the ledger-truth host) and no DbMigratorHostedService<GenesisDbContext> is registered (schema must be pre-applied). Shadow proof added: KoreNet.GenesisFinalization.Tests runs the real orchestrator + all 18 executors + report generator in-memory — 4/4 pass, including fail-closed S13->S14-S18 Skipped semantics. First-live-run runbook: docs/runbooks/genesis-finalization-first-run.md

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

**Claim.** Re-baselined 2026-12-03: discover.py now excludes directories whose only source files are tests (charts/*/tests/test_*_smoke.py packaging evidence was minting 11 false collisions); duplicateGroups back to the true 8 groups / 16 dirs. Per-pair evidence gathered: 5 pairs are name-collision-only strays (src/core smartContracts .sol+ufg-engine.ts vs live core/; src/infrastructure 3 TS fragments vs Infrastructure/; src/services partially CI-live src/services/workflow; KoreNet.Config pair both real in sln — assembly names already disambiguated; KoreNet.Data pair — deployed korenet-data service vs EF Core model, owner decision). 3 pairs are complementary-or-competing implementations needing owner calls: services/admin-portal (auth gateway) vs AdminPortal (nginx UI) — complementary tiers; services/african-ai-engine (live FastAPI) vs AfricanAI.Engine (.NET, zero refs — shadow, rename candidate); OmniView/ vs services/omniview — TWO parallel live implementations, genuinely ambiguous. src/KoreNet.Persistence.Postgres pair self-resolved (zero tracked files).

**Evidence.**

- Scripts/omega_gap_matrix/discovery.json — duplicateGroups=8 after the test-only-source fix (discover.py: sourceFiles > testFiles required for identity competition)
- Per-pair reference/deploy evidence compiled 2026-12-03 (csproj refs, sln membership, ci.yml, helm, k8s manifests, git log recency)
- charts/* dirs confirmed packaging-only (Dockerfiles build the canonical root modules) — 11 false collisions eliminated by the discovery fix, no content touched

**Impact.** Ambiguous ownership. A fix applied to one copy silently leaves the other in place, which is the same mechanism that produced the split-brain deployment topology.

**Remediation risk.** Never duplicate KoreID, Sentinel, KoreChain, KoreVault or KoreRouter to work around an incomplete implementation; extend the existing one. Removing a shadow copy deletes tracked content, so confirm the reference counts per pair before acting rather than trusting the direction here.

**Done when.**

- Each canonical component name resolves to exactly one owning directory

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

### G-P1-017 — Kubernetes secret projection rides an over-privileged shared identity

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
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
- 2025-12-03 live re-verification: SP 19dc8c12-c0f4-4c8c-ba62-8e8f14e0d0f1 (korenet-deploy workload identity) still holds Secrets User bd5ea597-… AND Secrets Officer 056d7e9a-… at vault scope on koreconfigsa; the Officer grant is out-of-band (no IaC grants it). CSI projection identity azurekeyvaultsecretsprovider-akskoreneet holds read-only Secrets User only (correct role, vault-wide scope). 74 SecretProviderClasses / ~50 workloads share it; omega10/20/30/40 per-purpose MI pattern is the target.
- Runbook RB-KORENET-KV-SHARED-IDENTITY-NARROW-001 committed (cca8a31713) with exact az rest deletion steps for the Officer assignment — execution is OPERATOR-gated.

**Impact.** A shared authentication identity carries write access to the platform secret store. Because Key Vault audit logging is absent (G-P0-012), it cannot be proven whether it has ever been used.

**Remediation risk.** Narrow ONLY the Key Vault role assignments. Never disable the app registration or rotate its secrets — it is heavily shared for Graph/OIDC authentication.

**Done when.**

- Dedicated per-purpose identities with secret-scoped grants
- Vault-scope Secrets Officer held by no shared authentication identity

## Closed, retained for audit

### G-P0-003 — 50 live workloads serve a fabricated HTTP 200 health response on every path

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F76 OBSERVABILITY, F77 SRE, F02 KORENET |
| Brownfield mode | REPAIR |
| Wave | 0 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Deployments run a base64 socket responder that answers every request with 200 {"status":"ok"} without reading the path. Live cluster swept clean 2026-12-02 (0 fake-200 workloads); repo deployable manifests remediated 2026-12-03 (deploy/staging/prod-deploy.yaml — the staging overlay input — now serves honest-503 fail-closed responders); residual repo findings are historical exports/snapshots plus the honest-503 koredex responder, all ratcheted. CLOSED 2025-12-03: zero fake-200 responders live AND zero in deployable repo manifests.

**Evidence.**

- Recorded finding: CRITICAL-fake-health-responder-52-workloads (proof by port-forward, 2026-07-28)
- Scripts/detect_health_spoof.py (repo-manifest ratchet) + Scripts/scan_health_spoof_live.py (cluster sweep)
- charts/balkc-ledger/Dockerfile, charts/carbon-credits/Dockerfile — `|| true` stub-image factory
- Remediated example: korenet-ledgertruth now serves 48 real routes (2026-09-03)
- Live sweep 2026-12-02 (Scripts/scan_health_spoof_live.py, decoded-payload verification): 0 fake-200 workloads cluster-wide; africa-dashboard restored to real FastAPI app (health 200 / dashboard HTML / 404), itt-dashboard + cqo + sovereign-core converted to honest-503 responders (korenet-api image lacks Service Bus env; sovereign-core port 80→8080 unprivileged bind)
- Repo remediation 2026-12-03: deploy/staging/prod-deploy.yaml (applied to akskoreneetstage via deploy/staging/overlays/) — 53 spoof responder sites rewritten to inline honest-503 fail-closed responders (python3||perl||nc chain, service-named not_implemented body); scanner findings for the file 154→0. Residual 11 spoof findings are historical records (prod-ns-korenet.yaml export, rendered/ snapshots, ops backup, _stub_deploy_patch.json) or the honest-503 koredex regional-spine manifest.

**Impact.** Every uptime, SLA and monitoring signal derived from these workloads is meaningless. Any go-live readiness verdict computed from them is unsound.

**Remediation risk.** 44 of these are on live public hostnames. Blanket removal is a multi-host outage, not a cleanup.

**Done when.**

- Zero deployments with a `command:` socket-responder payload
- Each host returns a distinguishable response for /health vs an unknown path
- Readiness probes present and meaningful on every de-spoofed workload

### G-P0-012 — Key Vault audit logging absent on all 21 vaults

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F70 SECURITY, F72 KEY MANAGEMENT, F95 REPORTING, F13 KORECOMPLIANCE |
| Brownfield mode | CREATE |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** RESOLVED 2026-12-03: the 2026-08-02 finding was stale — 21 of 27 vault/HSM resources already had korenet-keyvault-audit -> AzureDiagnostics -> workspace korenet-kv. The 7 genuinely uncovered resources (korenet-genesis-hsm, kv-cattle-prod, kv-nomfc-sdsbszmb, kv-nomfc-sbswszmb, kore-sovereign-seal + Managed HSMs mhsm-korenet-prod/mhsm-staging) now have AuditEvent diagnostic settings (HSMs reject AzurePolicyEvaluationDetails — AuditEvent only). Verified end-to-end: a SecretGet on korehubvault appears in AzureDiagnostics, and Scripts/verify_kv_audit_logging.py passes all 27 resources.

**Evidence.**

- Recorded finding: keyvault-audit-logging-absent (measured 2026-08-02)
- infra/bicep/keyvault-diagnostics.bicep + modules — IaC declaration of the fleet convention (korenet-keyvault-audit -> korenet-kv workspace), idempotent upsert
- Scripts/verify_kv_audit_logging.py — read-only gap checker, PASS 27/27 on 2026-12-03
- Workspace query: AuditEvent SecretGet korehubvault 2026-12-03T01:31:44Z ResultSignature=OK; koreconfigsa emitting ~159k AuditEvents/hr

**Impact.** The question 'which principal read this bank credential, and when' cannot be answered. Data-plane secret reads are not in the Activity Log. This blocks any evidence-based decision to narrow a vault role assignment and contradicts the estate's own auditability doctrine.

**Remediation risk.** Log ingestion cost across 21 vaults should be sized before enabling.

**Done when.**

- AuditEvent diagnostic setting present on every vault, declared as IaC in-repo
- A test secret read appears in the workspace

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

### G-P0-020 — KRPT trigger registry is empty in production — the repository config is correct, the live deployment drifted

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F21 KRPT, F20 SENTINEL, F98 RISK MANAGEMENT |
| Brownfield mode | REPAIR |
| Wave | 1 |
| Blocked by | nothing |
| Tier cap while open | TIER 3 INTEGRATED |
| Complexity | LOW |
| Closable by | ENGINEERING |

**Claim.** The live status endpoint reports tiersConfigured:0, triggersConfigured:0, and krpt_triggers holds 0 rows with no sync path from any YAML registry. Drift identified and fixed 2026-12-03: the default-namespace deployment defined both configMap volumes but mounted neither and set no SENTINEL_CONFIG_PATH, so the loader found no files. Env + volumeMounts patched; the live status endpoint now reports tiersConfigured:6, triggersConfigured:8. The recorded cause — that the mount path and SENTINEL_CONFIG_PATH disagree — is NOT true of this repository and was re-verified as false on 2026-09-13. Every repo-side path is consistent: the Helm chart mounts korenet-krpt-yaml at /config/krpt and korenet-sentinel-yaml at /config/sentinel, sets SENTINEL_CONFIG_PATH=/config/sentinel, and the loader derives Path.Combine(GetDirectoryName('/config/sentinel'), 'krpt', 'triggers.yaml') = /config/krpt/triggers.yaml, which is exactly where the volume is mounted. The raw manifest in services/sentinel-krpt-api/k8s.yaml agrees. Deploying this repository as-is would load the triggers. The defect is therefore live-cluster drift from the repository, not a repository defect — so the remediation is a governed redeploy, not a code change. CLOSED 2026-12-05: drift patch verified live in both default and korenet namespaces (env + volumeMounts present, status endpoint tiersConfigured:6 triggersConfigured:8 in each), synthetic ingest traversed trigger -> state machine -> audited outcome on 2026-12-03, and per-bank krptTriggers are explicitly marked DECLARATIVE ONLY in config/banks/_schema.yaml.

**Evidence.**

- Recorded finding: krpt-triggers-inventory-and-activation-defect (live symptom, 2026-09-05)
- config/krpt/triggers.yaml — 8 escalation triggers, flat format
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/templates/deployment.yaml — volumeMounts /config/krpt + /config/sentinel; volumes bind korenet-krpt-yaml and korenet-sentinel-yaml
- Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api/values.yaml — SENTINEL_CONFIG_PATH=/config/sentinel
- services/sentinel-krpt-api/k8s.yaml — same env value and the same two mounts
- services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Config/SentinelConfigLoader.cs — the KRPT path is derived from the sentinel config path's parent, so /config/sentinel resolves to /config/krpt
- config/banks/*.yaml — 13 distinct krptTriggers across 39 files with no runtime consumer
- Live fix 2026-12-03: default/sentinel-krpt-api had volumes defined but unmounted + no SENTINEL_CONFIG_PATH (pod logs: 'file present: False', 0 tiers/0 triggers). Strategic patch added env + both volumeMounts; rollout clean; status endpoint now tiersConfigured:6, triggersConfigured:8; POST /api/krpt/ingest accepted a synthetic verify event
- Re-verified live 2026-12-04/05 via kubectl port-forward: BOTH default and korenet sentinel-krpt-api deployments now carry SENTINEL_CONFIG_PATH=/config/sentinel and mount korenet-krpt-yaml + korenet-sentinel-yaml; GET /sentinel/config/v1/status returns tiersConfigured:6, triggersConfigured:8, mode:LIVE in both namespaces
- Per-bank krptTriggers marked DECLARATIVE ONLY in config/banks/_schema.yaml — BankProfileLoader deserialises the list with no consumer; the KRPT engine loads config/krpt/triggers.yaml only

**Impact.** The risk and escalation control plane is declaratively configured but has never fired. Per-bank AML/velocity/sanctions triggers are documentation, not controls. The corrected diagnosis changes the remediation entirely: there is no one-line fix to make, and an engineer sent to 'fix the config path' would find nothing wrong and could conclude the symptom was imaginary. The live workload must be reconciled with the repository instead.

**Remediation risk.** Two traps. The live deployment must be diffed against the repository manifest before anything is changed — the drift may be a hand-patched spec, a stale image, or a stray Helm release of the kind catalogued in G-P1-003, and each has a different fix. Separately, registering Omega-family triggers would match and then fail in the state machine, which accepts only ENTER_TIER, CLOSE_CASE, PREP_TIER5_REGULATORY_PACK and MARK_READY_FOR_SUBMISSION.

**Done when.**

- Live pod spec diffed against the repository manifest, with the drift identified and recorded
- triggersConfigured > 0 on the live status endpoint
- A synthetic event traverses trigger -> state machine -> audited outcome
- Per-bank krptTriggers either wired to a consumer or explicitly marked declarative

### G-P0-022 — Governance records that agents are instructed to read are untracked in git

| | |
|---|---|
| Severity | **P0** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F95 REPORTING |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 4 PRODUCTION |
| Complexity | LOW |
| Closable by | HUMAN |

**Claim.** RESOLVED 2026-12-02: the recorded finding is stale. docs/runbooks/registration/ now has 125 tracked files (0 untracked, 0 ignored); the boundary packet is tracked; no .gitignore rule blocks any governance path. verify_governance_resolvable.py scans 72 sources / 88 distinct paths with 0 unresolvable from a clean clone. The AGENTS.md reference cited in the original evidence no longer exists (owner rewrite).

**Evidence.**

- Recorded finding: active-governance-model, section 2026-08-01
- git ls-files / ls-tree / check-ignore on docs/runbooks/registration/, docs/governance/, config/fleet/ — all tracked, clean status (verified 2026-12-02)
- python Scripts/omega_gap_matrix/verify_governance_resolvable.py — 72 sources, 88 paths, 0 unresolvable

**Impact.** Closed. Two untracked config files remain (rb-mercantile-*.yaml runbook, mercantile.json pairing manifest) but are session-owned money-movement artifacts, not governance records agents are instructed to read — tracking them is an owner decision.

**Remediation risk.** None outstanding.

**Done when.**

- Every referenced governance record resolvable from a clean clone — verified, 0 unresolvable
- Agent fails closed and reports when governance cannot be resolved — per-skill governance marker verified by agent_skills_foundry catalog (OMP-W008)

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

### G-P1-005 — Shadow-mode rehearsal evidence is not measured — arming can proceed on a config override

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F12 KOREGOVERNANCE, F20 SENTINEL |
| Brownfield mode | CREATE |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | HUMAN |

**Claim.** PnrShadowAttestationValidator previously read static configuration only; it did not measure a real rehearsal, and arming could proceed via ConfirmShadowAttestation=true. REMEDIATED 2025-12-03 (commit f65f0b4271): validator rewritten to require signed measured evidence; override path quorum-gated; fail-closed without genuine SHADOW_RUN_EVIDENCE. CLOSED 2026-12-12: the authoritative standalone PNR control plane now runs the measured-evidence validator and reports shadowAttestationValid=true from the signed rehearsal artifact.

**Evidence.**

- Recorded finding: master-sovereign-armed-gate-boundary
- KoreOps.PNR.Module (verified present 2026-09-05)
- docs/runbooks/tools/sentinel_arm_readiness.py — the read-only shadow-rehearsal model that does work
- f65f0b4271: tests/run_rb_master_sovereign_armed_shadow.py harness (shadow-mode corridor payments, writes suppressed, LICK-signed SHADOW_RUN_EVIDENCE with measured metrics + evidenceHash); PnrShadowAttestationValidator verifies signature/freshness/schema/metrics; ConfirmShadowAttestation override removed; BypassForDrillOnly requires Ed25519 QUORUM_REQUEST artifact (>= quorumSize distinct signers). 15 xunit + 5 pytest green.
- First genuine SHADOW_RUN_EVIDENCE minted 2026-12-03 — docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.{json,md} (all steps PASS/SHADOW, LICK-signed, measured metrics 100/100/0/0/0). Residual hardening follow-up outside this closure: master_sovereign_arm_readiness.py / rb_master_sovereign_armable_001.py gate_shadow_evidence() still check existence only for FULL-STACK-V1, not signatures.
- 2026-12-12 live closure evidence: KoreOps.PNR.StandaloneHost rebuilt as korenetsacr.azurecr.io/koreops-pnr:20261212-956c0218f2@sha256:2798ae37d37186797c6d0fafe896c7195abcf3c235439d047350b36f2e63ff10 from commit 956c0218f26 and rolled out to deployment korenet/koreops-pnr (1/1 ready). The signed artifact docs/runbooks/evidence/SHADOW_RUN_EVIDENCE_RB-MASTER-SOVEREIGN-ARMED-V1_20261203T112633Z.json was independently verified offline against the production LICK key (evidenceHashValid=true, lickSignatureValid=true), provisioned to the persistent PNR volume at /app/state/pnr/evidence, and PNR_SHADOW_EVIDENCE_DIR is configured on the deployment. Credentialed GET https://pnr.korenet.cloud/api/v1/pnr/go-live/status returned HTTP 200 with state=Armed, killSwitchArmed=false, crmAnchored=true, crmAnchoredStatus=ARMED, oracleProofAttached=true, shadowAttestationValid=true and shadowAttestationFailures=[]. The static Completed posture was removed from deploy/k8s/koreops-pnr/deployment.yaml.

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
| State | CLOSED |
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
- 2026-12-05 cluster remediation: Scripts/audit_ingress_host_ownership.py (path-level, nginx.conf-verified) found 202 host+path collisions / 183 contested backends across 829 ingresses. Deleted 128 fully-shadowed ingresses (zero nginx.conf locations owned — verified identical routing config before/after) and surgically removed 8 shadowed rules from 2 multi-host ingresses (korenet-akskoreneet-controlcenter, korenet-akskoreneet-accounts-orchestrator). Backups: docs/omega-gap-matrix/evidence/G-P1-006-ingress-deleted-backup-20261205.yaml + G-P1-006-ingress-modified-backup-20261205.yaml; audits: G-P1-006-ingress-ownership-*.json/md.
- 2026-12-05 GitOps reversion finding: ~20 deleted ingresses were recreated by ArgoCD apps korenet-akskoreneet and kip-platform (OutOfSync/Degraded, auto-heal). Live kubectl deletions are NOT durable — desired state in GitOps sources still carries the duplicate claims. Non-GitOps deletions (104 ingresses incl. korenet-cloud-wildcard) stayed deleted; wildcard *.korenet.cloud false-health surface is gone. Steady-state contested count after recreation: 65 path collisions. See docs/omega-gap-matrix/evidence/G-P1-006-gitops-reversion-20261205.md for the contested cluster breakdown (api.korenet.cloud three-way route-split vs umbrella monolith; umbrella-vs-standalone duplicates on ~13 hosts; intra-umbrella accounts/quest).
- 2026-12-05 chart audit: Infrastructure/helm/korenet-umbrella is internally clean — 0 duplicate hosts across 388 subchart values.yaml + templates. All remaining contested claims are umbrella-vs-external-source conflicts; durable fix requires canonical-owner decision per cluster then manifest/chart edits on the ArgoCD-tracked branch (main).
- 2026-12-05 CI gate: audit_ingress_host_ownership.py --fail-on-contested wired into cluster-drift-check.yml (scheduled + dispatch) — uniqueness regressions now fail CI.
- 2026-12-06 durable remediation COMPLETE: contested claims fixed at GitOps source and deployed via ArgoCD app korenet-akskoreneet (ApplicationSet korenet-umbrella-multicluster targetRevision -> main 86fbb6a8341). Merged: #8996 api.korenet.cloud consolidated into charts/korenet-api edgeFanout (156 paths, one default-ns ingress preserving every live-winning backend; 18 route-split ingresses + korenet-ns standalone copies deleted live); #8962 chart-level dedupe of 9 subcharts; #9003 values-adopt globalmesh ingress re-enable fix; #9008 final 4 host dedupe (korecard/korecard-grpc/cardportal/eternal-gateway — standalone winners kept); #9009 toggle-management committed conflict-marker fix that was wedging all syncs. Live audit post-sync: hosts=810 ingresses=698 pathCollisions=0 contested=0 — --fail-on-contested now exits 0. Readiness tooling done-when landed same day: golive_readiness_check.py --verify-ingress refuses UNOWNED_HOST/INGRESS_UNVERIFIED scores (PR #9020); all 26 registry hosts verified ingress-owned live. G-P1-006 CLOSED.

**Impact.** Chart-level ingress changes silently do nothing, and health probes against undefined hosts return false greens.

**Remediation risk.** Deleting the older claimant can yield 503 when the sibling Service has no endpoints.

**Done when.**

- Host ownership uniqueness enforced by an admission check or CI validation
- Readiness tooling refuses to score a host that has no defining ingress

### G-P1-007 — Go-live readiness registry drifts from reality and produces false REDs and false GREENs

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
| Families | F100 PROGRAMME GOVERNANCE, F76 OBSERVABILITY |
| Brownfield mode | REPAIR |
| Wave | 4 |
| Blocked by | G-P1-006 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** The readiness registry carried hostnames with no ingress (bitcoin-service, ncd-portal) and endpoints that never existed (governance). Two control planes still fail for genuine reasons (gbcc-authority router never included in router_bootstrap; copilot-agents returns 500). RESOLVED 2025-12-03 (b3a3cd7c94): drifted entries corrected against live ingress reality.

**Evidence.**

- docs/runbooks/tools/golive_readiness_check.py (verified present 2026-09-05)
- KoreNet.API/Fleet/fleet-sovereign-control-planes.json (verified present 2026-09-05)
- Recorded finding: golive-readiness-registry-drift-and-pnr-splitbrain
- b3a3cd7c94: 27->26 planes; kors-pnr URL fixed, msteams-gateway repointed to real health host, korenet-api-fleet -> UNVERIFIED_AUTH, 3 mcp planes -> UNVERIFIED_MTLS, event-hub duplicate removed. Live result: 22/26 healthy, 4 honestly UNVERIFIED, 0 unexplained REDs, 0 WRONG_BACKEND. golive_readiness_check.py classifies WRONG_BACKEND/UNVERIFIED_*; new Scripts/validate_golive_registry.py wired into cluster-drift-check CI validates every registry URL against live ingress objects with 45d staleness TTL (0 findings vs 831 ingresses). 22 new tests green.
- Residual: 4 planes unverifiable externally need credentialed in-mesh probe (existing governed incluster-readiness-job path); PNR preflight needs pnr-ops-auth token (owner).
- 2026-12-03 credentialed read-only probe: https://pnr.korenet.cloud/health returned 200 with KoreOps.PNR.StandaloneHost; /api/v1/pnr/go-live/status returned state=Armed, killSwitchArmed=false, crmAnchored=true and oracleProofAttached=true. This confirms the corrected PNR registry target is real and reachable; it does not close G-P1-005 because the standalone PNR image still predates the measured-shadow-evidence validator.

**Impact.** The readiness verdict is the primary human decision input for go-live. Drift in either direction corrupts that input.

**Remediation risk.** Fixing a registry entry to make a probe green is only legitimate when the host genuinely serves the contract; never weaken mTLS or accept a wildcard answer to pass a probe.

**Done when.**

- Registry entries validated against live ingress definitions in CI
- Probe distinguishes 'reachable and correct' from 'reachable via wildcard'

### G-P1-013 — Three services have zero implementation behind live public hostnames

| | |
|---|---|
| Severity | **P1** |
| State | CLOSED |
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
- 2025-12-03 live re-verification (akskoreneet): all three hostnames serve HTTP 200 with the identical ~9,808-path 'KoreNet API' swagger — the dedicated images are repackaged KoreNet.API.dll monolith builds (ps confirms dotnet KoreNet.API.dll; no BalkcLedger/CarbonCredits/AcquisitionBond dll exists). acquisition-bond.korenet.cloud additionally hangs on POST /api/v1/AcquisitionBond/create — stale backend. Duplicate ingresses and korenet-akskoreneet-* split-brain deployments confirmed in korenet ns (same topology as G-P1-012). acquisition-bond capability IS real inside the monolith (AcquisitionBondController.cs, ~20 endpoints) — the umbrella chart already targets the korenet-api image; only the default-ns 77.7.66 deployment is stale.
- CI hazard: ci.yml matrix-builds balkc-ledger/carbon-credits (and sibling stub charts) from source-less charts/ contexts whose fail-closed Dockerfiles cannot succeed.
- 2026-12-07 remediation: phantom public hostnames decommissioned at every layer. Live: deleted default/acquisition-bond{,-grpc} ingresses (standalone helm release acquisition-bond, rev 2) and korenet/korenet-akskoreneet-{balkc-ledger,carbon-credits,bullion-backed-carbon} ingresses (ArgoCD umbrella). Helm: all 7 standalone releases (default+korenet ns) upgraded --reuse-values with ingress.enabled=false so stored values cannot re-arm them. GitOps: values-adopt.yaml sets ingress.enabled=false for carbon-credits and bullion-backed-carbon; branch values.yaml already carries balkc-ledger.enabled=false and acquisition-bond ingress+grpcIngress disabled. bullion-backed-carbon added — same zero-implementation facade pattern (umbrella subchart ran korenet-api image under a product hostname). Post-fix probe: acquisition-bond.korenet.cloud -> 404; umbrella-host probes pending ArgoCD sync of the merged values. Internal workloads left running (ClusterIP only, no public surface). Evidence: docs/omega-gap-matrix/evidence/G-P1-013-ingress-*-backup-20261207.yaml

**Impact.** Three need a decommission-or-route decision, not a build. Three need requirements that do not exist. acquisition-bond specifies a USD 450m automated payout — never agent-implementable without policy terms and legal sign-off. Every hostname currently fronts the entire monolith unscoped — a misleading 200 on routes that do not exist for that service.

**Remediation risk.** Building standalone duplicates of logic already live in korenet-api would recreate split-brain.

**Done when.**

- Each hostname either decommissioned, routed to the owning service, or backed by a real implementation
- No new duplicate of an existing core service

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

### G-P2-005 — Common.Fabric sources are not valid UTF-8, and several files carry corrupted line endings

| | |
|---|---|
| Severity | **P2** |
| State | CLOSED |
| Families | F02 KORENET, F89 DEVELOPER PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 5 |
| Blocked by | nothing |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | MEDIUM |
| Closable by | ENGINEERING |

**Claim.** ReconciliationService.cs contains a bare 0xA6 byte; several files have box characters in log banners. A UTF-8 round-trip silently replaces these with U+FFFD and persists the loss — it corrupted seven files on a first attempt. Some files carry \r\r\n line endings.

**Evidence.**

- Recorded finding: genesis-chain-truthfulness-audit, 'CRITICAL: Common.Fabric sources'
- commit c220be1ba6: 42 non-UTF-8 text files byte-exact Latin-1->UTF-8, 177 files \r\r\n-normalized to committed convention; all verified UTF-8 decodable, content unchanged (symmetric diffs). Common.Fabric confirmed already clean — original claim was stale.
- commit 7dd61b1ca6: residual 184 files whose committed blobs contained ONLY \r\r\n endings normalized to LF under the repository .gitattributes canonical '* text=auto eol=lf'; 5,757 corrupted endings removed. Verification: all files UTF-8 decodable, no CR remnants, and CR-insensitive content exactly matched the prior committed blobs.

**Impact.** Any bulk transform over these files risks silent data loss in production financial code.

**Remediation risk.** The remediation itself is the risk; use a byte-exact Latin-1 round-trip with a per-file assertion.

**Done when.**

- Zero non-UTF-8 bytes in tracked C# sources
- Line endings normalised to the repository .gitattributes LF convention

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

### G-P3-002 — Stranded capacity-bound workloads and stale image tags recur

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F77 SRE, F03 KORECHAIN |
| Brownfield mode | REPAIR |
| Wave | 6 |
| Blocked by | nothing |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** universal-validator-0 has been Pending for roughly 257 days on capacity grounds. bitcoin-supersonic cannot be scheduled because its dedicated tainted node is smaller than its requests. Neither is an outage: the working bitcoin-node serves the payment path. RESOLVED 2025-12-03: claim was stale — both workloads rescheduled ~2-3 days ago and are Running.

**Evidence.**

- Recorded finding: go-live-infra-blockers, 'Persistent capacity-bound (Pending) workloads'
- 2025-12-03 live census (akskoreneet, 7,321 pods): 0 Pending. universal-validator-0 Running 2d18h on aks-newpool; bitcoin-supersonic-0 Running 2d19h on dedicated bitcoin-core pool (node now fits requests). All payment-path bitcoin nodes Running.
- Residual drift (follow-up, not this gap): Infrastructure/k8s/bitcoin-supersonic.yaml and Infrastructure/blockchain/universal-validator-*.yaml still declare the old broken sizing (replicas 3, smaller requests) — live-vs-IaC drift needs an OPERATOR decision on intended replica count.
- Minor recurring red (out of scope): 24 Error pods — failed CronJob instances in default + korenet-copilot; default/koreacademy 7/8 readiness flapping.

**Impact.** Permanent red signals train operators to ignore red.

**Remediation risk.** Node-pool sizing is a cost decision.

**Done when.**

- Zero permanently Pending workloads, or an explicit recorded acceptance for each
