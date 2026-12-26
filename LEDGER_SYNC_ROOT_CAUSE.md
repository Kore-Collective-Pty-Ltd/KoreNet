# Ledger synchronization root cause and repair evidence

## Status

FIXED / TESTED: fabricated results in the six comprehensive ledger steps; missing backend execution; fabricated vault totals; lifecycle audit classification. Full vault synchronization, deployed backend compatibility and live notification delivery remain NOT VERIFIED. No live sync was invoked.

## Confirmed defects

`Common.Fabric/Services/LedgerSyncOrchestrator.cs` returned fixed successful counts for KoreLedger (15,000), CoreLedger (12,000), ULL (50,000), UAL (8,000), UBL (10,000) and KoreChain (25,000). ULL called `GetSystemStatusAsync`, not a synchronization operation. KoreChain also returned a fixed block height. Type-specific vault sync returned fixed counts without a vault execution receipt.

`VaultLedgerSyncIntegrity.IsComplete` checked aggregate result fields, but those fields could already be fabricated by the orchestrator. A predicate over fabricated inputs cannot establish execution.

`Common.Fabric/Clients/FabricGrpcClient.cs` additionally converted a deserialized null sync response into a locally constructed successful result. Its HTTP success check did not distinguish asynchronous acceptance from completion.

## Implemented corrections

- All six ledger steps call the existing `IUniversalLiquidityLedgerService.SyncLedgerAsync(ledgerType, ct)` operation, rather than health/status or fixed totals.
- The existing service delegates to `IFabricClient` and the existing `ull/sync-ledger` contract. No new endpoint was invented or called during this repair.
- A step accepts only a successful receipt with matching ledger identity, nonnegative count and a nondefault execution timestamp. Missing, failed or inconsistent receipts contribute zero completed entries and an explicit error.
- Returned counts and timestamps come from the backend result. No block height, synchronization total or time-based proof is manufactured.
- `SyncHash` is explicitly a digest of the normalized backend receipt. Additional data names it `NORMALIZED_BACKEND_SYNC_RECEIPT` and sets `ledgerContentVerified=false`. It is NOT a journal-state commitment, balance equality proof or bank posting receipt.
- Accepted steps record `LEDGER_SYNCHRONISED` in the existing audit trail, with correlation/causation IDs, timestamp, ledger identity, receipt digest and provenance. Failed steps record `LEDGER_SYNCHRONISATION_FAILED` and explicit result errors. Sync correlation IDs now include a GUID to avoid second-level collisions.
- HTTP 202 returns a pending/non-successful sync result; a null response is rejected. Sync errors no longer echo the raw backend response body.
- No vault-specific execution/receipt adapter was found on this path. The method now reports that condition, zero completed vaults and no hash rather than presenting fabricated success. The overall requested vault-sync operation cannot report completion in that condition.

## Evidence and limits

`KoreNet.API.Tests/VaultLedgerSyncIntegrityTests.cs` now includes six real-orchestrator tests, one per ledger type, using a strict mocked backend that returns exactly three entries. They verify the backend was called once, no health/status substitute was called, the actual count/time were retained and the lifecycle audit event was emitted.

Five cases reject failed, wrong-ledger, negative-count, missing-timestamp or null receipts. Another test proves missing vault execution does not invent counts. Existing stream-comparison tests cover duplicate, missing, gapped and divergent journal projections. The selected 135-case C# run passed with these tests included; see `TEST_RESULTS.md`.

The backend HTTP 202/null-response changes were compiled and source-reviewed; the mocked orchestrator tests do not directly exercise that HTTP transport. Live backend execution, TLS/workload identity entitlement and every requested ledger identifier's deployed contract remain unverified. No test demonstrates a deployed vault adapter or restart recovery.

## Remaining boundaries

- Supply a documented vault-specific operation with real scope and execution receipts; do not interpret account-sync totals as vault totals.
- Validate the backend contract in an isolated, non-submitting environment and add direct transport response tests.
- Complete EventBus/Teams delivery verification for the sync lifecycle audit path. An audit write alone is not evidence of broker or Teams delivery.
- Inventory the other merge/reconciliation/broadcast methods in this legacy orchestrator and the separate RailSync service before claiming comprehensive remediation. Fixed-looking merge/broadcast results elsewhere have not been validated by this change.
- `RailSync.Module/Services/LedgerSyncService.cs` uses process-local static dictionaries in the inspected implementation. Its synced labels are not restart durability.
- A synchronized ledger must retain its actual source classification. This change does not set a bank-posting, beneficiary-availability or spendability flag.

The source defects have not been causally linked to the four historical owner cases. Historical records were not rewritten.
