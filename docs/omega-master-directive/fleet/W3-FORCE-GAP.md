# W3-FORCE-GAP — Forced/Bypass Payment Surface Remediation

**Scope:** remediation of the highest-risk payment surfaces flagged in `PAY-SURFACES.md` (GAP-2,3,5), `BYPASS-AUDIT.md`, and `STUBS-RUNTIME.md`. Endpoint contracts preserved; outcomes made truthful. Internal milestones are now explicitly evidence-class labelled; beneficiary credit / spendable / SETTLED / POSTED-verified are never derived from internal flags or caller assertions. No git commit made.

**Build verification:** `dotnet build KoreNet.API/KoreNet.API.csproj` — 0 errors; `KoreVault.Master` — 0 errors; `KorePaymentMirror.Module` — 0 errors (pre-existing MSB3277 Azure.Identity warnings only).

---

## 1. `KoreNet.API/Controllers/TransferExecutionController.cs`

| Endpoint | Before | After |
|---|---|---|
| `POST /api/v1/transfers/execute` | Required bank confirmation before persisting (already gated); response claimed `apoState="SPENDABLE"` with `settledAt=null` | Response now reports `apoState="POSTED"`, `bankConfirmationCaptured`, `evidenceClass="BANK_CONFIRMATION"`. SPENDABLE is no longer claimed pre-settlement. |
| `GET /api/v1/transfers/status` (anon) | `apoState = GlPosted ? "SPENDABLE" : "VISIBLE"` — spendable derived from internal flag | Looks up `IBankConfirmationLookup`; `apoState` is `SPENDABLE` only when bank confirmation **and** `SettledAt` exist, else `POSTED_UNVERIFIED`/`VISIBLE`. Adds `bankConfirmationCaptured`, `evidenceClass`. |
| `POST /api/v1/transfers/credit` | Set `Status=SETTLED`, `SettledAt`, `creditedAt`, `apoState=SPENDABLE` (already required bank confirmation, but unlabeled) | Unchanged gate; response now carries `evidenceClass="BANK_CONFIRMATION"`, `beneficiaryCreditEvidence="inward_confirmations"` so the credit claim is explicitly tied to bank-originated evidence. |
| `GET /api/v1/transfers/track` (anon) | `apoState` from `GlPosted` only | `apoState` now requires `bankConfirmed && SettledAt` for SPENDABLE; gpi/CREDITED stages already evidence-gated. |

**Remaining dependency:** `IBankConfirmationLookup.HasConfirmationAsync(uetr)` does not verify amount/currency match against the captured confirmation — beneficiary-credit evidence matching per `payment_truth.py` `EvidenceClass.BENEFICIARY_CREDIT` is only partially enforced (UETR-scoped).

## 2. `KoreNet.API/Controllers/LedgerController.cs`

| Endpoint | Before | After |
|---|---|---|
| `PUT /api/v1/ledger/update-status` | Caller wrote `GlPosted = request.Posted` directly; only the `true` direction was confirmation-gated | `GlPosted` is now evidence-derived both ways: `Posted=true` requires bank confirmation (409 `BANK_CONFIRMATION_REQUIRED`); `Posted=false` against an evidenced posting is refused (409 `EVIDENCED_GL_POSTING_LOCKED`); clearing is only permitted when no confirmation exists (repair of unevidenced flag). Response echoes `evidenceClass`/`bankConfirmationCaptured`. |
| `GET /api/v1/ledger/balance` (anon) | `spendableBalance`/`availableBalance`/`apoState.spendable` derived from `GlPosted && SettledAt` internal flags; `coreLedgerState="POSTED"`, `koreLedgerState="VERIFIED"` hardcoded | Spendable/available now sum **only** transactions whose UETR has a captured bank confirmation; settled-but-unconfirmed amounts are excluded and reported as `recordedOnlySettledBalanceExcludedFromSpendable`. Ledger-state fields now `"UNVERIFIED"`. |
| `POST /api/v1/ledger/sync-all` (anon) | Returned fabricated `status="SYNCED"`, `coreLedgerState="POSTED"`, `koreLedgerState="VERIFIED"`, `ullBroadcast=true`, `koreChainAnchored=true` while doing nothing | Now returns **501 `LEDGER_SYNC_NOT_WIRED`** — no sync was performed and none is claimed (same convention as the already-fixed `POST /ledger/post`). |

