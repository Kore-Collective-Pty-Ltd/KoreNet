# BYPASS-AUDIT — Payment/Settlement Write Paths vs Canonical Truth Controls

**Scope:** read-only audit of `C:\Code\KoreNetFinal\KoreNet` (Windows), performed
2026-xx. Canonical controls audited against:

- `Common.Fabric/SettlementTruth/PaymentTruthControls.cs`
- `Common.Fabric/SettlementTruth/PaymentTruthGuards.cs`
- `services/shared/payment_truth.py`
- `services/shared/fencing.py`

**Method:** grep for direct SQL writes to settlement/payment/ledger tables,
legacy endpoints and scripts that mark payments complete/settled without
evidence classes, webhook/callback handlers accepting beneficiary-credit claims,
retry/resubmit double-execution paths, and agent tools that write payment state.

**Finding count: 11** (4 HIGH, 5 MEDIUM, 2 LOW/NOTE).

---

## HIGH findings

### H1 — `Scripts/finalize_csrb_disbursements_20261020.py` — bulk `SETTLED` write with no truth decision or evidence class

- **Path:** `Scripts/finalize_csrb_disbursements_20261020.py:96-104` (Step 1),
  `:117-125` (Step 2), `:138-146` (Step 3 `SUPERSEDED`), `:158-166` (Step 4),
  `:177-186` (Step 5 `VOID-UNFUNDED-VAULT`); table `fabric.vault_forced_credits`.
- **What it does:** direct `UPDATE ... SET status='SETTLED',
  classification='CSRB_DISBURSEMENT', is_spendable=1, settled_at=SYSUTCDATETIME()`
  on payment/credit rows, predicate-guarded only on `status='PENDING'`.
