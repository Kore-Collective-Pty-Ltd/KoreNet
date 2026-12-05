# 19 — BANK INTEGRATION GAPS

Per-institution connectivity assessed independently

**Generated:** 2026-12-05T09:29:20Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Method

An institution appearing in configuration is **not** evidence of connectivity. Each is assessed
against credential shape, transport admission, and whether any bank-originated message has been
received.

The decisive credential test is simple and was applied by hash comparison without ever printing a
value: **a genuine OAuth client id is never byte-identical to its own client secret.**

## Per-institution status

| Institution | Connector | Credential state | Transport | Status |
|---|---|---|---|---|
| Standard Bank (H2H) | Rail-aware resolver, `SubmitH2HPain001Async` | **GENUINE** — 35 / 64 / 22, distinct, digit-bearing | Blocked on AP/ASN allowlisting only | CONNECTED_TEST |
| Standard Bank (Open Banking prod) | Same resolver, production rail | PLACEHOLDER — all three identical, length 15, no digits | Not satisfiable | NOT_IMPLEMENTED |
| FNB | `services/fnb-edge` (the only real edge connector in the estate) | PLACEHOLDER — id == secret, length 10 | Transport cert and AP number both absent | EXTERNAL_APPROVAL_REQUIRED |
| Capitec | `CapitecApiCredentialResolver` | PLACEHOLDER — matches FNB's value | H2H endpoint unknown, deliberately not defaulted | EXTERNAL_APPROVAL_REQUIRED |
| Investec | `investec-pb` | ABSENT — empty | n/a | EXTERNAL_APPROVAL_REQUIRED |
| JP Morgan | `kore-jpm-callback-unifier` | n/a (inbound) | Public host live | **FAILED** — 200s and discards callbacks |
| All other `edge-*` workloads | none | n/a | Stock `nginx:1.27-alpine` | NOT_IMPLEMENTED |

## Three traps that have already caused wrong conclusions

**Alias naming.** The vault uses `STANDARD-BANK-*` with a hyphen. Searching `STANDARDBANK-*`
returns nothing and produces a false "unprovisioned" reading. Key Vault secret names cannot
contain underscores, so `STANDARD_BANK_*` is always an environment-variable name, never a vault
alias. List and filter; never probe guessed names.

**Presence is not validity.** `FNB-CLIENT-ID` and `FNB-CLIENT-SECRET` are both "present" in Key
Vault. They are identical placeholders. Wiring them in would flip
`oauthCredentialsPresent` to true and convert an honest 503 into a false green on a rail that
cannot authenticate.

**A certificate alone is not admission.** `services/fnb-edge` sets
`transport_certificate_configured = bool(pfx_base64)` and simply loads the PKCS#12 — there is no
check that the bank issued it. Generating a cert without bank-side thumbprint registration
produces a false green: readiness passes and the TLS handshake still fails at the bank.

## The AP number must not be relied upon

The AP/ASN document supplied to a bank is self-generated. `issue_ap_numbers_and_swift_bic.py`
issues ASN 400001/400002/400003 as hardcoded literals, mints its IANA and AfriNIC references with
`uuid.uuid4().hex[:12]`, and signs with an HMAC key that is a literal in the same file. Live RDAP
shows the claimed range `196.43.128.0/17` is registered to RENU Technical, Makerere University,
Kampala, Uganda — country UG, not ZA. No IP in the Azure subscription is in `196.x` and there is
no BYOIP prefix, so that range could never be announced.

If a bank allowlisted that range, KoreNet traffic would never match it.

The measured outbound identity is the AKS effective outbound IP set; the inbound identity is the
ingress IP. These are different addresses and the ingress IP must never be offered as an
outbound allowlist value.

## What actually works today

Inbound is in better shape than outbound. `inward-confirmation-ingestor` is live with 16
endpoints covering camt, MT and pacs/pain families, HMAC-authenticated over the raw body, and
FNB are reportedly delivering camt messages to it. That is the one genuine bank-originated
evidence channel in the estate, and it is what the fail-closed acknowledgement guard reads —
with a hard filter restricting genuine sources to MT910, CAMT.054 and GPI, which is precisely
what stops a self-issued acknowledgement being re-ingested as a bank acknowledgement.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-004 — jpm-callback.korenet.cloud exposes no HTTP callback endpoint, and stored callbacks expire after 30 days | **P0** | PARTIAL | 0 | EXTEND | ENGINEERING |
| G-P0-014 — Tenant welcome packs with credentials were downloadable without authentication | **P0** | PARTIAL | 0 | REPAIR | HUMAN |
| G-P0-018 — Self-generated authority artifacts assert third-party issuance | **P0** | PARTIAL | 0 | DEPRECATE | HUMAN |
| G-P0-019 — Fabricated ABOR BIC family contaminated authoritative bank-profile tables | **P0** | CLOSED | 0 | REUSE | ENGINEERING |
| G-P0-001 — Class-level [AllowAnonymous] on 79 API controllers, including bank, ledger and credit surfaces | **P0** | PARTIAL | 1 | REPAIR | ENGINEERING |
| G-P0-007 — The bank-statement store exists and is well modelled, but no bank channel has ever fed it | **P0** | PARTIAL | 2 | REPAIR | ENGINEERING |
| G-P0-010 — Bank rail credentials are placeholders — only Standard Bank H2H is provisioned | **P0** | OPEN | 3 | REUSE | EXTERNAL |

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