**Remaining dependency:** per-UETR confirmation checks in `balance` are N+1 over distinct settled UETRs; acceptable at current volumes, batch lookup would be better.

## 3. `KoreNet.API/Controllers/SettlementController.cs`

| Endpoint | Before | After |
|---|---|---|
| `POST /api/ledger/reconcile` | Marked settlement reconciled via internal `_reconciliationService` with no evidence-class labelling | Unchanged mechanics; response now declares `evidenceClass="INTERNAL_RECONCILIATION"`, `authoritative=false` — internal milestone only, never settlement/credit evidence. |
| `POST /api/vault/rebind` | Rebound vault on any settlement with a `VaultId`, no evidence check | Now requires a bank-originated confirmation for the settlement UETR (409 `BANK_CONFIRMATION_REQUIRED` otherwise; fail-closed if lookup unavailable). Response declares `evidenceClass="INTERNAL_VAULT_DELIVERY"`, `beneficiaryCredit=false` per `PaymentTruthControls` vault-promotion rule. |

**Notes:** `IBankConfirmationLookup` added as an optional ctor dependency (null ⇒ fail-closed) so existing manual/test constructions still compile; DI injects the registered scoped service in production. SettlementController's known production DI-activation issue is unchanged by this edit.

## 4. `KoreNet.API/Controllers/GfoForcedOperationsController.cs`

| Endpoint | Before | After |
|---|---|---|
| `POST /api/v1/payments/promote-to-live` | **`[AllowAnonymous]`**, returned unconditional `status="LIVE"`, `fundsSpendable=true`, `apoState="SPENDABLE"`, `FULLY_VISIBLE` for any input | `[AllowAnonymous]` removed (class `[Authorize]` applies). Looks up the persisted transaction; `LIVE`/`SPENDABLE` only when bank confirmation **and** `SettledAt` exist, else `PENDING_BANK_EVIDENCE` with truthful recorded state. Broadcast payload carries the same evidence-derived values. 404 when no transaction matches; 400 when neither koreId nor uetr supplied. |
| Forced ops 1–8, 10–19 via `ExecuteForcedOperation(Async)` (`force-post`, `force-visible`, `force-reconcile`, `force-ack`, `force-confirm`, `force-broadcast`, `lift-blanket`, `force-merge`, `force-release`, `force-credit`, `force-validate`, `force-integrate`, `force-reset`, `force-recalibrate`, `force-commit`, `force-sync`, `force-resync`[escrow], etc.) | Returned `success=true, status="EXECUTED"` with fabricated results (`glPosted:true`, `credited:true`, `reconciled:true`, `blockchainAnchored:true`, `apoState:"SPENDABLE"`, random latencies) while touching no backend | All now return **501 `FORCED_OPERATION_NOT_EVIDENCED`**: operation id, LICK signature and audit record (`GFO.<op>.Refused`) are still produced, but `success=false`, `evidenceClass="NONE"`, `status="NOT_WIRED"`. No state is claimed changed. |
| `POST /api/v1/settlement/force-settle` | Real gated path (rail eligibility + per-payment maker-checker approval + idempotency claim + LICK + settlement service evidence checks) | **Unchanged** — already the evidencing path. |
| `POST /api/v1/resync/force-resync` | Real gated path requiring `SETTLED_CONFIRMED` + settlement reference + rail eligibility + full KIP evidence | **Unchanged.** |
| `POST /api/v1/visibility/confirm` | Returned `lickAuthenticated=true`, `uvVerified=true`, `apoState="SPENDABLE"` with no verification performed | Returns `RECORDED_UNVERIFIED`: all verification/spendability flags `false`, `evidenceClass="NONE"`. |
| `POST /api/v1/broadcast/verify-all` | Returned `ALL_VERIFIED`, per-target `VERIFIED`/`INTACT` with no receipts | Per-target `UNVERIFIED`/`NOT_EVIDENCED`, `verified=0`, `evidenceClass="NONE"`. |

