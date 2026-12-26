# Settlement remediation test results

## Current status

**Interim report — the full requested verification campaign is not complete.**

Date: 2026-12-24. Baseline: `49945da42ed`. Branch: `fix/settlement-lifecycle-evidence-remediation`. Runtime: Python 3.13.3 on Windows. No production deployment, payment execution, replay, ledger mutation or historical-record change was performed by these tests.

## Executed tests

### Gateway existing baseline

Command:

```text
python -m pytest services/bank-core-gateway/tests/test_vault_linkages.py -q -p no:cacheprovider
```

Result: **5 passed**, exit 0. Tests import the gateway and inspect local registry/routing metadata; no posting client is called.

### Reproduction before corrections

New file: `services/bank-core-gateway/tests/test_gateway_truth.py`.

After correcting a test-harness issue on Windows (asyncio creates an internal socketpair before outbound sockets can be denied), the initial nine-case regression suite produced **8 failed, 1 passed**, exit 1. Failures reproduced:

- Connector health sends POST to `/api/posting/apply`, rather than using non-mutating GET `/health`.
- HTTP 202 response is reported as a completed posting.
- An empty HTTP 200 body is reported as a completed posting.
- Posting-status responses omit the gateway's internal-ledger provenance.
- HTTP 503 history reads return an empty list instead of surfacing dependency failure.

The initial all-failing socketpair run was a harness failure, not defect evidence, and is excluded from source-defect counts.

### After gateway corrections

Command:

```text
python -m pytest services/bank-core-gateway/tests/test_gateway_truth.py services/bank-core-gateway/tests/test_vault_linkages.py -o addopts= -q -p no:cacheprovider
```

Environment for pytest commands:

```text
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
PYTHONDONTWRITEBYTECODE=1
```

Result: **18 passed in 4.45s**, exit 0.

Coverage: nine original regression cases, four invalid-authorization cases, and five existing linkage/routing tests. Synthetic fixtures replace member identities and posting calls; outbound socket connections are denied in the new regression suite, and backend HTTP interactions use `httpx.MockTransport`. Asyncio's event loop is initialized before applying the outbound connection guard. No application server or background worker is started.

Valid-posting response-classification tests deliberately mock successful signature verification; they test response semantics, not real credential validity. Invalid-authorization tests exercise the actual verification function with a synthetic secret and missing, malformed, expired or invalid signature inputs. These are unit tests, not proof of production bank entitlements or account credit.

**FIXED / TESTED, gateway scope only:** read-only backend health probe; non-final response handling for HTTP 202 or incomplete HTTP 200 receipts; posting-status provenance; history dependency failures no longer converted into fabricated empty-success balances.

### Diff verification

`git diff --check`: exit 0, no whitespace errors in tracked changes.

## C# baseline reproduction and repair

Available SDKs include .NET 10.0.116, 10.0.204 and 10.0.303. SDK absence is not the blocker.

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore --filter FullyQualifiedName~SettlementCallbacksRtnTests --verbosity minimal
```

Result: exit 1, `NETSDK1004`, assets not yet generated in the new worktree. No C# test executed.

```text
dotnet restore KoreNet.API.Tests/KoreNet.API.Tests.csproj --locked-mode --verbosity minimal
```

Initial result: exit 1, `NU1004`: existing API dependency-graph lock files disagreed with current project dependencies, including references to `Common.Fabric`. Failures included MessagingRail.Adapters.Module, Quest.Module, KoreRouter.Module and other modules. No dependency changes were made during that initial diagnostic attempt.

### Owner-approved lock-file repair and re-verification

The owner approved a scoped repair. NuGet regenerated locks using:

```text
dotnet restore KoreNet.API.Tests/KoreNet.API.Tests.csproj --use-lock-file --verbosity minimal
```

Result: exit 0. Exactly **47 tracked packages.lock.json files** changed, all within the requested API-test dependency graph. No project files, package declarations, feeds, global lock policy or security settings changed. The unrelated older lock files elsewhere in the repository were not refreshed.

The lock diff includes additional existing drift, surfaced explicitly for review rather than silently treated as a YamlDotNet-only delta:

- YamlDotNet resolutions 16.3.0 -> 18.1.2, plus stale project dependency snapshots.
- Seven locks previously resolving Microsoft.Bcl.Cryptography 10.0.2 and System.Security.Cryptography.Pkcs 9.0.4 now resolve 10.0.16, matching existing Common/Fabric declarations. No cryptography algorithms or authentication controls changed.
- The API test lock aligns SignalR and related Microsoft packages from 10.0.11 to 10.0.13 and MessagePack/Annotations from 2.5.302 to 2.5.303. MSTeamsNotification.Module already declares SignalR VersionOverride 10.0.13, and the baseline API lock already resolves MessagePack 2.5.303.
- Several project dependency snapshots now reflect existing Google.Protobuf lower bounds 3.28.2/3.28.3 instead of stale 3.36.2 bounds. This did not change a resolved Google.Protobuf version in the reviewed diff. Assembly-version conflicts remain visible and require separate follow-up.

A subsequent verification using the original **--locked-mode** restore command succeeded, exit 0. **FIXED / TESTED:** the NU1004 restore failure for this project graph. Broader dependency alignment remains explicitly called out for review; changes are uncommitted.

Targeted test attempt:

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore --filter FullyQualifiedName~SettlementCallbacksRtnTests --verbosity minimal -m:2
```

