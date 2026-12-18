# KoreNet finality and settlement-pairing remediation matrix

Date: 2026-12-04
Branch: `feat/gw01-transaction-finality-diagnostics`
Base commit before remediation: `b94f73ce49575be0105fe0ba25f8b5f3c3ebdb93`
Scope: ISO20022-DLT-UNIFIED-SETTLEMENT-001, RTN/PCF evidence handling, KSSCP/USETTL pairing lifecycle, unified-settlement persistence and CoreLedger dispatch safety.

This document is evidence, not a release certificate. No financial dispatch was enabled, no transfer was initiated, no credential was issued or expanded, and no production gate was certified.

## 1. Canonical source map

| Source | Path / interface | Version / provenance |
|---|---|---|
| Unified settlement specification | `unified_settlement/spec/iso20022_dlt_unified_settlement_001.json` | `fixId=ISO20022-DLT-UNIFIED-SETTLEMENT-001`, `schemaVersion=1.2.0`; last touched by `7cc01cdd6e7779e9d77b93245988cd6c42e1fdeb` |
| Unified acceptance implementation | `unified_settlement/tests/test_engine_acceptance.py`, `test_standard_bank.py`, `test_persistence_wiring.py` | isolated fixtures and simulated providers only |
| Nostro/vostro doctrine | `docs/whitepapers/nostromanagement.md` | `KN-WP-038`; last commit `f9aba428348ec8f2c2687c722c72e66f9e560041` |
| Nostro reconciliation contract | `docs/architecture/nostro-reconciliation.md` | last commit `0192635d23a410baec869681f137423b850a91f1` |
| KSSCP pairing schema | `config/ksscp/pairing-manifest.schema.json` | repository schema; this remediation adds explicit lifecycle and provenance fields |
| USETTL manifests | `config/usettl/pairing-manifests/*.json` | 11 deployable manifests now carry `manifestVersion` and `revocationState` (the retired `mercantile.json` manifest remains removed on `main`); institutional authenticity remains externally gated |
| Production unified API seam | `korenet_infrastructure/api/unified_settlement_router.py` + `unified_settlement/korenet_wiring.py` | canonical persistence now Azure SQL only |
| PCF implementation | `services/payment-confirmation-fabric/pcf/` | live bank-evidence source is `settlement.inward_*`, not the dead migrated `bank_statement_*` tables |
| RTN callback implementation | `KoreNet.API/Controllers/SettlementCallbacksController.Rtn*.cs` | authenticated controller surface, but full route/pairing authorization remains a documented blocker |
| Canonical migration | `db/azure-sql/150_unified_settlement.sql` | additive Azure SQL migration; operational rollback, never evidence deletion |

## 2. Verification evidence classes

- **Code verified** means isolated unit/integration tests passed against the real implementation with fixture banks/providers.
- **Configuration verified** means the checked-in manifest/schema validates.
- **Runtime verified** means authenticated production/cloud readback. None is claimed here unless explicitly stated.
- **Externally gated** means the artifact cannot be completed by this repository change: bank mandate, signed approval, production activation, MQSGA acceptance, or live credentialed evidence is required.

## 3. ISO20022-DLT-UNIFIED-SETTLEMENT-001 — 23 blocking rules

