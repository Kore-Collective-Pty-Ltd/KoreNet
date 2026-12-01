# OMEGAFINAL × OMEGAFULL — Universal Settlement Bank-ACK Diagnostic & Finality Report

**Correlation ID:** `d8797bde-3d51-4f7d-9eab-43e762b91170`
**Report date:** 2026-10-09
**Scope:** Both SZL legs — `PAY-20261002-113D8D247FA6` (SZL 2,500,000 → Mrs. Ndafudha F. Dlamini, Swazi Bank SDSBSZMB, acct 77402433728) and `PAY-20261002-797A94675BF9` (SZL 4,500,000 → SIBUKO ACRES (PTY) LTD, Eswatini Bank SDSBSZMB, acct 77402012822, correspondent ABSAZAJJ)
**Live signals emitted:** `BANK_ACK_MISSING` on `korenet-settlement-errors` (CRITICAL, 2026-10-09T16:39:39Z) + Teams ops-channel alert (2026-10-09T16:41:17Z), both carrying the shared correlation ID.

---

## 1. Root Cause Report

**Primary classification: `AUTHORITY_INTEGRATION_GAP` — compounded by `INSTRUCTION_NEVER_DISPATCHED`.**

The missing `ACK_BENEFICIARY_CREDITED` is not a message that arrived and was dropped. The failure is upstream: **the bank-facing instruction was never created.** A full UETR coverage sweep across all 76 `uetr`-keyed tables in KoreNetProd shows both UETRs exist ONLY in `fabric.settlement_transactions`, `fabric.kore_id_anchors`, `fabric.uv_sync_ledger`, `fabric.uetr_sync_ledger` and `fabric.audit_ledger_reanchor`. They are absent from `payments.payment_instructions` (the standard bank pickup point — which itself has `clearing_rail=NULL` on every row ever written), `sovereign.settlement_instructions`, `persistence.dispatch_history`, `railsync.canonical_payment`, `railsync.bank_shadow_ledger`, `railsync.external_event`, `ledger.LedgerEntries`, `finality.payment_finality`, all `settlement.*` and `settlement_authority.*` tables, `fabric.nostro_transactions`, `escrow.*`, `sentinel.*`, `ops.txn_state`.

The original Oct-2 execution never reached the API (nginx `auth_request` 401 at the edge). The in-cluster resync then reconstructed internal state directly — posting + anchors + sync ledgers — without minting a deliverable bank instruction. Under the cheque/proxy model (agent = proxy for the bank, edge = proxy for KoreNet, Service Bus between them), **the cheque was never placed in the pickup drawer**: no bank node could collect anything, and no bank-origin ACK can exist.

- **No SDSBSZMB channel exists.** No bank-agent-node, bank-edge deployment, SWIFT interface, or host-to-host rail for Swazi/Eswatini Bank is deployed in either `default` or `korenet` namespaces.
- **The evidence path is a push webhook with no caller.** `inward-confirmation-ingestor` exposes `POST /api/v1/inward/{mt900,mt910,mt199,mt299,camt054}` behind `ICI_WEBHOOK_AUTH_ENFORCE=true` — nothing external calls it for these UETRs.
- **GPI oracle is empty.** `korenet-swift-gpi` (`swift-gpi-oracle`) returns no tracker events for either UETR. Its configuration has no external SWIFT endpoint — it is an internal oracle fed by internal callers.
- **MSSQL confirms zero external evidence:** `settlement.bank_ack` (0 rows), `settlement.inward_confirmations` (0), `settlement.bank_acknowledgements` (0 for these UETRs; table contains only 17 legacy `PG_MIGRATION` rows), `invariants.acknowledgement_events` (table entirely empty), `replay.v_UniversalSettlementFinality` (0), `settlement.settlements` (0), `railsync.bank_shadow_ledger` (0).

**Exact boundary:** KoreNet's evidence chain ends at `ACK_POSTING_ACCEPTED` (internal, `UNIVERSAL_SETTLEMENT_INTERNAL`, `fabric.kore_id_anchors`, `LOCAL_HASH_CHAIN`, `externallyAnchored=false`). Every downstream state — `BANK_SUBMITTED`, `BANK_RECEIVED`, `BANK_POSTING_ACCEPTED`, `BANK_CREDIT_CONFIRMED`, `BENEFICIARY_FUNDS_AVAILABLE`, `SETTLEMENT_FINAL` — is `PENDING_EXTERNAL` with no independent evidence.

**Secondary defects found:**

| Code | Defect | Evidence |
|---|---|---|
| `ACK_MONITOR_NEVER_ARMED` | `settlement.post_settlement_trigger` and `settlement.post_settlement_escalation` are **completely empty**. The `post_settlement_monitoring` step returned HTTP 200 on both legs but armed no trigger and raised no escalation — the missing-ack detector is a no-op. | Empty tables, KoreNetProd |
| `BANKCREDITCONFIRMED_CONFLATION` | Fleet-wide: 317 `escrow.EscrowSettlements` rows in `SETTLED_INTERNAL` carry `BankCreditConfirmed=true` while `SwiftDispatchSucceeded=false` — internal settlement recorded as bank credit. **Does not affect these two legs** (no escrow rows exist for them) but is a P0-class control defect on the payroll escrow path. | `escrow.EscrowSettlements` census |