Result: exit 1, after production dependencies and the API assembly built. The test project fails with `CS0246` at `KoreNet.API/Tests/SettlementCallbacksRtnTests.cs:513`: missing `TruthGuardConflictSweep`. Repository search finds test references but no declaration. The truth-guard tests also reference the associated sweep method; do not delete checks or add a fake production type merely to make compilation pass.

The build also reports existing `MSB3277` assembly conflicts including Google.Protobuf, Microsoft.Graph and Azure.Security.KeyVault.Secrets. These were not suppressed. At this stage, no C# tests had run; the subsequent source/test repair below supersedes that execution blocker.

### Test compilation and reconciliation diagnostic repair

Following the owner's instruction to repair the tests:

- Removed an unused sweep stub from `SettlementCallbacksRtnTests`; it was not part of the actual `ITreasuryTransferService` interface. No regression assertions were removed.
- Restored the missing concrete `TreasuryTransferService.SweepTruthGuardConflictsAsync` diagnostic and result record. It uses the existing decision-history classifier, bounds the DLQ scan, audits results, and adds an idempotent review marker while preserving the original failure reason. It never changes transfer/movement status, requeues work, authorizes release, settles or posts funds. No endpoint or automatic worker invocation was added.
- Added three regression cases for genuine conflicts remaining closed/unchanged and invalid batch bounds, plus assertions that review tagging preserves the original failure reason and FAILED status.

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore --filter "FullyQualifiedName~SettlementCallbacksRtnTests|FullyQualifiedName~TruthGuardReconciliationTests" --verbosity minimal -m:2
```

Intermediate result: compilation succeeded; **32 passed, 4 failed, 0 skipped**, total 36. The four failing assertions were retained for the production repair:

1. `CreditEvidence_PostsSettlementLegs`
2. `Rejection_PostsReversalLegs`
3. `PostingAccepted_TransitionsLedgerFinalityAcknowledged`
4. `CreditEvidence_PostingFailure_IsFailSoft_AndSurfaced`

Initial source tracing showed the callback controller injected `ISettlementLedgerPostingService` but its RTN handler did not invoke it. The failures exposed missing production wiring, not broken assertions. The existing corridor verification and scope-check helpers also needed connection before enabling callback-triggered ledger writes. These were repaired together in the subsequent change below.

Independent no-build/no-restore execution of `TruthGuardReconciliationTests`: **13 passed, 0 failed, 0 skipped**, exit 0. Gateway regression rerun: **18 passed in 5.08s**, exit 0. `git diff --check` for the changed service and C# tests: exit 0.

At that intermediate stage, test compilation and DLQ diagnostics were fixed, but four RTN callback integration failures remained. The completed callback repair and final results below supersede that intermediate failure status.

### Completed RTN callback/test repair

The RTN handler now invokes the existing ledger settlement, reversal and acknowledgment functions only after checking the exact buffered request bytes with the existing corridor verifier, binding the issuing institution to the instruction's bank role, and validating transaction scope. Credit evidence is assessed by the existing `RtnEvidenceAuthority` policy before status changes; missing evidence amount/currency is no longer replaced with instruction values. Verified attestation is passed to finality projection. Application startup now registers the existing verifier and binds its existing trust-options section.

The repair also:

- Keeps posting acceptance non-terminal, refuses conflicting terminal evidence, and prevents delayed early acknowledgments from releasing terminal transfers.
- Allows an already-completed credit callback to retry a failed ledger posting without appending another beneficiary-credit anchor in the tested sequential retry case.
- Surfaces ledger failures through `ledgerPostingError`, structured audit and the existing `korenet-settlement-errors` bus. Broker-skipped or unavailable delivery is recorded separately rather than reported as accepted delivery.
- Uses the actual verified signature header, not an ordinary digest presented as a signature, in the bank-truth feed. Unattested informational updates do not feed that truth boundary.
- Reports storage exceptions as server failures instead of misclassifying them as unknown transfers.
- Preserves all original regression assertions; positive test fixtures now carry explicit synthetic economics and institution identity. Tests use generated local certificates, in-memory stores and test doubles only. No live bank, queue, Teams or financial endpoint was called.

Final command:

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore --filter "FullyQualifiedName~SettlementCallbacksRtnTests|FullyQualifiedName~TruthGuardReconciliationTests|FullyQualifiedName~SettlementCallbackAuthorizationTests|FullyQualifiedName~SettlementLedgerPostingTests" --verbosity minimal -m:2
```