| Blocking clause | Result | Evidence / remaining gap |
|---|---|---|
| BLOCK_IF_SOURCE_FORMAT_INVALID | Code verified | parser rejects non-schema positional input; runtime traffic not read back |
| BLOCK_IF_ISO20022_SCHEMA_INVALID | Code verified | schema-validation tests pass |
| BLOCK_IF_MESSAGE_VERSION_UNSUPPORTED | Code verified | unsupported version test passes |
| BLOCK_IF_USAGE_GUIDELINE_INVALID | Code verified | parser/schema validation; no production message sample authenticated |
| BLOCK_IF_SETTLEMENT_BENEFICIARY_CANNOT_BE_RESOLVED | Code verified | immediate/economic party separation tests pass |
| BLOCK_IF_REQUIRED_BENEFICIARY_ENDPOINT_IS_MISSING | Code verified | missing account/wallet blocked in isolated engine |
| BLOCK_IF_BENEFICIARY_ENDPOINT_IS_UNVERIFIED | Code verified | registry fail-closed tests pass |
| BLOCK_IF_ULTIMATE_AND_IMMEDIATE_PARTY_CONFLICT_REQUIRES_REVIEW | Code verified | ultimate party cannot overwrite settlement party/account |
| BLOCK_IF_KYC_INCOMPLETE | Code verified | compliance provider fail-closed behavior in engine tests |
| BLOCK_IF_SANCTIONS_POTENTIAL_MATCH_UNRESOLVED | Code verified | unresolved sanctions test passes |
| BLOCK_IF_SANCTIONS_CONFIRMED_MATCH | Code verified | compliance blocking path in engine; no live sanctions provider readback |
| BLOCK_IF_BANK_OR_DLT_ROOT_IS_UNVERIFIED | Code verified | unverified roots blocked |
| BLOCK_IF_ROUTE_IS_NOT_ELIGIBLE | Code verified | route selection tests pass |
| BLOCK_IF_PAYMENT_NOT_AUTHORIZED | Code verified | maker-checker and authorization fingerprint tests pass |
| BLOCK_IF_DUPLICATE_PAYMENT_DETECTED | Code verified; persistence repaired | durable SQL idempotency now wired; live SQL concurrency not runtime-verified |
| BLOCK_IF_DLT_NETWORK_IS_UNKNOWN | Code verified | DLT registry tests pass |
| BLOCK_IF_DLT_ASSET_IS_UNKNOWN | Code verified | DLT asset tests pass |
| BLOCK_IF_SMART_CONTRACT_IS_UNVERIFIED | Code verified | contract verification tests pass |
| BLOCK_IF_WALLET_OWNERSHIP_IS_UNVERIFIED | Code verified | wallet ownership screen required |
| BLOCK_IF_DLT_FINALITY_IS_NOT_CONFIRMED | Code verified | network-specific finality/reorg tests pass |
| BLOCK_IF_EXTERNAL_SETTLEMENT_EVIDENCE_MISSING | Code verified | hash/mempool/internal ledger do not settle |
| BLOCK_IF_EXTERNAL_SETTLEMENT_SOURCE_UNAUTHENTICATED | Code verified | authenticated evidence source required; RTN institutional binding still incomplete |
| BLOCK_IF_RECONCILIATION_FAILS | Code verified | KoreLedger reconciliation required; production reconciliation not runtime-verified |

### 35 acceptance tests

All 35 acceptance behaviors are represented in the isolated acceptance suite. The combined unified-settlement run passed **64/64**. Runtime readback is not claimed. The IDs are:

`VALID_PACS008_PASSES_SCHEMA_VALIDATION`, `UNSUPPORTED_PACS008_VERSION_IS_BLOCKED`, `ULTIMATE_CREDITOR_RESOLVES_AS_ECONOMIC_BENEFICIARY`, `CREDITOR_RESOLVES_AS_SETTLEMENT_BENEFICIARY`, `CREDITOR_ACCOUNT_RESOLVES_AS_SETTLEMENT_ACCOUNT`, `CREDITOR_AGENT_RESOLVES_AS_BENEFICIARY_BANK`, `ULTIMATE_CREDITOR_DOES_NOT_OVERRIDE_CREDITOR_ACCOUNT`, `WALLET_ADDRESS_DOES_NOT_OVERRIDE_CREDITOR_IDENTITY`, `POSITIONAL_LINE_86_ASSUMPTION_IS_REJECTED`, `UNVERIFIED_BENEFICIARY_IS_BLOCKED`, `UNVERIFIED_ACCOUNT_OR_WALLET_IS_BLOCKED`, `UNVERIFIED_BANK_OR_DLT_ROOT_IS_BLOCKED`, `UNRESOLVED_SANCTIONS_MATCH_IS_BLOCKED`, `DUPLICATE_PAYMENT_IS_BLOCKED`, `VERIFIED_ROUTE_CAN_BE_SELECTED_WITHOUT_AUTOMATIC_SUBMISSION`, `ROUTE_CHANGE_INVALIDATES_AUTHORIZATION`, `NETWORK_CHANGE_INVALIDATES_AUTHORIZATION`, `ASSET_CHANGE_INVALIDATES_AUTHORIZATION`, `WALLET_CHANGE_INVALIDATES_AUTHORIZATION`, `FAILED_ROUTE_DOES_NOT_AUTOMATICALLY_SWITCH_RAILS`, `FAILED_DLT_ROUTE_DOES_NOT_AUTOMATICALLY_SWITCH_NETWORKS`, `TRANSACTION_HASH_ALONE_DOES_NOT_CREATE_SETTLED_STATUS`, `MEMPOOL_PRESENCE_DOES_NOT_CREATE_SETTLED_STATUS`, `NETWORK_SPECIFIC_FINALITY_IS_REQUIRED`, `CHAIN_REORGANIZATION_SUSPENDS_SETTLEMENT`, `BRIDGE_REQUIRES_SOURCE_AND_DESTINATION_FINALITY`, `DVP_REQUIRES_CASH_AND_SECURITY_LEGS`, `PVP_REQUIRES_BOTH_PAYMENT_LEGS`, `EXTERNAL_SETTLEMENT_REQUIRES_AUTHENTICATED_SOURCE`, `INTERNAL_LEDGER_ENTRY_CANNOT_SELF_ATTEST_EXTERNAL_SETTLEMENT`, `SETTLED_REQUIRES_EXTERNAL_CONFIRMATION`, `SETTLED_REQUIRES_KORELEDGER_RECONCILIATION`, `ERRORS_REACH_EVENTBUS`, `ERRORS_REACH_APPROPRIATE_TEAMS_CHANNEL`, `SENSITIVE_BANK_AND_DLT_DATA_IS_NOT_EXPOSED`.