**Remaining dependency:** the 17 refused forced ops need real backend wiring (or formal retirement) before they can execute anything; callers integrating against `status="EXECUTED"` will now see 501 — intended fail-closed behaviour.

## 5. `KoreNet.API/Controllers/SettlementAuthorityController.cs`

| Endpoint | Before | After |
|---|---|---|
| `POST /api/settlement-authority/dpe/generate-synthetic-mt910/{eventId}` | Class-level `[Authorize]` only — routine creds could mint bank-looking MT910 evidence | Added `[Authorize(Policy = "ZeroTrust")]` (JWT roles claim **+** client certificate, per `Program.cs` policy) — same gate as other evidence-asserting paths. Response now marks `synthetic=true`, `authoritative=false`, `evidenceClass="SYNTHETIC_TEST_ONLY"`. |
| `POST /api/settlement-authority/usa/assert-finality/{eventId}` | Routine `[Authorize]` could assert settlement finality | `[Authorize(Policy = "ZeroTrust")]` added. |
| `POST /api/settlement-authority/usa/generate-assertion` | Routine `[Authorize]` could mint an assertion certificate that "overrides bank denial narratives" | `[Authorize(Policy = "ZeroTrust")]` added (same evidence-asserting family). |

**Remaining dependency:** `usa/withdrawal-ready/{eventId}` and `usa/treasury-booking/{eventId}` also generate evidence-grade documents under routine auth — candidates for the same ZeroTrust gate in a follow-up (not in the mandated edit scope).

## 6. `KoreNet.API/Controllers/PostSettlementController.cs`

| Endpoint | Before | After |
|---|---|---|
| `POST /api/payments/ingest/bank-ack` (anon) | `simulated=true, persisted=false` but minted an `ackId` receipt with no non-authoritative label | Adds `evidenceClass="NONE_SIMULATED"`, `authoritative=false`. |
| `POST /api/payments/ingest/settlement-confirmation` (anon) | Same — simulated `confirmationId` receipt | Same labels added. |
| `POST /api/payments/ingest/posting-visibility` (anon) | Same, plus `stateChanged=true` while persisting nothing | `stateChanged=false` + `evidenceClass="NONE_SIMULATED"`, `authoritative=false`. |
| `GET /api/payments/{koreId}/status` (anon) | Returned a fabricated `INITIATED` skeleton (random paymentId, zero amount, empty UETR) for **any** valid GUID | Queries `SettlementTransactions` by `PaymentId`; returns `found=false` when absent, else the real recorded status/amount/UETR/`SettledAt`/`GlPosted`. |

**Remaining dependency:** the three ingest stubs remain anonymous by contract; they persist nothing and are now explicitly non-authoritative, but a real ingestor path (`settlement.inward_confirmations` via the Inward Confirmation Ingestor) is the only evidence-producing route — these stubs should be retired or proxied to it.

## 7. `KoreNet.API/Controllers/VisibilityController.cs`

| Endpoint | Before | After |
|---|---|---|
| `POST /api/visibility/sync-omnivision` (anon) | `simulated=true` but layers hardcoded `coreLedger POSTED/verified:true`, `koreLedger ANCHORED/verified:true`, `apoState="SPENDABLE"` | All layers `UNVERIFIED`/`verified:false`; `apoState="UNVERIFIED"`, `evidenceClass="NONE_SIMULATED"`, `authoritative=false`. |
| `POST /api/visibility/sync` (anon) | `allSystemsSynced=true`, `apoState="SPENDABLE"`, per-target `SYNCED` with random latency — nothing synced | `allSystemsSynced=false`, `apoState/pipeline="UNVERIFIED"`, `simulated=true`, `evidenceClass="NONE_SIMULATED"`, `authoritative=false`. Per-target rows remain (contract) but are now explicitly simulated acknowledgements. |

## 8. `KorePaymentMirror.Module/Services/KorePaymentMirrorChainClient.cs`