**Result: exit 0; 97 passed, 0 failed, 0 skipped**, including all four originally failing callback cases. This includes real-verifier checks using generated certificates and signed synthetic payloads, rejection of changed raw bytes, missing/unverifiable credentials, incomplete evidence and scope mismatches, bank-role binding, retry recovery, terminal-state ordering, error-bus accepted/skipped delivery, storage failures and the existing internal ledger lifecycle tests.

The final locked-mode restore also passed (exit 0). The final gateway regression rerun passed **18/18 in 4.63s**, exit 0. The changed source files pass `git diff --check`. Existing MSB3277 assembly-version warnings remain visible; no warnings or security controls were suppressed.

**Completion scope:** callback/test compilation blockers and the four callback integration defects are **FIXED / TESTED** with synthetic inputs. The entire repository test suite, shared projection callers/resync workers, durable inbox/restart recovery, live notification delivery and member-bank rollout configuration are **NOT VERIFIED** by this run. No production deployment, payment replay or historical-record update occurred.

A null `ledgerPostingError` means no exception was surfaced, not that a bank posting receipt exists: the existing ledger service intentionally no-ops when dispatch legs do not exist. Actual ledger/bank posting receipts remain the evidence of execution. Before deployment, validate the configured corridor trust certificate and instruction-to-institution mappings against the member integration contract. No production trust material or credentials were changed.

## Shared projection, ledger-sync and expanded verification

The new shared-projection baseline deliberately produced **13 failed, 0 passed** before corrections. Failures exposed acceptance advancing to settlement, unsupported/default transport and incomplete economics entering tracking, and unauthenticated/inconsistent credit reaching finality calls. Assertions were retained.

The repair now assesses shared credit against the existing authority policy before minting/advancing, requires explicit supported transport and instruction economics, stops posting acceptance at instruction acceptance, preserves evidence-carried economics, and records USETTL in the actual Universal Settlement provider while retaining legacy declared labels only as metadata. Positive tests cover verified-credit provenance and explicit USETTL/economics; the provider tracking helper is tested directly without executing dispatch.

The comprehensive ledger steps now call the existing backend synchronization operation rather than health/status or fixed counts. Strict backend doubles verify actual receipt counts/time, identity matching and lifecycle audit classification. Failed, null, inconsistent or incomplete receipts and missing vault execution cannot fabricate success. The receipt digest is explicitly not a ledger-content equality proof. See `LEDGER_SYNC_ROOT_CAUSE.md` for remaining adapter/transport limits.

Final rebuilt selected command:

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore --filter "FullyQualifiedName~RtnFinalityProjectionRegressionTests|FullyQualifiedName~VaultLedgerSyncIntegrityTests|FullyQualifiedName~SettlementCallbacksRtnTests|FullyQualifiedName~TruthGuardReconciliationTests|FullyQualifiedName~SettlementCallbackAuthorizationTests|FullyQualifiedName~SettlementLedgerPostingTests" --verbosity minimal -m:2
```

**Result: 135 passed, 0 failed, 0 skipped; exit 0**, .NET 10. This includes all 97 earlier selected cases, 17 shared-projection/provider cases and 21 ledger-sync/integrity cases. Output: `C:\Users\BRYANM~1\AppData\Local\Temp\devin.exe-overflows\shell-2f57c9-5a30585e85282678\content.txt`.

Additional existing isolated regressions, after inspecting their test doubles/non-network seams:

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-build --no-restore --filter "FullyQualifiedName~PayShapCreditAcknowledgementTests|FullyQualifiedName~PayShapRailProviderLimitTests|FullyQualifiedName~NostroSettlementEligibilityPolicyTests" --verbosity minimal
```

**Result: 22 passed, 0 failed, 0 skipped; exit 0.** No live scheme submission or routing change occurred. These are separate, non-overlapping test classes: **157 C# cases passed across the two commands**, not one full-repository test run.

Gateway final rerun using the command above: **18 passed in 4.30s**, exit 0. `git diff --check`: exit 0, with existing CRLF-to-LF notices for lock files. MSB3277 assembly conflicts remain visible. No dependency declarations, security controls or warning settings changed.

**Limits:** live backend transport, vault sync adapter, accounting/economic-finality walk, concurrent/restart recovery and full repository coverage are not established by these passes. The backend client's HTTP 202/null-response changes were compiled and source-reviewed; the new orchestrator tests mock its enclosing ULL service rather than directly exercising that HTTP transport. Read-only production queries were performed separately and are documented in `R45M_RECONCILIATION.md`; they were not part of synthetic tests.

## Latest accounting and broker-handler remediation