## 2. Transaction Flight Recorder

| # | Transition | Dlamini | SIBUKO | Authority |
|---|---|---|---|---|
| 1 | Instruction created `INSTR-ESW-*` | 2026-10-02 ~16:33Z | 2026-10-02 ~16:34Z | KoreNet internal |
| 2 | Original edge execution attempt | 4 × nginx 401 (edge auth_request rejected; never reached app) | same | Edge — **no app evaluation** |
| 3 | Internal settlement POSTED | 2026-10-02 16:33:58 | 2026-10-02 16:34:21 | Internal (`fabric.settlement_transactions`) |
| 4 | GL posted / APO SPENDABLE | `gl_posted=1`, `SPENDABLE` | same | Internal |
| 5 | Governed resync (in-cluster) | 2026-10-09 — all 13 steps HTTP 200 incl. KIP resync + ULL broadcast | same | Internal |
| 6 | `PAYMENT` anchor | `fabric.kore_id_anchors` ACTIVE (created 2026-10-08 20:35Z) | same | Internal |
| 7 | `ACK_POSTING_ACCEPTED` anchor | ACTIVE, `EARLY_AUTHORITY`, `UNIVERSAL_SETTLEMENT_INTERNAL` | same | Internal — **early authority only** |
| 8 | Bank submission | **NONE — no rail exists** | **NONE** | Missing |
| 9 | Bank receipt / posting accept | NONE | NONE | Missing |
| 10 | MT910 / camt.054 / pacs.002 | NONE | NONE | Missing |
| 11 | `ACK_BENEFICIARY_CREDITED` | NONE | NONE | Missing |
| 12 | Escrow release | **N/A — no escrow record exists for either leg** | same | Not invoked |
| 13 | `BANK_ACK_MISSING` incident | Emitted 2026-10-09T16:39:39Z (Service Bus + Teams) | same | Diagnostic |

## 3. Authority Matrix

| Capability | KoreNet | Swazi / Eswatini Bank |
|---|---|---|
| Internal ledger update (`fabric.settlement_transactions`, GL, APO) | ✔ Evidenced | ✘ none |
| Shadow-ledger posting (`railsync.bank_shadow_ledger`) | ✔ Capability exists; **0 rows for these legs** | ✘ none |
| Bank core-ledger posting | ✘ **No connector deployed** | Unknown — no evidence either way |
| Posting-acceptance ACK | Internal self-ACK only (`UNIVERSAL_SETTLEMENT_INTERNAL`) | ✘ never received |
| Beneficiary-credit ACK | ✘ cannot originate | ✘ never received |
| Finality certification | Internal `LOCAL_HASH_CHAIN` only (`externallyAnchored=false`, `durable=false`) | ✘ none |

KoreNet bank agents are authoritative **inside KoreNet only**. No delegated bank authority is demonstrated — no credentials, endpoint, signing key, or integration agreement artifact for SDSBSZMB exists in the deployed estate.

## 4. RTN Diagnostic Report

| Component | State | Finding |
|---|---|---|
| `inward-confirmation-ingestor` (default) | `DEPLOYED_DISCONNECTED` | Webhook ingestor healthy; requires authenticated external POSTs. No caller for SDSBSZMB. |
| `payment-confirmation-fabric` (default) | `DEPLOYED_CONNECTED` | Healthy; consumes `ledger-events` topic — internal events only. |
| `payment-confirmation-reconciler` (default) | `DEPLOYED_CONNECTED` | Healthy; nothing to reconcile externally. |
| `korenet-swift-gpi` (korenet) | `MISCONFIGURED` (scope) | "swift-gpi-oracle" — internal oracle, no real SWIFT gpi endpoint configured; 0 events for both UETRs. |
| `inward-collector` (default) | `DEPLOYED_DISCONNECTED` | Healthy; nothing inbound. |
| SDSBSZMB bank-agent-node / edge / rail | **`MISSING`** | Not deployed anywhere in the fleet. |
| `settlement.post_settlement_trigger` / `_escalation` | `MISCONFIGURED` | Tables exist; monitor writes nothing — escalation machinery never armed. |
| Service Bus `korenet-servicebus.servicebus.windows.net` | `DEPLOYED_CONNECTED` | `BANK_ACK_MISSING` published successfully to `korenet-settlement-errors`. |

The RTN is **waiting for an event no external bank connector can currently produce.** Replaying internal events will not fix this — there is no original authenticated bank event to replay.

## 5. Ledger Reconciliation Report