- **What it bypasses:** every layer of `PaymentTruthControls` /
  `PaymentTruthGuards` — no `PaymentTruthDecisionRecord`, no
  `SettlementEvidenceClass.BeneficiaryCredit` fact, no destination-invariant
  evaluation. "Vault holds the balance" is an *internal* observation promoted to
  `SETTLED`/`is_spendable=1`, i.e. an `InternalVaultDelivery` outcome being
  promoted to beneficiary credit — exactly the promotion the directive forbids
  without the vault being named in the authenticated instruction
  (`PaymentTruthControls.EvaluateVaultCreditPromotion`, C# line 221).
- **Exploit/failure scenario:** any row in `fabric.vault_forced_credits` whose
  receiving vault coincidentally holds funds (or was funded by an unrelated
  leg) is marked beneficiary-settled and spendable. A mistaken correlation_id
  list (`SETTLE_IN_VAULT`, `SETTLE_TREASURY` hardcoded at lines 50-67) marks
  the wrong payment settled. There is no BeneficiaryCredit evidence class and
  no end-to-end completion gate — `is_spendable=1` can drive downstream
  spend/release on unverified money.
- **Recommended control point:** route the disposition through
  `services/shared/payment_truth.py` `OutcomeDecisionLog.record(...)` +
  `FactLedger.record_fact(BeneficiaryCredit, ...)` with authenticated
  counterparty evidence, or replace the UPDATE with a
  `PaymentTruthDecisionRecord` + evidence-fact write. At minimum, classify
  rows as `INTERNAL_VAULT_DELIVERY` and refuse `is_spendable=1` until a
  `BeneficiaryCredit` fact exists.

### H2 — `Scripts/rb_csrb_paired_wallet_funding_001.py` — beneficiary mutation + rail-status-as-beneficiary-credit

- **Path:** `Scripts/rb_csrb_paired_wallet_funding_001.py`
  - `:322-331` — `SET status='SETTLED', classification='VISIBLE_AND_SPENDABLE',
    is_spendable=1` merely because `settle_ref` is non-empty.
  - `:356-363` — `UPDATE fabric.vault_forced_credits SET
    beneficiary_account_number=?` — **mutates the beneficiary account after
    instruction authentication**, the exact thing
    `PaymentTruthControls.HashBeneficiaryIdentity` /
    `VerifyBeneficiaryIdentity` (C# lines 251-292) exists to reject.
  - `:403-420` — crypto lane: marks `SETTLED`/`VISIBLE_AND_SPENDABLE` when the
    liquidity-bridge API response `status` is `FINAL_SETTLED|SETTLED|
    COMPLETED|CONFIRMED|SUCCESS` — a *self-reported transport/rail status*,
    not a `BeneficiaryCredit` evidence class.
  - `:496-522` — fiat lane: same promotion from `status`/`rail.status` strings
    in the dispatch response.
  - `:566-640` — `INSERT INTO railsync.canonical_payment` writes directly to
    the canonical payment table (`finality_state='INSTRUCTION_RECORDED'`,
    honest but outside the truth controls' evidence register).
- **What it bypasses:** beneficiary-identity immutability, evidence classes
  (rail settlement ≠ beneficiary credit), and the canonical-payment write path.
- **Exploit/failure scenario:** an attacker or a buggy rail adapter returning
  `status="COMPLETED"` flips a vault credit to `VISIBLE_AND_SPENDABLE` with no
  counterparty evidence; a mistyped `destinationAccountId` silently rewrites
  the beneficiary account before dispatch, diverting funds with no identity
  check. Replayed correlation ids reuse deterministic UETRs
  (`uuid5`, line 349) so retries are safe — but the *state write* has no
  dedupe/decision gate of its own.
- **Recommended control point:** compute `pt_beneficiary_fingerprint` at
  instruction time and refuse the `beneficiary_account_number` UPDATE when the
  fingerprint drifts (there is already `pt_assert_beneficiary_unchanged` in
  `services/korepay/domain.py:129` — reuse it). Promote `SETTLED` only on a
  recorded `BENEFICIARY_CREDIT` fact; rail `COMPLETED` maps to
  `RAIL_SETTLEMENT` at most.

### H3 — `agents/orchestrator.py` + `core/settlement/engine.py` — `SETTLED` status with no decision, no evidence, in-memory ledger

- **Path:** `agents/orchestrator.py:36-101` (`process_payment`,
  `shadow_mode` parameter); `core/settlement/engine.py:62-96`;
  `core/ledger/engine.py:35-94`.
- **What it does:** `SettlementEngine.process` posts a double-entry ledger
  entry and emits `status="SHADOW_SETTLED" if shadow_mode else "SETTLED"` to
  `korenet-settlement-events` (line 78) and returns `status="SETTLED"` (line
  92). There is no `PaymentTruthDecisionRecord`, no evidence class, no
  beneficiary-identity fingerprint, no beneficiary-credit check. The ledger
  is **in-memory** (`self._accounts`, `self._entries` dicts) — balances are
  lost on restart while the emitted `SETTLED` event is already on the bus.
- **What it bypasses:** all five PaymentTruthGuards controls — decision
  records, evidence classes, destination invariant, atomicity, durable
  dedupe (its idempotency index is also in-memory).
- **Exploit/failure scenario:** any caller passing `shadow_mode=False` mints
  a `SETTLED` bus event downstream consumers can treat as truth; a process
  restart silently zeroes balances, so the same payment can be re-executed
  (no durable dedupe) — double-pay. `shadow_mode` defaults to `True`, but the
  flag is caller-controlled with no gate.
- **Recommended control point:** delete the `SETTLED` vocabulary from this
  engine (emit `INTERNAL_POSTING`/`LEDGER_ENTRY` at most) or route through
  `payment_truth.OutcomeDecisionLog` + durable `FactLedger`; persist the
  ledger or mark it explicitly non-authoritative.

### H4 — `Scripts/promote_emergency_payroll_customer_layer_omega777.py` — internal settlement equated to beneficiary bank credit

- **Path:** `Scripts/promote_emergency_payroll_customer_layer_omega777.py`
  `:88-119` (`beneficiary_bank_credit = settled_amount` fallback, evidence
  string `"korenet_settlement_equals_beneficiary_credit"` at `:108`), then
  `POST /api/v1/client-apps/update` balance updates at `:334-348`.
- **What it does:** when no partial bank credit is recorded in
  `config/portal/beneficiary_bank_credits.json`, it sets
  `beneficiary_bank_credit = settled_amount` — i.e. assumes internal KoreNet
  settlement **is** the beneficiary credit — then pushes spendable M1
  balances to customer-facing portals.
- **What it bypasses:** the `BeneficiaryCredit` evidence class requirement
  (`SettlementEvidenceClass.BeneficiaryCredit` requires authenticated,
  authoritative counterparty evidence matching payment id + amount +
  currency). Here the "evidence" is our own settlement row.
- **Exploit/failure scenario:** if the upstream "SETTLED" payroll rows were
  themselves written without counterparty credit (see H1/H2), this script
  launders that into customer-visible spendable balances — fabricated
  beneficiary credit shown to end users.
- **Recommended control point:** require a captured counterparty credit
  (ICI `/api/v1/evidence?uetr=` MT910/camt.054) per payment before promoting;
  never default `bank_credit = settled`. Treat missing evidence as
  `NOT_EVIDENCED` and cap the promotion at the evidenced amount.

---

## MEDIUM findings

### M1 — `Scripts/rb_gab_cyrus_usd_9500000_settlement_001.py` — direct UPDATE of settlement signer fields

- **Path:** `Scripts/rb_gab_cyrus_usd_9500000_settlement_001.py:218-224`.
- **What it does:** `UPDATE [escrow].[EscrowSettlements] SET
  "TreasurySignerName"=?, "TreasurySignature"=?, "TreasurySignedAt"=?` with an
  owner-override marker (explicitly *not* a LICK signature, per `:236-238`),
  then inserts an `audit_trail` row.
- **What it bypasses:** signature/decision controls on a settlement table —
  a self-documented override is written directly; the marker string is not a
  verifiable signature, so downstream readers cannot distinguish it from a
  real signature unless they parse the free-text marker.
- **Exploit/failure scenario:** any SQL write path (or future script copying
  this pattern) can populate signer fields without a key-backed signature;
  audit readers must trust free-text.
- **Recommended control point:** write overrides to a dedicated
  `escrow.settlement_overrides` table with a structured `override_type`
  column, or require a `PaymentTruthDecisionRecord`-equivalent row before the
  signer UPDATE.

### M2 — `Scripts/execute_forced_credits_playbook.py` — orchestrates forced-credit "fix" POSTs without decision records

- **Path:** `Scripts/execute_forced_credits_playbook.py` (whole file; write
  actions at `:332-344` `_post` helper, fix dispatch around `:780`, GFO/ULL
  forced ops list `:97-114`).
- **What it does:** scans vaults for "forced credits", auto-releases holds in
  `AUTO_RELEASE_HOLDS` (`:76`), POSTs fix actions to bank-bridge/Sentinel/GFO
  endpoints, and emits `"status": "COMPLETED"` GFO sessions (`:909`).
- **What it bypasses:** no `payment_truth`/`PaymentTruthControls` reference
  anywhere in the file (verified by grep); hold-release decisions are
  classification-heuristic (`:629-639`) with no durable decision record or
  evidence class.
- **Exploit/failure scenario:** a misclassified hold (e.g. `FraudHold` vs
  `BlanketHold`) can be auto-released and a "COMPLETED" forced-credit session
  recorded without any settlement-truth artefact; downstream dashboards read
  `COMPLETED` as truth.
- **Recommended control point:** every release/fix action should emit an
  `OutcomeDecisionLog` record + `SettlementFact` before POSTing; the
  `COMPLETED` status should be renamed to reflect "operations executed", not
  "credit settled".

### M3 — `Scripts/rb_csrb_paired_wallet_funding_001.py:566-640` — direct INSERT into `railsync.canonical_payment`

- **Path:** `Scripts/rb_csrb_paired_wallet_funding_001.py:556-640`.
- **What it does:** inserts canonical payment rows with
  `finality_state='INSTRUCTION_RECORDED'`, `economic_finality=0`,
  `reconciliation_status='PENDING_EVIDENCE'` directly via SQL.
- **What it bypasses:** the canonical payment store's own write path —
  `railsync.canonical_payment` is presumably owned by the rail-sync service;
  bypassing it means no idempotency check against that service's dedupe
  (mitigated only by the script's own `uetr OR kore_id` SELECT at `:556-561`,
  which is a check-then-insert race).
- **Exploit/failure scenario:** two concurrent runs (or a run racing the
  canonical service) can double-insert the same UETR if the service's unique
  constraint is absent; also `metadata_json.bankInstructionSent: false` is
  honest but the row sits in the canonical table as if rail-owned.
- **Recommended control point:** POST to the rail-sync service's own API
  (which owns dedupe/fencing) instead of raw SQL; if SQL is unavoidable,
  rely on a DB unique constraint on `uetr`/`kore_id` and document it.

### M4 — Webhook surface inventory: `services/external_integrations/vale_webhook_endpoint.py` — payment/transfer initiation gated only by a shared service key

- **Path:** `services/external_integrations/vale_webhook_endpoint.py:73-122`
  (`_vale_write_gate`), `:265-368` (`/api/vale/payment`, `/api/vale/transfer`).
- **What it does:** `POST /api/vale/payment` and `/api/vale/transfer` initiate
  real external payments; the `before_request` gate requires
  `X-Kore-Service-Key` matching any of `KORENET_SERVICE_SECRET`,
  `CRM_API_KEY`, `CRM_SERVICE_SECRET`, `PAYROLL_CRM_API_KEY`, or
  `CRM_SERVICE_API_KEYS` entries — four unrelated secrets all accepted for
  money movement.
- **What it bypasses:** no payment-truth decision, no per-counterparty auth,
  no beneficiary-identity check — just a bearer-equivalent shared secret.
  `/webhooks/vale` (`:125-194`) delegates signature verification to
  `WebhookManager` (`fabric_first_external_integration_service.py:90`); if
  that verifier is absent/misconfigured the comment claims fail-closed but
  the endpoint itself performs no local check.
- **Exploit/failure scenario:** any holder of the CRM or payroll service key
  (widely distributed) can initiate Vale payments/transfers; compromise of
  the weakest of the four secrets = money movement. A forged webhook body
  with a missing/invalid signature depends entirely on downstream
  `WebhookManager` enforcement.
- **Recommended control point:** require a dedicated `VALE_SERVICE_KEY` (or
  mTLS/Workload Identity) for `/api/vale/*` mutations; verify the Vale webhook
  signature locally (fail-closed when secret unset) before calling
  `handle_webhook`, and record a `SettlementFact`/`TransportAck` — never a
  beneficiary-credit fact — from webhook payloads.

### M5 — `services/korepay/app.py` + `services/koretreasury/app.py` — `mark_settled` decision is caller-supplied and (koretreasury) unreachable

- **Path:** `services/korepay/app.py:359-369` (`/api/v1/payments/{id}/settled`),
  `services/koretreasury/app.py:464-475` (`/api/v1/sweeps/{id}/settled`);
  contract in `services/korepay/domain.py:144-219` and
  `services/koretreasury/domain.py:641-660`.
- **What it does:** `mark_settled` requires a `decision` dict supplied **in
  the request body** by the caller. The domain validates shape
  (`fail_closed|accept_for_purpose` + scope/rule/evidence/decider/nextAction)
  but the *caller mints the decision* — there is no check that the decider is
  an authorised component or that `evidence` points at a real
  `BeneficiaryCredit` fact.
- **What it bypasses:** `PaymentTruthDecisionRecord` authority is supposed to
  come from the decision *system*, not the party requesting the state change.
  A caller can self-issue `accept_for_purpose` with any evidence string.
- **Exploit/failure scenario:** any authenticated service (or the public
  endpoint if unauthenticated) can mark a payment settled by posting a
  well-formed decision object; `koretreasury`'s `SettledReq` model
  (`app.py:195-196`) lacks the `decision` field entirely, so its `mark_settled`
  **always raises** — a latent defect masking the same self-attestation issue.
- **Recommended control point:** decisions must be looked up server-side from
  a durable `OutcomeDecisionLog` by `decisionId`, not accepted inline; verify
  the `evidence_ref` resolves to a recorded `BENEFICIARY_CREDIT` fact before
  applying `mark_settled`. Fix `koretreasury` `SettledReq` to carry
  `decision_id`.

---

## LOW / NOTE findings

### L1 — `Scripts/` estate: only 13 of 1022 `.py` files use `payment_idempotency.py`

- **Path:** `Scripts/payment_idempotency.py` (the guard); adopters listed by
  `grep -rln PaymentIdempotency Scripts/` — 13 files including
  `emergency_payroll_run.py`, `rb_gab_cyrus_*`, `rb_owner_settlement_dispatch_001.py`.
- **What it bypasses:** double-execution protection is opt-in per script.
  Hundreds of `execute_*.py`/`rb_*.py` payment/transfer scripts have no
  idempotency marker, no durable dedupe, and (per H1-H4 pattern) write
  settlement state directly.
- **Exploit/failure scenario:** re-running any unguarded executor after a
  timeout/partial failure double-dispatches the payment; there is no shared
  `ISettlementExecutionGuard`/`PaymentDedupe` enforcement point.
- **Recommended control point:** make `PaymentIdempotency.assert_not_executed`
  a required preamble for every `execute_*`/`rb_*` script that touches money
  (lint/CI check), or funnel all dispatch through `services/korebank-ledger`
  propose-only + runbook-executor which already enforces dedupe.

### L2 — `core/settlement/engine.py` + `core/ledger/engine.py` — in-memory authoritative-looking state

- **Path:** `core/ledger/engine.py:37-39` (`self._accounts`, `self._entries`,
  `self._idempotency_index` all in-memory); `core/settlement/engine.py:90-96`.
- **What it bypasses:** durability of both the ledger and the dedupe index.
  Restart loses balances and idempotency markers while `SETTLED` events are
  already published.
- **Exploit/failure scenario:** post-restart re-execution of the same payment
  (see H3); balance drift between replicas.
- **Recommended control point:** persist via the existing `EventStore`/SQL
  pattern used by `korepay`/`korebank-ledger`, or explicitly mark the engine
  as non-authoritative simulation and forbid `SETTLED` vocabulary.

---

## Verified-clean surfaces (for the record)

- `services/korepay/app.py` + `domain.py` — propose-only; `mark_settled`
  requires durable decision (see M5 for the self-attestation caveat);
  idempotency via pinned aggregate id + SQL unique constraint (`:301-321`).
- `services/korebank-ledger/app.py` — propose-only pacs.008; beneficiary
  drift check at `:329-338`; JSONL dedupe store.
- `services/korechain-settlement/app.py`, `services/koretreasury/app.py`,
  `services/korefx-treasury/app.py`, `services/korecollateral/app.py` —
  propose-only; settlement stops at `*_PROPOSED` + runbook gate.
- `services/koresettle/app.py` — full `payment_truth` integration:
  `OutcomeDecisionLog`, `PaymentDedupe`, `JsonlDedupeStore`, fail-closed
  `_require_decision` (`:171-240`).
- `services/mt910-force-api/main.py` — durable-decision-gated posting;
  beneficiary credit only from captured counterparty evidence
  (`_fetch_credit_evidence`, `:247-279`); in-process idempotency register
  (`:172-205`) — note it is in-memory (single-replica caveat).
- `services/inward-confirmation-ingestor/ici/` — HMAC fail-closed
  (`security.py:24-44`), provenance gate refuses internal/self-issued
  statements (`provenance.py:108-130`), capture-only (no state writes).
- `services/escrow-webhook/app.py` — HMAC-SHA256 required (fails closed when
  `ESCROW_WEBHOOK_SECRET` unset, `:94-108`), payload-hash dedupe, truthful
  "received_and_recorded" receipts only.
- `services/bank-agent-node/bank_agent/app.py` — `PairingGuard` on push
  intake (`:417-429`), RTN classification; observation conduit only.
- `services/shared/escrow_settlement_submitter.py` — exemplary: verified
  bank acknowledgement required, caller cannot supply `settlementRef`,
  `fencing.SubmissionJournal` idempotency + in-flight recovery, chain-id +
  genesis-hash assertion.
- `settlement_roots/engine.py` — `SETTLED`/`BANK_ACCEPTED`/`RECONCILED`
  reachable only via evidence methods; no manual status API; hash-chained
  audit.
- `unified_settlement/engine.py` — own evidence model: finality provider,
  DLT leg finality, ledger variance check before `SETTLED` (`:1046-1093`).
  Note: parallel implementation, does not import `payment_truth` — contract
  divergence risk if the canonical controls evolve.
- `services/finalisation-orchestrator/app.py` — leader fencing + signed
  approval envelopes; executor gates remain authoritative.

## Cross-cutting observations

1. **Two truth-control dialects coexist.** C# `PaymentTruthControls` /
   `PaymentTruthGuards`, Python `payment_truth.py`, `mt910-force-api`'s inline
   `pt_*` contract, `korepay/domain.py`'s fallback contract, and
   `settlement_roots`/`unified_settlement` bespoke engines all implement
   overlapping-but-not-identical contracts. Findings H3 and the L-notes show
   paths that satisfy *a* contract but not *the* canonical one.
2. **"Durable decision" is caller-minted in korepay/koretreasury/mt910**
   (M5). The decision-record pattern is enforced structurally but not
   authoritatively — the requesting party supplies the decision. Recommend a
   server-side decision lookup by id.
3. **`fabric.vault_forced_credits` is a write magnet.** At least two Scripts
   (H1, H2) plus `rb_settlement_identity_repair_001.py`,
   `backfill_gfo36_transaction_parties.py`, `rb_payroll_finality_11m_cancel_001.py`
   (grep hits at `:741`, `:324/413/504`, `:209`, `:132`) write settlement
   state there directly. Recommend a DB-level guard (view + INSTEAD OF
   trigger, or revoke direct UPDATE and force all writes through a
   truth-controlled service).