The initial new regression command selected accounting-prerequisite and failed-handler cases. After correcting a test double's return type (a harness compile issue, not a source defect), the source baseline produced **21 failed, 1 passed, 0 skipped**. Sixteen failures exposed missing accounting validation/generated records; five exposed exceptions swallowed by the consumer.

The accounting projection no longer creates Nostro confirmations/balances, treasury bookings, GL or subledger references from credit evidence. It requires existing owner-recorded flags, references, timestamps and consistent progression, then calls the existing reconciliation engine. The sixteen negative cases and one positive reconciliation-interface case now pass. This validates canonical prerequisites, not journal-content authenticity or deployed producer integration.

`RtnAckProjectionConsumer` now propagates processing failures for the existing `MessageBus` abandon/redelivery path. Error routing uses sanitized metadata and stable observation-specific IDs. Audit/broker outages or a skipped notification cannot turn a failed handler into success. A second reproduction run produced **6 failed, 9 passed**: five missing-record outcomes were still silently completed and one non-promoting observation was unaudited. Those cases are now repaired too. Missing records remain retryable; policy-restricted observations against an existing record are audited without claiming credit. QGM correlation uses the event correlation/KoreID, not its source label; the publisher now includes the required correlation metadata.

Final rebuilt command:

```text
dotnet test KoreNet.API.Tests/KoreNet.API.Tests.csproj --no-restore --filter "FullyQualifiedName~RtnFinalityProjectionRegressionTests|FullyQualifiedName~RtnAckProjectionConsumerRegressionTests|FullyQualifiedName~VaultLedgerSyncIntegrityTests|FullyQualifiedName~SettlementCallbacksRtnTests|FullyQualifiedName~TruthGuardReconciliationTests|FullyQualifiedName~SettlementCallbackAuthorizationTests|FullyQualifiedName~SettlementLedgerPostingTests|FullyQualifiedName~PayShapCreditAcknowledgementTests|FullyQualifiedName~PayShapRailProviderLimitTests|FullyQualifiedName~NostroSettlementEligibilityPolicyTests" --verbosity minimal -m:2
```

**Result: 191 passed, 0 failed, 0 skipped; exit 0**, .NET 10. One rebuilt selected run now includes the previous 157 cases, 17 new accounting-prerequisite cases and 17 consumer failure/outcome/correlation cases. Log: `C:\Users\BRYANM~1\AppData\Local\Temp\devin.exe-overflows\shell-db47a1-76b809731a90156b\content.txt`.

Parallel gateway rerun: **18 passed in 4.57s**, exit 0. `git diff --check`: exit 0 with existing lock-file newline notices. MSB3277 warnings remain visible. No package/configuration/security-policy changes were needed in this phase.

**Limits:** no physical broker, SQL container or restarted process was exercised. The consumer tests invoke real private handlers with scoped service doubles and verify failure propagation/outcome handling; they do not establish a deployed durable HTTP inbox, scheduled backoff, live Teams delivery or exactly-once execution. PCF's process-local outbox and complete producer/receipt reconciliation remain unresolved. The direct 22-file feature diff was inspected in parallel; findings are in `UNIFIED_SETTLEMENT_ARCHITECTURE.md`. No feature port, merge or production mutation occurred.

## Latest correlation and evidence-notification retry verification

The new correlation baseline compiled and ran **16 cases: 13 failed, 3 passed**. Lookup had accepted the first matching record despite a contradictory UETR, another supplied identifier matching another payment, or duplicated UETR records; malformed UETRs could also reach tracking minting. The shared projection now rejects malformed supplied UETRs before lookup/minting, checks known UETR consistency and rejects identifiers that match multiple payment records before tracking success, truth-fact recording or advancement. Dashed, compact and URN forms retain matching behavior. No historical identifiers or records were rewritten.

Rebuilt the same ten-class C# command above: **207 passed, 0 failed, 0 skipped**, exit 0, 10s. Log: `C:\Users\BRYANM~1\AppData\Local\Temp\devin.exe-overflows\shell-a34b7b-5baf63fb85415b9a\content.txt`. The previous 191 cases remain plus 16 correlation cases. SQL-provider translation/concurrency testing is still separate from EF InMemory testing.

PCF retry regressions first produced **3 failures**. `ledger_api._publish_decision` advanced its cache before all notifications were enqueued; `_ingest` skipped duplicates even if the prior attempt had persisted evidence and then failed to enqueue. The repair advances the cache only after enqueue completion, rebuilds entry/lifecycle notifications and decisions from `IngestResult.event` (the canonical stored event) on validated duplicates, and returns a sanitized 503/error event on enqueue failure. Duplicate conflict/tenant checks remain in the existing store; no second evidence insert or payment execution is performed.

```text
python -m pytest services/payment-confirmation-fabric/tests/test_ledger_live.py -o addopts= -q -p no:cacheprovider
```