- Internal position consistent: 2 rows `POSTED`/`gl_posted=1`/`SPENDABLE`, `fabric.settlement_transactions`, TRNs `STTL-202610021633581610` / `STTL-202610021634210692`, vault `KORE-VLT-4242141C-8008`.
- Ledger sync/merge resync completed 2026-10-09 with 0 internal variance.
- **External position: unverified.** No nostro movement, shadow-ledger entry, inward confirmation, or bank reconciliation row for either leg.
- `settlement.settlements` has no row for either TRN — the settlement-schema finality record was never created.
- Pay-pack "receiver ledger" section reflects internally-reported state; it is **not** bank provenance.

## 6. Escrow Exposure Report

- `escrow.EscrowSettlements` and `api.EscrowSettlements` queried by UETR and beneficiary account: **zero rows for either leg.** The escrow/multisig path was never invoked for these payments.
- **No premature release, no duplicate-release risk** on these transactions.
- ⚠ **Fleet exposure:** 317 `SETTLED_INTERNAL` escrows have `BankCreditConfirmed=true` with no SWIFT dispatch — recommend a separate P0 review of that release path (outside this transaction's scope but discovered here).

## 7. QGM / KoreChain Anchor Correction

- Our legs' anchors live in `fabric.kore_id_anchors`: 2 × `PAYMENT` + 2 × `ACK_POSTING_ACCEPTED` (`EARLY_AUTHORITY`).
- `qgm.QGMAnchors` holds only unrelated `DLQ_REPAIRED_REPLAYED` rows — no QGM finality anchor exists for these payments.
- KoreChain anchors are `LOCAL_HASH_CHAIN`, `externallyAnchored=false`, `durable=false` — integrity proofs over internal events, **not** external finality.
- Anchor taxonomy correction needed: distinguish `INTERNAL_POSTING` vs `BANK_ORIGIN_*` provenance in `evidenceLayer`.

## 8. Bank Evidence Register

| Evidence | Dlamini | SIBUKO | Status |
|---|---|---|---|
| MT910 / camt.054 / pacs.002 | — | — | **MISSING** |
| Bank posting acceptance | — | — | **MISSING** |
| Beneficiary credit | — | — | **MISSING** |
| Core-ledger posting ref | — | — | **MISSING** |
| Nostro / correspondent confirm | — | — | **MISSING** (ABSAZAJJ reference is instruction-only) |
| Internal `PAYMENT` anchor | ✔ | ✔ | Recorded |
| Internal `ACK_POSTING_ACCEPTED` | ✔ | ✔ | Recorded — internal authority only |

**Required from banks:** authenticated statement/credit evidence for UETRs `de97ae67-…` and `1ec87c6e-…` (amounts, beneficiary accounts `77402433728` / `77402012822`, value date 2026-10-02/09).

## 9. Remediation Change Set

Deployed during this session (already verified, non-financial):

- `korenet/api:77.7.64-providers-korechain` rolled to all three API deployments — restored real `KipResyncOrchestrator` + `UllBroadcastOrchestrator` (previously stubbed `provider_unavailable`).
- `KoreChain__Endpoint` corrected to `:8080/api`.
- Watchdog fleet repointed to PostgreSQL provider (per-service `KoreDb` — does not displace MSSQL as the settlement system of record).

Proposed (requires change control — **not yet deployed**):

1. `settlement.post_settlement_trigger` arming: wire `post_settlement_monitoring` step to actually insert armed triggers with SLA deadlines + escalation on breach.
2. Provenance-aware ACK taxonomy (`ACK_INTERNAL_POSTING_ACCEPTED` vs `ACK_BANK_*`) in `fabric.kore_id_anchors.evidenceLayer` and the callbacks controller.
3. Escrow `BankCreditConfirmed` fix: only set true on authenticated bank-origin evidence (317-row backfill review).
4. SDSBSZMB rail: deploy bank-edge/agent-node or contract SWIFT/h2h channel — **requires bank agreement**, cannot be self-remediated.
5. Tests: missing/delayed/forged/duplicate ACK, replayed settlement, DLQ recovery — `SettlementCallbacksRtnTests.cs` already covers callbacks; extend for authority-boundary cases.

## 10. Final Settlement Status

| Statement | Verdict |
|---|---|
| KoreNet internal settlement complete | ✔ POSTED, GL-posted, SPENDABLE — evidenced |
| Escrow released on these legs | N/A — no escrow record |
| Bank acknowledged receipt | ✘ no evidence |
| Beneficiary credited | ✘ no evidence |
| Funds available to beneficiary | ✘ **not established** |
| Settlement final | ✘ `PENDING_EXTERNAL` |

**Internal `POSTED`/`SPENDABLE`/`ACCC` is KoreNet's system of record, not proof either beneficiary was credited.** Action required from Swazi Bank / Eswatini Bank operations (bank-side trace on the two UETRs) plus a deployed or contracted SDSBSZMB evidence channel. No replacement payment, no re-transmission, no additional release should occur.