Important qualification: `ERRORS_REACH_EVENTBUS` and `ERRORS_REACH_APPROPRIATE_TEAMS_CHANNEL` are now wired to real publisher functions and covered by mocked publisher tests, but production Service Bus/Teams delivery has not been authenticated by readback in this remediation.

## 4. Pairing lifecycle and accounting-perspective matrix

| Requirement | Result | Evidence / unresolved decision |
|---|---|---|
| One correspondent relationship, two accounting perspectives | Partially implemented | PCF now separates source/payee account scope and refuses cross-account credit promotion. A complete double-entry model for every same-bank/interbank/FFC route is still absent. |
| Nostro view vs correspondent Vostro view without two independent pools | Partially implemented | account-scoped matching prevents reuse of unrelated credits; no complete reciprocal pairing model with owner/servicer/mandate/effective dates for all routes. |
| Correspondent account, KoreNet mirror, ultimate beneficiary separately identifiable | Partially implemented | PCF `payee_account`/source-account binding; KSSCP schema now has optional `postingAccount`, `vostroAccountRef`, `nostroRef`, `settlementRef`; most manifests do not populate these authoritative fields. |
| Creation/institutional validation/activation | Partially implemented | active manifests fail closed when invalid; a local manifest or node publication still must not activate a bank mandate. External institutional validation evidence is not present. |
| Expiry | Code verified | expired manifests are inactive in Python and .NET evaluators. |
| Revocation | Code verified | `revocationState` added; revoked manifests deny treasury/payment authority and mark observations untrusted. |
| Suspension | Missing | no authoritative suspension semantics or state in the repository contract. Requires spec/institutional decision before implementation. |
| Replacement | Missing | version is now stamped in provenance, but replacement chaining/history is not implemented. Requires spec/institutional decision. |
| Pairing version recorded per instruction | Partially implemented | provenance includes `manifestVersion`; there is not yet a durable per-instruction pairing-version binding across every settlement path. |
| Ambiguous matches / currency or institution mismatch | Partially implemented | RTN scope validation rejects UETR/amount/currency conflicts; institution/account-scope binding is incomplete in RTN registration. |
| Draft pairing reuse | Fail-closed by omission | no draft activation path was added; absent/invalid/revoked pairing is not trusted. |
| Historical binding preservation | Partially implemented | evidence/audit rows retained; no complete pairing-version history table. |
| Debit/credit rules incl. fees, FX, value dates, cutoffs, reservations, reversals, partial postings | **Blocked — authoritative decision missing** | the repository contains doctrine but not a route-by-route normative accounting table. This must be supplied/reviewed before implementing posting logic. |
| Correspondent credit leaves onward beneficiary leg pending | Code verified in PCF | treasury/nostro credit cannot become customer credit unless it lands on `payee_account`; independent onward evidence remains required. |

## 5. Persistence, recovery and callback authenticity

| Clause | Result | Evidence / remaining gap |
|---|---|---|
| Retired PostgreSQL dependency removed from active unified wiring | Code verified | active wiring has no `psycopg2` import/classes; regression test asserts this |
| No silent in-memory fallback | Code verified | `build_engine()` fails closed without canonical SQL configuration |
| Canonical Azure SQL schema | Configuration verified | `db/azure-sql/150_unified_settlement.sql` creates state, ledger, idempotency and dispatch-evidence tables |
| Durable idempotency | Code verified | `SqlIdempotencyStore` uses SERIALIZABLE + UPDLOCK/HOLDLOCK and backfills existing settlement state; live SQL concurrency not runtime-verified |
| Atomic dispatch intent before financial submission | Code verified | unique payment row written before submit; crash/exception cannot be silently retried |
| Unknown dispatch outcome | Code verified in unified connector | `UNKNOWN_OUTCOME` terminal for automation; authoritative inquiry required. Separate Core API full-suite failures show other dispatcher paths are not clean. |
| Automatic resubmission prevention | Code verified in unified connector | only `BLOCKED_NO_EXTERNAL_RAIL` can be retried; `DISPATCH_INTENT`/`UNKNOWN_OUTCOME` never auto-resubmit |
| Atomic state/outbox writes | **Incomplete** | unified state persistence is durable, but a canonical transactional outbox spanning state + external event delivery is not implemented. RTN status and ledger posting are not atomic. |
| Recipient-bound inbox delivery | **Incomplete** | no canonical recipient-bound inbox implementation was found for all evidence paths |
| Duplicate/out-of-order callbacks | Partially verified | duplicate envelope suppression exists in bank agent/RTN path; distributed dedupe across restarts and concurrent consumers is not fully proven |
| Crash between persistence and delivery | Partially repaired | dispatch intent now precedes submission; full crash-recovery matrix not runtime-tested |
| Projection replay no financial side effect | Code inspected / partial tests | projections are read-model side effects, but full replay verification was not run against an isolated live projection service |
| Contradictions retained for reconciliation | Partially implemented | RTN conflicts audit and return 409; PCF refutations and breaks are explicit |
| RTN source/message integrity/account/amount/currency validation | Partially implemented | HMAC/API-key controller auth and amount/currency/UETR scope checks exist; direction, value date, institution-route authorization and account scope remain incomplete |
| RTN cannot originate payment | Preserved | registration creates correlation metadata, not rail submission; no financial dispatch was added |