**87 passed**, exit 0, 14.85s. Test processes disabled broker configuration and bytecode/plugin/cache side effects. Two existing FastAPI startup deprecations remain visible. Tests cover same-store retry and recreating store/outbox/cache with an injected persistence double; neither is a real SQL/broker/process-restart proof.

Black initially found formatting issues in the new blocks; these were corrected. The baseline `ledger_api.py` also fails whole-file Black at HEAD; only the changed range is format-verified to avoid unrelated formatting churn. Final checks pass for the complete test file and `ledger_api.py` changed lines 266–375. The unrelated whole-file baseline formatting issue remains documented, not suppressed.

Final combined rerun after formatting:

```text
python -m pytest services/payment-confirmation-fabric/tests/test_ledger_live.py services/bank-core-gateway/tests/test_gateway_truth.py services/bank-core-gateway/tests/test_vault_linkages.py -o addopts= -q -p no:cacheprovider
```

**105 passed in 8.49s**, exit 0: 87 PCF +18 gateway. The same isolated broker/bytecode/plugin/cache test settings were used. Final `git diff --check` passes; existing lock-file newline warnings remain. No production worker or payment-submission endpoint was started.

**Remaining recovery boundary:** `events.LedgerOutbox` is still process-local. An accepted enqueue is not durable commit or broker delivery, and a process crash after a successful response still requires a transactional outbox/recovery mechanism. Historical balance-delta reconstruction, discrepancy-outbox atomicity, backoff, physical dead-letter/restart and concurrent multi-instance behavior are not established by this repair. Do not mark full durable recovery complete.

## Latest durable balance-comparison recovery

**IMPLEMENTED locally:** `DurableBalanceObservations` replaces the production ingest notification path's process-cache comparison. It reuses the existing tenant-scoped SQL operational-state store under `LEDGER_BALANCE_OBSERVATION`. Each event ID is its operation ID. A cursor update and its immutable comparison-history row commit in the existing single versioned SQL transaction; no second database, new financial ledger or grants were introduced. `_process_ingest` invokes it only after evidence persistence, including canonical duplicates, and uses its result for the outbox notification.

`MssqlStateStore.load_operation` performs a bounded tenant/domain/operation lookup in existing immutable `StateHistory`, validates the record ID and payload hash, and returns the original version/payload. Retrying an old event recovers its original predecessor/comparison even after later observations advance the cursor. Bounded optimistic-concurrency retries reload the committed predecessor; ambiguous commit acknowledgments are recovered from history on inbox retry, never by blindly repeating an unidentifiable write. A duplicate committing between the history and cursor reads is rechecked. Missing or conflicting history fails rather than recomputing a different comparison.

Partitioning includes tenant, institution, account, ledger ID/type, currency/asset, source and channel. Snapshots retain original evidence identity and authority. Comparisons have both evidence IDs and versions, finite numeric validation and the weaker observation's authority. `comparisonScope: DURABLE_OBSERVATION_ORDER` explicitly denotes SQL-accepted observation order, **not bank transaction chronology, financial flows or a manufactured balance**. The first admitted snapshot establishes a baseline without a delta; no historical backfill, bank post, payment or balance mutation is performed.

**PREPARED, NOT APPLIED:** `20261224_ledger_state_observations.sql`, after the inbox migration. It admits the seventh explicit operational-state domain while preserving enabled/trusted finite constraints and repeat-chain guards. Readiness now requires that domain. Existing writer/reader permissions, financial/AI controls, USETTL + Universal Settlement and mandatory bank-ledger/bank-system posting remain unchanged. A disposable-SQL comparison-recreation regression was added and deliberately not selected.

Tests cover service recreation with persistence doubles, interruption after observation commit/before notification, delayed retry after a later observation, ambiguous commit acknowledgment, CAS contention, concurrent distinct/duplicate observations, partition isolation, conflicting replay, missing/corrupt history and tenant-scoped historical SQL lookup. The concurrency tests use threads against a transactional persistence double; they are not physical SQL-lock/process/broker verification.

Final broader command with production/test SQL and broker connection settings cleared in the subprocess and plugins/bytecode/cache disabled:

```text
python -m pytest services/payment-confirmation-fabric/tests services/bank-core-gateway/tests/test_gateway_truth.py services/bank-core-gateway/tests/test_vault_linkages.py -k "not test_sql" -o addopts= -q -p no:cacheprovider
```

**438 passed, 28 deselected, 4 FastAPI deprecation warnings in 9.33s**, exit0. Replaces overlapping418/388/214 counts; the SQL exclusion count increased by the newly prepared balance-comparison integration case. Black/whitespace verification passed on touched Python code/tests with inherited lock newline warnings. C# was not changed or rerun; prior207 remains historical. No SQL fixture, migration, production worker, broker, deployment, live financial operation, historical/balance mutation, commit, merge or push occurred.