| Aspect | Before | After |
|---|---|---|
| `CallAsync` fallback | On gateway failure **or** success-without-hash, always returned a deterministic `0x…` placeholder that `KorePaymentMirrorService` persisted as `TxHashMint/Settle/Redeem/Proceeds` — the documented `ChainMode` gate did not exist | Gate implemented: placeholder only when `KorePaymentMirror:ChainMode`/`KoreChain:Mode` (or `KOREPAYMENTMIRROR_CHAINMODE`/`KORECHAIN_MODE`) is explicitly `off|dry-run|dryrun|test|simulation|disabled` **AND** `DOTNET_ENVIRONMENT`/`ASPNETCORE_ENVIRONMENT` is not Production/Prod. Otherwise the call **throws `InvalidOperationException`** — no fake hash is returned or persisted (fail-closed upstream: no tranche write occurs). |
| Placeholder format | `0x` + sha256 (indistinguishable from a real hash) | `SIMULATED-PLACEHOLDER-` + sha256 hex — non-hex-prefixed, cannot pass tx-hash validation, self-describing as non-authoritative. |

**Remaining dependency:** `KorePaymentMirrorOptions` has no `ChainMode` property (file outside edit scope); the gate reads configuration keys directly. Tranche reconciler for `SIMULATED-PLACEHOLDER-*` rows created before this fix is still outstanding (was already tracked as v2 follow-up).

## 9. `KoreVault.Master/Controllers/KoreVaultMasterController.cs` — `GET /api/KoreVaultMaster/omniversal-manifest`

| Section | Before | After |
|---|---|---|
| `regulatory_sandbox.test_results` | Fabricated `ivms_compliance="100%"`, `throughput="1500 txs/sec"`, `false_positive_rate="0.7%"`, `sar_detection="99.3%"` | `status="NOT_REPORTED"`, `evidence_class="NONE"`, `authoritative=false`, all metrics `NOT_MEASURED` with an explicit note that prior figures were fabricated. |
| `compliance_controls` | Fabricated vendor list (Chainalysis/Elliptic/ComplyAdvantage), `refresh_rate="15s"`, approval tiers with `KoreID_Auto`/`KoreID_T5+` approvers and `UNLIMITED` tier-5 | `status="NOT_EVIDENCED"`, `authoritative=false`; monitoring/approval subsections marked `NOT_EVIDENCED`/`NOT_CONFIGURED` with empty approver/system lists. |

**Remaining dependency:** the rest of the manifest literal (balances, key-rotation schedule, arbitrage sample, activation commands) remains hardcoded and was out of the mandated compliance-metrics scope — flagged for a follow-up pass.

---

## Cross-cutting conventions applied

- **Evidence classes:** responses now carry `evidenceClass` ∈ {`BANK_CONFIRMATION`, `INTERNAL_RECONCILIATION`, `INTERNAL_VAULT_DELIVERY`, `SYNTHETIC_TEST_ONLY`, `NONE_SIMULATED`, `NONE`} mirroring `services/shared/payment_truth.py` `EvidenceClass` and `Common.Fabric/SettlementTruth/PaymentTruthControls.cs` `SettlementFactKind` — internal milestones are labelled and can never be promoted to beneficiary credit.
- **Spendable/SETTLED/POSTED-verified** require `IBankConfirmationLookup.HasConfirmationAsync(uetr)` (inward bank confirmation: MT910/camt.054/gpi) plus recorded settlement state where applicable.
- **Evidence-minting endpoints** (`generate-synthetic-mt910`, `assert-finality`, `generate-assertion`) gated behind `[Authorize(Policy = "ZeroTrust")]`.
- **Fabricated-success helpers** return 501 with named reason codes (`FORCED_OPERATION_NOT_EVIDENCED`, `LEDGER_SYNC_NOT_WIRED`) — same convention as the previously-fixed `LedgerController.PostToLedger`.
- **Placeholder chain hashes** replaced by fail-closed throw or clearly-marked `SIMULATED-PLACEHOLDER-*` values that cannot run in production config.