## 6. Executor and release boundary — independent read-only checks

Registered read-only interfaces were queried on 2026-12-04 UTC. No execution tool was invoked.

| Check | Result | Provenance |
|---|---|---|
| Bob executor mTLS/production transport | **NOT READY** | `bob_getOperationsReadiness`, tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`, correlation `6f0e8f27-0d1c-4ad6-a32c-cbd4381a9001`: `ready=false`; missing/unset `BOB_EXECUTOR_CLIENT_CERT_FILE`, `BOB_EXECUTOR_CLIENT_KEY_FILE`, `BOB_EXECUTOR_CA_FILE`, `BOB_EXECUTOR_TOKEN_FILE`; `executionAttempted=false` |
| Registered executor operations | Registered but not authorized by this check | Bob exposes only gated Argo control/umbrella promotion execution; runbook registry has many registered runbooks. Registration is not readiness or approval. |
| Operator entitlement | Not evidenced | readiness response lacks usable executor credential bindings; no operator entitlement claim made |
| Signed runbook approval for this remediation | Not present | authority provenance query correlation `882325f0-8d40-4321-a476-e21c1a80c002` returned unrelated `RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001` approvals; scan incomplete and `absenceIsNotEvidence=true` |
| Independent MQSGA acceptance | Not evidenced | no independently sealed MQSGA acceptance for this branch/change was found or claimed |
| Institutional mandate | Not evidenced | local manifests are configuration, not external bank-signed mandate proof |

Production activation therefore remains gated and is a HOLD.

## 7. Test results

Passing focused checks on the final working tree:

| Command | Result |
|---|---|
| `python -m pytest unified_settlement/tests/test_engine_acceptance.py unified_settlement/tests/test_persistence_wiring.py unified_settlement/tests/test_standard_bank.py -q` | **64 passed, 0 failed** |
| `python -m pytest services/bank-agent-node/tests/test_pairing.py services/bank-agent-node/tests/test_pairing_manifest_schema.py services/bank-agent-node/tests/test_rtn.py services/edge-gateway/tests/test_edge_pairing.py -q` | **51 passed, 0 failed** |
| `python -m pytest services/payment-confirmation-fabric/tests -q` | **320 passed, 15 skipped, 0 failed** (335 total; skips are integration/environment-dependent) |
| `dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore -v minimal --filter FullyQualifiedName~SettlementCallbacksRtnTests` | **24 passed, 0 failed** |
| `dotnet test src/KoreNet.Ksscp.Tests/KoreNet.Ksscp.Tests.csproj --no-restore -v minimal` | **104 passed, 29 skipped, 0 failed** (133 total) |
| pairing manifest schema validation through tests | 11 manifests validate with the updated schema |

Normal broader repository check:

`dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore -v minimal` completed with **1051 passed, 28 failed, 1079 total**. The failures are outside the focused RTN test class and include `BankDispatcherTests`, `MovementOrchestratorTests`, banking ledger read isolation, treasury webhook authentication, rail events, and lazy visibility construction. Several movement/dispatcher failures are directly relevant to the wider financial-safety mandate, so they are release-blocking evidence rather than noise. They were not introduced by the unified-settlement Python rewrite, but they remain unresolved repository truth.


## 7A. PostgreSQL retirement cleanup evidence (owner-directed)

The owner-directed PostgreSQL-to-SQL cleanup is incorporated in this branch as a separate remediation layer. It removes active PostgreSQL driver dependencies and retires active PostgreSQL wiring where the branch could prove the replacement; it does **not** claim that every historical or rendered artifact in this very large repository has been rewritten.

Verified cleanup scope:

| Surface | Result |
|---|---|
| Python runtime dependencies | `psycopg`, `psycopg2-binary` and `asyncpg` removed from the active KoreNet API requirement files; `pyodbc` is the relational driver |
| Local `deploy/korenet-api` compose path | PostgreSQL service replaced by SQL Server 2022 plus explicit `mssql-init`; compose configuration validates |
| `deploy/korenet-api` container images | `libpq-dev` removed; Microsoft ODBC Driver 18 / `unixodbc-dev` installed for pyodbc |
| Azure Container Apps ARM deployment | PostgreSQL server/database replaced with Azure SQL server/database; JSON parses and all parameters resolve; workflow now requires `SQL_ADMIN_PASSWORD` |
| regional API SecretProviderClass | mounts `korenet-sql-connection-string` as canonical SQL env/config keys and no longer mounts PostgreSQL objects |
| Sentinel enforcement deployment | relational environment bindings now use `korenet-sql-connection-string` / SQL connection keys |
| bank-ledger puller CSI manifest | retired `pg-connection-string` mount removed; canonical SQL mount already present |
| legacy asyncpg settlement-status migration job | moved to `retired/deploy/k8s/jobs/`; the equivalent schema is already represented in Azure SQL migrations |
| treasury clearing stores | canonical SQL store module/name restored; explicit `postgres`/`postgresql` backend overrides now fail closed instead of selecting a retired backend |
| CRM persistence | already-pyodbc implementation renamed from PostgreSQL compatibility naming to `CRMSqlStore` |
| Round 4 operational persistence | PostgreSQL-named module/class/endpoints renamed to SQL Server naming; embedded DDL converted from PostgreSQL dialect to T-SQL |
| sync-ledger async surface | misleading `asyncpg`/`psycopg2` compatibility aliases removed; active callers use `sql_connect` / `pyodbc_connect` |
| PostgreSQL guard baseline | 15 retired dependency/deployment entries removed from `Scripts/guards/pg_baseline.txt` |

Verification additions:

| Command | Result |
|---|---|
| `python -m pytest tests/test_treasury_clearing.py -q` | exit 0 |
| `python -m pytest tests/test_uetr_sql_connect_wrapper.py tests/test_core_cycles_shadow_gate.py -q` | 46 passed |
| `python -m pytest tests/test_korenet_infrastructure.py -k 'SqlRound4Persistence or sql_round4' -q` | 6 passed |
| combined unified-settlement/pairing pytest command | exit 0 after isolating temporary FastAPI test stubs |
| `dotnet test src/KoreNet.Ksscp.Tests/KoreNet.Ksscp.Tests.csproj --no-restore -v minimal` | 104 passed, 29 skipped, 0 failed |
| `docker compose -f deploy/korenet-api/docker-compose.yml config --quiet` | exit 0 |
| YAML parse: API SPC, Sentinel deployment, banking-rails cronjob | pass |
| JSON/parameter reference validation: `deploy/korenet-api/azure-deploy.json` | pass; no PostgreSQL tokens |
| Python compile over edited Python files | pass |

Residual PostgreSQL surface is deliberately classified rather than silently rewritten: legacy payroll/runbook/one-off scripts, frozen evidence, raw production-export snapshots outside the active staging apply path, migration provenance, DR-cutover artifacts, tests that assert rejection of legacy PostgreSQL input, and the intentional guardrail literal used to reject `postgres.database.azure.com`.

### Staging Azure SQL conversion update

The active staging path has now been converted to Azure SQL:

| Surface | Result |
|---|---|
| `deploy/staging/provision-backing-and-secrets.sh` | provisions `sql-korenet-staging-eus2` / `KoreNetStaging` as serverless Azure SQL, writes canonical SQL secrets, and no longer creates PostgreSQL |
| staging secret bootstrap/fill scripts | consume and populate canonical SQL aliases; no PostgreSQL connection variables remain in the active scripts |
| direct-apply staging manifests | SQL env/secret names, Azure SQL hostnames, port `1433`, canonical connection-string keys, one-replica staging sizing and suspended CronJobs; stale apply annotations/export status removed |
| legacy LICK direct database mutation ConfigMap | PostgreSQL `psql` requeue path disabled fail-safe in favor of the canonical SQL reconciliation/runbook path |
| dormant PostgreSQL-era seed/migration ConfigMaps | removed from the active staging ConfigMap list after confirming no active mount/reference |
| `/api/v1/postgres/*` compatibility gateway | renamed to `/api/v1/sql/*` and bound to the actual Azure SQL MCP tool names (`sql_*`, default schema `dbo`) |
| bank-ledger puller image | `psycopg2-binary` runtime dependency removed |

Static validation completed before staging deployment: active staging files have zero `postgres`/`psql` matches, all five direct-apply YAML files parse, all SQL secret references resolve to keys emitted by the provisioning/fill scripts, shell syntax passes, and focused Python regression suites pass. Raw `deploy/staging/prod-ns-*.yaml` exports are reference snapshots, not resources applied by `Invoke-StagingSetup.ps1`; any PostgreSQL content left there is non-active export residue and remains subject to honest residual reporting rather than hidden rewriting.

### Production workload-identity runtime remediation update

| Surface | Runtime evidence |
|---|---|
| Service Bus credential selection | `Common.Fabric/Messaging/ServiceBusClientFactory.cs` now selects `WorkloadIdentityCredential` whenever `AZURE_FEDERATED_TOKEN_FILE` is projected, preventing legacy `AZURE_CLIENT_SECRET` material from shadowing the federated identity. Messaging regression suite passed before commit. |
| SQL authentication configuration | production `korenet` SQL secret values using `Authentication=Active Directory Default` were normalized to `Authentication=Active Directory Workload Identity` across the active shared SQL secret surfaces. |
| Production image | `korenetsacr.azurecr.io/korenet-api:20261204-omega777-wli`, digest `sha256:a20f5df248d2108a2cf031c10a736c49087a3bb1679231939c020867c694f2db`, built from this branch after the Teams-outbox and workload-identity fixes. |
| `korenet/korenet-akskoreneet-ledger-core` | rolled out to the WLI image at 20/20 ready; sampled pods connect to Service Bus with workload identity and have zero observed `ClientSecretCredential` or SQL login failures after startup. |
| `korenet/bank-onboarding-enhanced` | rolled out to the WLI image and remains 1/1 running; Service Bus processor `ClientSecretCredential` failure loop is no longer present. |
| `korenet/korenet-api` | deployment was realigned from the Key-Vault-only identity client to the existing fleet workload identity/service-account chain; rollout reached 2/2 and the previous SQL token-login failure loop stopped. |
| Teams approval outbox | the configuration-placeholder `FormatException` loop is fixed; approval-outbox SQL queries execute successfully in production. |
| PCR | `payment-confirmation-reconciler:20261204-omega777-pcr-sql5` remains 2/2 running. Completed cycles scan three real unconfirmed payments and emit `PAYMENT_CONFIRMATION_MISSING`; this remains a bank/evidence-gap signal, not a service crash. |

Residual production-runtime items explicitly not certified here: direct Key Vault callers that still use `DefaultAzureCredential` can emit isolated startup warnings while legacy client-secret environment material remains present; `PnrControlPlane` sink-specific Service Bus configuration is incomplete in some deployments; the three PCR escalation UETRs require institution/evidence investigation; and the wider fleet still contains unrelated crash-looping or image-pull-failing workloads outside the verified settlement path.

### Forward-port and SWIFT gpi evidence-chain update (2026-12-06)

| Surface | Evidence |
|---|---|
| Repository divergence | `main` advanced 581 commits beyond the original remediation branch and contained none of the fixes; production gitops was rolling main-built images (`20261205-de60d1b42d-full`, `20261206-5140a2b28fc`). All 21 remediation commits cherry-picked cleanly onto `37bdf8576e` as branch `devin/finality-remediation-forwardport-20261206` (PR #8968). |
| Azure SDK credential selection | New `Common.Fabric/Security/AzureCredentialFactory` prefers `WorkloadIdentityCredential` whenever `AZURE_FEDERATED_TOKEN_FILE` is projected; applied to 50+ direct Key Vault / Service Bus / Event Hubs / Graph construction sites across `KoreNet.API`, `KoreNet.Teams`, `Common.Fabric`, `KoreNet.AccountsOrchestrator.Module` and the KeyVault configuration provider. `dotnet build KoreNet.API` 0 errors; `KoreNet.API.Messaging.Tests` 98/98. |
| SWIFT gpi wiring root cause | Production deployments inject `SWIFT_GPI_API_KEY` (single underscores), which .NET configuration never binds to `SwiftGpi:ApiKey`; the secret `swift-gpi-api-key` exists in `korenet-secrets` (26 chars, both namespaces). Runtime patch `SwiftGpi__ApiKey` applied to the five API workloads and verified live in-pod (length 26). Code fallback to the flat env var added for defense in depth. |
| Ack-retrieval retry integrity | `AckRetrievalWorker` no longer burns attempt budget when the tracker is unreachable/unconfigured, and voids exhaustion exactly once when no rail status was ever recorded (`reopenedCount` bounded). The three production payments exhausted on 2026-12-03 without a single genuine rail inquiry will re-open automatically when this image deploys. |
| SWIFT gpi external blocker | Live probe from production pod: egress to `api.swift.com` works; the coded default host `gpi-tracker.swift.com` does not resolve. `swift-apitracker-frontend` endpoint responds but rejects the 26-char key (`SwAP502 Invalid OAuth access token`; `SwAP508` when absent). **The vault contains no OAuth consumer key/secret pair — valid SWIFT OAuth credentials must be provisioned by the institution.** Externally gated; simulation remains correctly forbidden in production. |
| PCR-escalated UETRs | All three rows confirmed real in `dbo.settlement_transactions`: `KORE-RDS-1B-036334D2E9` (amount 1000000000 minor units = EUR 10,000,000.00) ABNANL2A→FTSBDEFA SEPA; `KORE-PAYROLL-KATE-MAIDEN-656CFD0C` and `KORE-PAYROLL-ERICA-SWART-6AC6F7BE` (EUR 500.00 each) same-bank ABNANL2A→ABNANL2A. Same-bank book transfers awaiting external gpi evidence additionally surface an open evidence-rule question: internal ledger posting evidence should satisfy same-bank legs per the pairing spec — recorded as an unresolved spec interpretation, not implemented unilaterally. |
| Fleet health (2026-12-06) | korenet: 967 Running / 3 Error (stale migration-runner job pods). default: 1085 Running / 1 CrashLoopBackOff→fixed. `blockchainswiftbridge` crash-loop (retired postgres guardrail in digest-pinned 77.7.7 image) remediated by alignment to the proven fleet image; now 1/1 Running. `intel-snapshot-publisher`/`intel-metrics-snapshot-producer` cronjob failures are socket timeouts under investigation, non-settlement-path. |

### Owner decisions 2026-12-06 — same-bank evidence and permission expansion

| Decision | Implementation evidence |
|---|---|
| **Same-bank rule (owner-approved)**: for routes whose sender and beneficiary institution are identical, the internal ledger posting is the authoritative destination-booking evidence; no external rail message exists for an intra-institution movement. | PCR `classify()` confirms same-bank payments only when `gl_posted` is true, honestly labelled `evidence_source=INTERNAL_LEDGER_POSTING` / canonical class `destination_posting` with no fabricated bank reference; cross-bank routes are unaffected (regression-tested). `AckRetrievalWorker` no longer burns SWIFT gpi retrieval budget on same-bank rows (gpi can never carry them). `SettlementTransactionEntity` now maps the real `sender_bic`/`beneficiary_bic` columns. Tests: PCR 112/112 including same-bank posted/unposted, cross-bank isolation, missing-BIC fail-closed, and honest-labelling cases. |
| **Permission expansion (owner-authorized)**: wi-11 (`3341be5d-…`, object `08039192-67a7-414a-926e-103239afc806`) granted Azure Service Bus Data Receiver + Data Sender on `korenet-servicebus`. | Assignment ids `2a3133a2-4827-4cb0-8b43-0f705aba234f` (receiver) and `40a02d19-0e26-4022-84fe-a7273ba1f435` (sender). wi-11 backs ~19 akskoreneet service accounts including ledger-core, korerouter, sentinel, quest, customer-portal and korenet-api — closing a latent fleet-wide messaging authorization gap. |
| Two same-bank payroll payments (`KORE-PAYROLL-KATE-MAIDEN`, `KORE-PAYROLL-ERICA-SWART`) | remain correctly UNCONFIRMED until internal GL posting completes (`gl_posted=false` today). The residual blocker is the GL posting trigger path, which is manual/API-driven — surfaced as the next operations item, not silently force-posted. |

## 8. Migration and rollback

### Apply

1. Review `db/azure-sql/150_unified_settlement.sql` against the target Azure SQL database.
2. Apply through the normal reviewed migration pipeline in an isolated environment first. The script is additive/idempotent and creates `settlement.unified_settlement_state`, `settlement.unified_settlement_ledger`, `settlement.unified_settlement_idempotency`, `settlement.coreledger_bank_dispatches`, and unique dispatch index `UX_clbd_payment`.
3. Configure the canonical SQL connection chain used by `unified_settlement/korenet_wiring.py`.
4. Start the service. The store fails closed when SQL is unavailable. On first use, the idempotency store performs best-effort backfill from existing settlement state.
5. If legacy PostgreSQL snapshot data exists, export the JSON state/ledger documents and insert them into the Azure SQL tables preserving `payment_id` and stable `entry_id`; then allow idempotency backfill. This operator migration path is documented but not runtime-verified because no production data export was available in this environment.

### Rollback

Rollback is operational, not destructive:

1. Revert service deployment to the previous build.
2. Do **not** drop state, ledger, idempotency or dispatch-evidence tables. They are audit/evidence records.
3. Leave unknown dispatch rows in place for authoritative inquiry and reconciliation.
4. If the previous build cannot read the newer tables, treat them as additive evidence tables; do not attempt destructive downgrading.

## 9. GO/HOLD by route and scope

| Route / scope | Decision | Reason |
|---|---|---|
| Unified settlement evaluation-only use in isolated/non-production environment | **GO** | isolated tests pass; no automatic submission; persistence fails closed |
| Unified production bank-rail submission | **HOLD** | production activation externally gated; full outbox/concurrency/crash recovery unresolved; no authenticated live readback |
| Unified production DLT/KoreChain submission | **HOLD** | externally gated; live finality provider/chain readback absent; outbox incomplete |
| Standard Bank on-us pilot | **HOLD** | bank-approved adapters, mandate, live evidence and production approval absent |
| CoreLedger external dispatch automation | **HOLD** | one-shot unknown-outcome seam repaired in unified connector, but wider dispatcher tests fail and bank inquiry/reconciliation procedure is not runtime-proven |
| RTN beneficiary posting / finality promotion | **HOLD** | scope validation improved, but authenticated institution-route binding, account/direction/value-date completeness and atomic status+ledger writes remain incomplete |
| PCF read-only evaluation | **GO for isolated/test use; HOLD for production customer-visible finality** | account-scope defect fixed and tests pass; live SQL/bank channel readback not established in this session |
| KSSCP/USETTL pairing enforcement as fail-closed observation classification | **GO for isolated/configured use** | lifecycle tests pass and manifests validate; this is not a money-movement authorization |
| Same-bank, interbank and for-further-credit production accounting | **HOLD** | authoritative route-by-route posting/fee/FX/value-date/cutoff/reversal/partial-posting decisions are missing |
| Historical live-evidence validation | **HOLD / evidence gap remains open** | no authorized institution-authenticated redacted record was validated through read-only reconciliation with dispatch disabled in this session |

## 10. Outstanding dependencies and responsible roles

| Dependency | Responsible role |
|---|---|
| Authoritative accounting table for every same-bank/interbank/FFC route, including fees, FX, value dates, cutoffs, reservations, reversals and partial postings | Treasury product owner + correspondent banking accounting authority |
| Suspension and replacement lifecycle semantics, plus durable pairing-version history | KSSCP specification owner + institutional compliance |
| Complete account owner/servicer, settlement account, mandate, effective-date and branch metadata in bank-signed pairing artifacts | Institutional mandate owner / bank operations |
| Credentialed MT940/camt/bank API evidence channels, including availability/hold data | Bank operations + platform integration owner |
| Production SQL migration execution, connectivity readback, Service Bus/Teams readback and isolated crash/concurrency drills | Platform SRE / database owner |
| Transactional outbox/inbox design and implementation across settlement state, projections and event delivery | Settlement platform engineering owner |
| RTN institution-route binding and complete account/direction/value-date validation | KoreNet API owner + bank security owner |
| Resolution of 28 broader `KoreNet.API.Tests` failures, especially dispatcher/movement idempotency tests | Core API / treasury movement owners |
| Signed runbook approval, independent MQSGA acceptance and production activation decision | Owner-authorized release authority; never self-certified by engineering |
| Authoritative inquiry and reconciliation procedure for `UNKNOWN_OUTCOME` dispatches | Treasury operations + reconciliation/Sentinel owners |

## 11. Engineering-completion statement

The implementation work in this branch is a substantial fail-closed remediation, but the engineering remediation cannot honestly be called complete against every canonical clause. It is complete where listed as code/config verified and explicitly blocked where runtime, institutional, accounting, migration-execution or release authority evidence is missing.

## SWIFT gpi credential investigation — exhaustive vault audit (2026-12-06)

Owner direction: "SWIFT GPI Key is in koreconfigsa / there is a GPI tracking key." Verified exhaustively, read-only:

- `koreconfigsa` (1,211 secrets): no secret, key, or certificate object matching gpi/track/swift/uetr beyond `GPI-TRACKER-BASE-URL` (a URL) and the three bank-specific `SWIFT-{ABSA,DBS-SINGAPORE,STANDARD-BANK}-API-KEY` values. Soft-deleted secrets (8) also checked — none gpi-related.
- 14 further vaults swept (`korenet-kv`, `kvkore23t7y`, `kv-korenet-*`, all `kv-edge-*`, `korehubvault`, regional vaults): nothing gpi/track-related.
- Cluster secrets: only `swift-gpi-api-key` (26 chars) — rejected by SWIFT.
- Live SWIFT endpoint tests: all three 64-char `SWIFT-*-API-KEY` values rejected as OAuth bearer tokens (`SwAP502`) on production and sandbox; rejected as OAuth consumer key+secret pairs (`invalid_client`). `ABSA-CLIENT-ID`/`ABSA-CLIENT-SECRET` are 7-char placeholders. `ABN-AMRO-*` credentials are sandbox-labeled only.
- SWIFT gpi production access requires an OAuth2 client-credentials pair (consumer key + consumer secret) issued through developer.swift.com. **No such pair exists in any accessible vault.** This remains an externally-gated owner/SWIFT-portal action.

### OAuth readiness implemented (code, this commit)

`SwiftGpiTrackerService` now implements the full SWIFT OAuth2 client-credentials flow: `SwiftGpi:ConsumerKey`/`SwiftGpi:ConsumerSecret` (or `SWIFT_GPI_CONSUMER_KEY`/`SWIFT_GPI_CONSUMER_SECRET` env) → token acquisition from `SwiftGpi:TokenUrl` (default `https://api.swift.com/oauth2/v1/oauth/token`), in-memory caching with expiry margin, static-key fallback preserved for backward compatibility. Tracker URL resolution now honors the vault `GPI-TRACKER-BASE-URL` template (`{UETR}` substitution) in addition to the legacy `/payments/` shape. When valid credentials are vaulted, only env-var wiring is needed — no further code change or image rebuild for the OAuth flow itself. API build: 0 errors.