**REMAINING:** physical SQL schema/history/locking/deadlock/process-restart and broker verification; remaining accounting/operator-ingest/caller/producer inventory, transaction evidence, complete lock review/reports and canonical-main integration. The local notification path now has durable balance-comparison recovery; physical runtime behavior remains unverified. Delivery is still at-least-once, and evidence, observation state and outbox are separate recoverable commits, not one cross-store transaction.

## Prior reconciliation-manifest and balance-observation repair

**IMPLEMENTED locally:** reconciliation now journals one immutable tenant-scoped recovery manifest covering the original run summary, derived evidence, completion/match/unmatched notifications and discrepancy work. The existing inbox processor completes the whole manifest before marking its outcome delivered. A crash before any notification, after the first, or after all notifications but before completion is recovered from persisted doubles without caller retry; repeated notifications remain idempotent. Empty-evidence runs also use the journal. This is recovery across separate commits, not an all-record SQL transaction.

Run identity now covers the complete reconciliation-item dataclasses, policy and manual-match input instead of only IDs/amount/currency/keys. Duplicate item identities fail rather than silently replacing one another. API run IDs are tenant-scoped, and matched-notification keys include both expected and actual IDs. Reconciliation uses the existing authenticated-principal dependency. Raw request `authorityLevel` claims are capped at KORENET_INTENT; authoritative derived evidence requires tenant-matched canonical stored ledger events. Missing/foreign evidence returns409 rather than being silently ignored. Manual-match actor is bound to the authenticated principal, not payload text. Canonical derived events receive the configured application tenant. No roles/grants, PNR, kill-switch, owner authority or financial-execution paths were altered.

**Balance regressions:** eleven new cases failed against the prior code: six partition-isolation cases, weakest-observation authority, numeric equality, and three invalid/nonfinite financial values. Balance comparison keys now include tenant, institution, account, ledger ID/type, currency, asset and source system/ID. Equal numeric balances do not emit zero changes; comparison authority cannot exceed either observation. Output includes both evidence IDs and `comparisonScope: PROCESS_OBSERVATIONS`. Finite-value validation occurs before evidence writing and before inbox journaling. No missing balance or historical delta is inferred.

The broader unit run initially exposed two legacy HTTP tests relying on unauthenticated reconciliation. They now provide explicit authenticated test identities and the current inbox contract; all original escalation/idempotency assertions remain. Positive canonical-bank-evidence, negative raw-authority, authenticated actor, missing/foreign evidence and frozen-manifest-conflict cases pass.

Final command (broker and production/test SQL connection environment settings cleared in the subprocess; plugins/bytecode/cache disabled):

```text
python -m pytest services/payment-confirmation-fabric/tests services/bank-core-gateway/tests/test_gateway_truth.py services/bank-core-gateway/tests/test_vault_linkages.py -k "not test_sql" -o addopts= -q -p no:cacheprovider
```

**418 passed, 27 deselected, 4 deprecation warnings in 9.02s**, exit 0. A missing/non-dictionary reconciliation-completion outcome also stays pending rather than being acknowledged. This replaces the overlapping388/183/167 Python counts. Black checks pass for the changed queue/API and full test files; edited ledger model/engine and truth-mesh test ranges were formatted. Whitespace checks pass with inherited dependency-lock newline warnings. C# was unchanged; prior207 remains historical, not a new run. No SQL integration case, real broker, migration, production worker or live financial operation was executed.

**REMAINING:** durable balance cursor/predecessor/delta recovery and ordering across real restarts/concurrent consumers; physical SQL/schema/locking/broker/process-restart tests; remaining accounting/operator-ingest/caller inventory, transaction evidence, lock review, reports and canonical-main integration. Balance observations remain process-local and explicitly labelled, not proof of bank posting/availability. The whole reconciliation notification gap is repaired in the local manifest path; production behavior is not verified. Existing migrations remain unapplied. USETTL + Universal Settlement and mandatory bank-ledger/bank-system posting requirements are unchanged. No commit, merge, push, deployment or historical/balance mutation.

## Prior write-ahead inbox remediation and broader unit verification

**IMPLEMENTED locally:** `DurableLedgerInbox` reuses the SQL operational-state store and the existing durable outbox's versioned claim, lease, retry/backoff and terminal-state engine under the separate `LEDGER_INBOX` domain. `_ingest` journals accepted canonical evidence before `_process_ingest` can write it. Completion is persisted only after the processor returns; a stored outcome is returned idempotently for completed duplicate batches. Incomplete processing returns HTTP202 and an inbox reference. Pending/terminal queue status is not a bank posting or customer-availability receipt. Health includes inbox status; startup checks and starts both workers, and failures stop the pipeline before watcher startup.

The existing evidence duplicate comparator is reused as a static, unchanged validation function. Canonical snapshots retain original economics, source authority, provenance and timestamps; cross-tenant or conflicting duplicate batches are rejected before evidence writes. Ingest authentication remains in place before canonical construction/journaling, with positive/negative HTTP tests. No JWTs, bearer credentials, new grants, approval verifiers or financial execution paths were added.

Synthetic fault injection exercises interruption after journal persistence, after evidence insertion and before the inbox completion write. Recreated services recover from persisted doubles without provider redelivery or a second evidence insertion. Other regressions cover changed duplicate economics/authority, conflicting events inside one batch, completed replay, HTTP202 vs200, unauthenticated rejection, tenant isolation, startup-failure cleanup and automatic local processing with broker delivery disabled. A discrepancy record whose first alert enqueue fails now re-enqueues idempotently on retry instead of silently skipping the notification.

**PREPARED, NOT APPLIED:** `20261224_ledger_pipeline_inbox.sql`, after the outbox-domain migration. The finite schema now admits six explicit application domains; enabled/trusted checks and existing history integrity are retained. Migration guards avoid replacing an already-enabled/trusted newer domain set during chain reapplication. The disposable SQL fixture includes the inbox migration; no SQL fixture or migration was executed in this verification.

Broader verification command:

```text
python -m pytest services/payment-confirmation-fabric/tests services/bank-core-gateway/tests/test_gateway_truth.py services/bank-core-gateway/tests/test_vault_linkages.py -k "not test_sql" -o addopts= -q -p no:cacheprovider
```

**388 passed, 27 deselected, 4 deprecation warnings in 9.10s**, exit 0. This covers the selected full PCF unit suite and both gateway regression files, replacing the overlapping183/167 counts. The test process explicitly cleared broker, ledger/state writer, SQL integration and common SQL connection environment settings; automatic pytest plugins, bytecode and pytest cache writes were disabled. SQL cases were deliberately not selected. No live SQL connection/migration, broker, production worker, payment or historical/balance mutation was performed. The existing FastAPI event-hook deprecations remain visible. C# was unchanged; its prior207-test result was not rerun in this batch.

**REMAINING:** physical SQL locking/concurrency/schema and actual process/broker restart verification; balance-delta reconstruction/atomicity; whole reconciliation-run notification recovery; the broader accounting/operator-ingest/integration work. The inbox is a durable write-ahead recovery boundary, **not a claim of one cross-store SQL transaction or exactly-once delivery**. Changes remain local, uncommitted, unmerged and undeployed. USETTL + Universal Settlement and mandatory bank-ledger/bank-system posting requirements are unchanged.

## Prior durable-outbox implementation and verification

**IMPLEMENTED locally:** production `ledger_api.OUTBOX` now uses `DurableLedgerOutbox(STATE.store)`, reusing the tenant-scoped MSSQL operational-state store and its version/CAS + state/history transaction. Enqueue commits before returning success. Pending/delivered deduplication, leases, attempt counts, exponential backoff, bounded due-batch reads, aggregate status counts and dead-letter records are persisted. Ambiguous broker delivery is retryable with the original deterministic message ID; this is at-least-once, not exactly-once delivery. No raw dependency error is written into queue payloads.

Application startup verifies the queue's schema/storage before starting recovery; shutdown stops the notification worker. Tests cover object recreation with a shared persistence double, competing/stale claims, lease expiry, last-attempt crashes, retry exhaustion, acknowledgment-storage failure, tenant scope, required metadata, configuration rejection and automatic worker start/delivery/stop. The existing versioned SQL writer's transaction and bounded-query contracts are separately tested with connection doubles.

**PREPARED, NOT APPLIED:** `pcf/migrations/20261224_ledger_outbox_state_domain.sql` extends the existing finite application-domain constraint with `LEDGER_OUTBOX`. Existing state/history integrity checks and grants are retained. The schema probe previously selected only column-level constraints while the existing domain migration creates a table-level constraint; it now recognizes that canonical table-level constraint and requires an enabled/trusted constraint. Database-identity verification remains unchanged. The migration must follow the existing operational-state domain migration before deployment.

Final isolated command:

```text
python -m pytest services/payment-confirmation-fabric/tests/test_durable_outbox.py services/payment-confirmation-fabric/tests/test_ledger_live.py services/payment-confirmation-fabric/tests/test_state_mssql.py services/bank-core-gateway/tests/test_gateway_truth.py services/bank-core-gateway/tests/test_vault_linkages.py -k "not test_sql" -o addopts= -q -p no:cacheprovider
```

**167 passed, 21 deselected, 4 deprecation warnings in 8.25s**, exit 0. This replaces—not adds to—the earlier overlapping Python counts. Broker configuration, automatic pytest plugins, bytecode and pytest cache writes were disabled in the test process. The live SQL selections were intentionally excluded: no database provisioning, migration, SQL mutation, real queue or production worker was executed. Two new optional isolated-SQL tests cover outbox recreation/tenant/delivery deduplication and claim-version/expired-lease recovery, but were not executed. The SQL fixture now applies the complete application migration chain in its disposable database when explicitly run.

New outbox module/tests and the complete ledger-live test file pass Black; edited source ranges were formatted. Existing unrelated whole-file formatting and FastAPI event-hook deprecations remain visible. `git diff --check` passes with inherited lock-file newline warnings. C# sources were not changed in this batch; their last selected verified result remains 207 passed, not a new C# run.

**NOT VERIFIED / REMAINING:** real SQL schema/locking/concurrency, physical broker failure/acceptance, actual process restart, throughput and operational notification delivery require controlled runtime validation. Evidence ingestion and outbox creation are still separate transactions; a crash before enqueue depends on evidence redelivery. A durable inbox/evidence-commit boundary, discrepancy/balance-delta atomicity and the remaining shared lifecycle/integration work are not complete. No payment was executed/replayed, no historical record/balance or agent grant/governance control was altered, and nothing was committed, merged, pushed or deployed.

## Requested scenario matrix

This matrix reports this session's executed verification, not tests merely discovered in source.

| # | Requested scenario | Current verification |
|---|---|---|
| 1 | Internal ledger posting | TESTED: existing internal reservation/posting lifecycle with in-memory EF and substituted ADO posting seams; no production accounting mutation |
| 2 | Ledger synchronization | TESTED: all six steps use strict mocked backend execution receipts and emit lifecycle audits; invalid receipts and missing vault adapter cannot invent counts. Live sync and vault integration NOT VERIFIED |
| 3 | Genuine bank-core posting confirmation | NOT VERIFIED; no actual bank posting performed |
| 4 | Missing bank confirmation | TESTED at gateway and RTN callback boundaries for missing/insufficient evidence; full reconciliation pending |
| 5 | HTTP 200 | TESTED: complete synthetic receipt versus empty response body |
| 6 | HTTP 202 | TESTED: remains pending, never automatically POSTED |
| 7 | Delayed callback | TESTED: delayed EARLY_ACK cannot release a terminal transfer; durable asynchronous delivery remains NOT VERIFIED |
| 8 | Duplicate callback | TESTED: sequential completed-credit retry recovers ledger posting without a second bank-credit anchor; concurrency/restart behavior NOT VERIFIED |
| 9 | Invalid callback signature | TESTED: real verifier accepts locally signed synthetic evidence and rejects changed raw bytes; absent/rejected/unverifiable credentials cannot mutate/post |
| 10 | Out-of-order events | TESTED at RTN boundary: opposing terminal evidence conflicts and late acknowledgment does not release; durable event ordering remains NOT VERIFIED |
| 11 | Missing UETR | TESTED: signed synthetic credit can correlate by instruction ID without UETR; broader correlation recovery NOT VERIFIED |
| 12 | Incorrect SWIFT dependency | TESTED: unknown/missing transport cannot default to SWIFT, and the actual Universal Settlement tracking helper records USETTL while retaining a legacy declared label only as metadata; no payment rerouted. Deployed end-to-end propagation NOT VERIFIED |
| 13 | Invalid credentials | TESTED with synthetic gateway inputs and generated corridor certificates; no production credentials accessed |
| 14 | Wrong settlement adapter | NOT VERIFIED |
| 15 | Rejected payment | TESTED for authenticated RTN reversal integration and in-memory ledger lifecycle; not end-to-end bank execution |
| 16 | Returned payment | NOT VERIFIED |
| 17 | Duplicate execution prevention | TESTED: committed reservation reuse and prevention of reversal after settlement in isolated lifecycle tests; concurrent/restart execution NOT VERIFIED |
| 18 | False-positive bank confirmation | TESTED for gateway classification, callback scope/authority and the shared projection's credit authority and acceptance boundaries; downstream accounting/finality and other callers remain pending |
| 19 | False-negative bank confirmation | NOT VERIFIED end-to-end; callback ledger-integration omissions are fixed with synthetic tests |
| 20 | Recovery after restart | NOT VERIFIED; only same-process ledger-error retry tested; durable inbox/outbox recovery remains pending |

## Remaining verification and integration

- Complete architecture/call-chain inventory and feature-delta review before broader changes.
- Review the regenerated dependency locks and existing version drift before integration. The C# compile and callback test blockers are resolved; retain the new authority checks and regression assertions during review.
- Implement and execute remaining lifecycle, synchronization, durable recovery, callback, idempotency and reconciliation regressions.
- Run applicable ISO schema, lint, integration, security and broader regression checks in isolation.
- Complete the four read-only forensic traces; record unavailable evidence separately.
- Review and integrate the feature branch and remediation into canonical main by a non-destructive route. No merge, commit, push or deployment has been performed in this worktree.
