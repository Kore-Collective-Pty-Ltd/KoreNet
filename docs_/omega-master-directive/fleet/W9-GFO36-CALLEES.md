# W9-GFO36-CALLEES — inner-fence wiring for gfo36 delegated callees

**Wave:** 9 · **Agent:** W9-GFO36-CALLEES · **Branch:** `fix/omega-portal-img` (uncommitted working tree; the three targets are repo-root `*.py`, `Scripts/` is gitignored)

**Task:** W8-MEGA-2 wired the *outer* batch fence in `Scripts/execute_gfo36_confirmed_runbooks.py` but flagged that direct invocation of any delegated callee bypasses it entirely. This wave wires the three unwired money-moving callees so the inner dispatch paths are themselves fenced.

Canonical refs: `services/shared/payment_truth.py`, `Scripts/payment_idempotency.py` (`PaymentGuard`, `record_script_decision`, `wire_idempotency_key`), pattern per `Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py` (W8-PACS008 — **verified already wired, skipped**).

## Callee verification

| File | Status |
|---|---|
| `Scripts/citibank/execute_citibank_pacs008_1b_elaine_papa.py` | **Already wired (W8-PACS008)** — `PaymentGuard` claim on `CITIBANK-PACS008:{uetr}` before `connector.initiate_payment`, finish acknowledged/rejected/indeterminate, `record_script_decision`, deterministic `idempotency_key=f"PACS008-{uetr}"`. Verified lines 55-67, 454-579. Skipped per task. |
| `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py` (repo root, 2214→~2400 lines) | **Wired this wave** — see below. |
| `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0.py` (repo root, 1136→~1400 lines) | **Wired this wave** — canonical runner + module; own `main()` runs 2 hardcoded payments. |
| `rerun_18_payments_gfo_777_full_t0.py` (repo root, 1304→~1450 lines) | **Wired this wave** — SINGLE FUNNEL for both gfo36 gfo777 legs AND its own 18-payment `main()`. |

## Dispatch-leg map (what was actually money-moving)

### `rerun_18_payments_gfo_777_full_t0.py`

- `_quantum_handshake()` — POST `{API_BASE}/api/quantumhandshake/initiate` (line ~86).
- `_run_777_for_payment()` — THE funnel: per payment, 1 handshake POST + 777 LICK-signed op POSTs (`GFO_OP_ENDPOINT` ops 1-16 → force-* endpoints incl. `ledger/force-post`, `settlement/force-settle`, `credit/force-credit`, `vault/force-release`; ops 17-777 → `/api/v1/gfo/gfo/execute`) + 3 UV APO transition POSTs (`railsync/uv/{tx}/transition` → DEPENDABLE/AVAILABLE/SPENDABLE) + 4 read-only tracker GETs. Fail-closed on any non-2xx (`FailClosed`).
- `_generate_pay_pack()` — reportlab PDF only, no dispatch.
- `main()` — loops all 18 `build_payments()` txns through the funnel; per-payment failure doesn't abort the batch.
- Callers: `Scripts/execute_gfo36_confirmed_runbooks.py::_run_gfo777` calls `_run_777_for_payment` for legs `mlg_wf_10m` (txn from `_build_mlg_wf_txn`, slug `gfo36_mlg_wf_10m_citi`) and `mlg_bofa_10m` (txn from `build_payments()` slug `p10_10m_usd_medialaw_bofa_iolta`, then source/beneficiary/reference overridden from prep params).

### `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0.py`

- `KoreNetClient.post/get` — the HTTP layer (mTLS + JWT + LICK HMAC, 5-attempt 5xx retry with pinned idempotency key).
- `_quantum_handshake()` + `_run_gfo_777_for_txn()` — same shape as rerun (777 ops + UV walk + trackers) for the 2 hardcoded `PAYMENTS` (`30k_regions_leslie_vierheilig` $30K, `50k_mlg_iolta` $50K — fixed UETRs/transactionIds).
- `main()` — runs both payments, fail-closed return 1 on first `FailClosed`.
- Imported by `rerun_18_payments_gfo_777_full_t0` (client/helpers) and by the gfo36 batch (`KoreNetClient`, `JWT_PATH_*`, `LICK_KEY_PATH` overrides).

### `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py`

- **Exactly ONE real dispatch:** `submit_to_production_rail()` → POST `{api}/v1/payments/settle` (was the only `requests.*` call in the file). Everything else — phases 0-14, MT103/PACS.008 generation, all trace/ledger/certificate/OTT/remittance artifacts, the Final Pack PDF — is locally generated documentation with **fabricated settlement claims** (see Honesty sweep).
- `execute()` runs all phases then calls `submit_to_production_rail` at the end; exceptions around it were swallowed into `production_rail: {status: error}`.

## Wiring applied

### Shared pattern (both gfo777 files)

Helpers added to `execute_wf_ach_gfo_777_full_regions_mlg_iolta_t0.py` (imported by `rerun_18`):

- `_gfo777_payment_id(txn)` → `GFO777-FULL:{slug}` — stable per-payment identity; fresh `transactionId`/`uetr`/`koreId`/`trn` UUIDs deliberately excluded.
- `_gfo777_instruction(txn)` → slug + amount/currency/rail/railType/secCode/settlement + full source & beneficiary tuples + reference. Same economic instruction across reruns → same hash → dedupe; mutated instruction → `PaymentConflict` (fail closed).
- `_gfo777_begin(txn)` → `PaymentGuard().claim(...)` before ANY POST; raises `DuplicateSubmission` (acknowledged prior — never resubmit) / `IndeterminateSubmission` (prior outcome unknown — reconcile, never auto-resubmit). `PaymentConflict` propagates.
- `_gfo777_end(...)` → `finish("acknowledged")` + `record_script_decision(accept_for_purpose, evidence_ref=gfo777-summary:{out_dir}/GFO_777_SUMMARY_{transactionId}.json)` only after the full 777-op + UV + tracker sequence succeeds.
- `_gfo777_fail(...)` → `finish("indeterminate")` + `fail_closed` decision on ANY exception mid-run (partial dispatch is ambiguous — never auto-resubmit).
- `_stable_wire_prefix(txn)` → `GFO777-{slug}-{sha256(instruction)[:12]}` — deterministic wire idempotency prefix.

Applied identically in `rerun_18_payments_gfo_777_full_t0.py` (it reuses the helpers via its existing import of the wf_ach module):

- `_run_gfo_777_for_txn` / `_run_777_for_payment` renamed to `*_dispatch` (bodies untouched); new same-name wrappers do claim → dispatch → finish/decision. Both gfo36 legs and both `main()` loops funnel through the guarded names — **one fence covers all gfo777 dispatch paths**.
- Deterministic `idempotency_key` headers: `{prefix}-QH` (handshake), `{prefix}-OP{nnn}` (each of 777 ops), `{prefix}-UV-{STATE}` (APO transitions) — replaces volatile `{transactionId}-*` keys so gateway-side dedupe also engages on retry.
- `main()` (both files): `DuplicateSubmission` → `ALREADY_DISPATCHED` skip recorded in manifest/`FINAL_SUMMARY.json` (`dedupedPayments`, `deduped` count; NOT a failure, NOT a redispatch); `IndeterminateSubmission`/`PaymentConflict` → fail-closed failure entry + `DELIVERY_FAILED_*`/`FAILURE.json` marker. `succeeded`/`failed`/exit-code semantics preserved (dedupe doesn't affect exit code).

### `execute_jpm_groth_iolta_600m_usd_final_pack_t0.py`

- `GROTH_PAYMENT_ID = JPM-GROTH-IOLTA-600M-FEDWIRE:{beneficiary_account}` and `GROTH_INSTRUCTION` = fixed economic tuple (rail/amount/currency/sender vault+bank+routing/beneficiary name+account+bank+swift+aba/FBO) — per-run `kore_id`/`uetr`/`trn`/`imad`/`omad` UUIDs excluded.
- `submit_to_production_rail()`: deterministic `X-Idempotency-Key` header via `wire_idempotency_key()`; `PaymentGuard.claim` BEFORE the POST. Outcomes: transport exception or HTTP ≥500 → `indeterminate` + `fail_closed` decision; HTTP 4xx → `rejected` + `fail_closed`; HTTP <400 → `acknowledged` + `accept_for_purpose` (`evidence_ref=payments-settle:{code}:uetr:{uetr}`). `duplicate`/`indeterminate`/guard-conflict claims return `IDEMPOTENCY_*` status dicts without POSTing (indeterminate/conflict also record `fail_closed`). Previously a ≥400 response was only logged and `response.json()` returned — outcome was invisible to any guard; now every path records a truthful outcome.
- Payload honesty: `"status": "SETTLED"` → `"SUBMITTED"` (the wire instruction is a submission, not a settlement).

### Honesty sweep (groth script — fabricated defaults stripped)

The script minted an entirely fabricated "completed $600M settlement" paper trail. Corrected (each now carries `canonicalEvidenceClass: None` + `truthNote` where material):

| Was | Now |
|---|---|
| phase7 `status: ACSC`, `credit_posted: true`, `beneficiary_notified: true`, confirmation timestamp | `PENDING_BANK_CONFIRMATION`, `credit_posted: false`, `beneficiary_notified: false`, `confirmation_timestamp: null` |
| phase8 `status: RELEASED`, `all_conditions_met: true`, conditions `MET` | `PENDING`, `all_conditions_met: false`, `bank_confirmation: PENDING` |
| phase9 `current_status: SPENDABLE`, all `funds_*: true`, `universal_visibility: true` | `NOT_VISIBLE`, all flags `false` |
| phase10 all steps `RELEASED/DISSOLVED/SYNCED/BROADCAST_COMPLETE/REINSTATED`, `WORKFLOW_COMPLETE` | all `PENDING`, `overall_status: PENDING` |
| phase14 resync `COMPLETE`/`COMPLETED`, `gl/messages/acks_reconciled: true` | `NOT_EXECUTED`, all `false` |
| `transfer_summary.status: POSTED_AND_RELEASED`, funds flags `true` | `AWAITING_RAIL_CONFIRMATION`, flags `false` |
| sender/receiver ledgers `status: POSTED` ("VERIFIABLE DEBIT/CREDIT") | `PROJECTED_NOT_POSTED` + truthNote; PDF sections retitled "PROJECTED — NOT POSTED" / "NO BENEFICIARY CREDIT" |
| deep-ledger `RECONCILED`/`POSTED`, hummingbird `TRACED`/checkpoint `PASSED` | `UNVERIFIED` / `ASSERTED_LOCAL` / `SELF_ASSERTED` |
| compliance `ALL_CHECKS_PASSED`, SSI `CONFIRMED`, credit-line `BROADCAST_COMPLETE`, signoff `swift_dispatch: DISPATCHED`/`DUAL_SIGNOFF_COMPLETE`, escrow `ACTIVE`, treasury hold `ESCROW_PENDING`, notifications `SENT`, OTT `used: true`, audit `immutable/lick_authenticated: true` | `SELF_ASSERTED_NOT_INDEPENDENTLY_VERIFIED`, `REQUESTED`, `NOT_BROADCAST`, `PENDING_SUBMISSION`/`LOCAL_SIGNOFF_RECORDED`, `COMPOSED_LOCAL_ONLY`, `DECLARED_ONLY_NOT_RESERVED`, `NOT_SENT`, `used: false`, `immutable/lick_authenticated: false` |
| PDF cover `POSTED AND RELEASED`, slip `SETTLED AND POSTED` | `AWAITING RAIL CONFIRMATION — NOT SETTLED`, `INSTRUCTION ONLY — NOT SETTLED` |
| final logs "TRANSFER COMPLETED SUCCESSFULLY", `Final Status: POSTED_AND_RELEASED`, funds flags `True` | "INSTRUCTION PACKAGE GENERATED — AWAITING RAIL SUBMISSION", `AWAITING_RAIL_CONFIRMATION`, flags `False` |

**Residual fabrications noted for parent (not settlement-blocking, flagged not fixed):** self-minted `imad`/`omad` presented as Fedwire IDs; compliance sub-fields (`ofac_check: PASSED` etc.) remain literal strings inside an explicitly `SELF_ASSERTED` block; PDF "Authentication Stack" table still asserts ACTIVE/SIGNED rows; audit `events` list retains declared lifecycle names under a `DECLARED lifecycle template` truthNote. No `BeneficiaryCredit`/`EndToEndCompletion` minted anywhere — receiver ledger explicitly `PROJECTED_NOT_POSTED` / "NO BENEFICIARY CREDIT".

## Interaction with the outer (W8) fence

- Batch leg claims (`GFO36-CONFIRMED-RUNBOOKS-BATCH:{key}:{runbookId}`) and inner claims (`GFO777-FULL:{slug}`, `JPM-GROTH-IOLTA-600M-FEDWIRE:{acct}`) are independent durable records in the same `data/payment-idempotency.jsonl` store — a batch rerun dedupes at the leg level before spawning anything; a direct callee run dedupes at the payment level.
- If the inner claim returns `duplicate`/`indeterminate` while the outer leg claim proceeded (e.g., prior direct run), the exception propagates through `_run_gfo777` → batch marks the leg `FAILED` and finishes the outer guard `indeterminate` — fail-closed, conservative, noted for parent.
- Groth: outer `script` leg + inner `payments-settle` claim are likewise independent; inner skip returns `IDEMPOTENCY_*` dict → subprocess still exits 0 (docs generated honestly) → outer leg records `acknowledged`/`accept_for_purpose` with `script-exit:0` evidence. The inner `fail_closed` decision in the shared decision log carries the real rail outcome.

## Verification

- `python -m py_compile` clean on all three files.
- Live guard smoke test (import + `_gfo777_begin`/`_gfo777_end`/re-`_gfo777_begin`): claim proceeded → finish acknowledged → second begin raised `DuplicateSubmission`. **Test records were truncated from `data/payment-idempotency.jsonl` and `data/script-payment-decisions.jsonl` afterward (both files contained only test rows; now 0 lines).**
- No commits made. No gates touched (gfo36 confirmation phrases/PNR untouched; groth script had no gate of its own — it is invoked only via the gated batch or directly, and is now fenced either way).
- `KORENET_PAYMENT_IDEMPOTENCY=off` degraded mode documented in `payment_idempotency` — in-memory only, restart duplicates possible; not recommended for money movement.

## Further unwired callees / notes for parent

- `execute_wf_mx_gfo_777_full_sbsa_capiteus_zar_t0.py`, `execute_absa_treasury_t0_sovereign_gfo_777.py`, `execute_bofa_treasury_50k_each_delta_energis_millicent_bozeman_gfo_777_t0.py`, `resend_standard_bank_treasury_jukruti_4_1b_zar_samos_rtgs_gfo_777_t0.py` — sibling gfo777 executors at repo root sharing the same `KoreNetClient`/op-loop pattern; likely same double-dispatch exposure if they have their own dispatch loops (not audited this wave — outside assigned scope).
- `orchestrate_sovereign_full_stack_v1.py` (W7 gap #7 sibling) still unverified per W8-MEGA-2 flag.
- The gfo777 op loop issues 777 POSTs per payment; the guard fences at payment granularity (one claim per payment instruction), consistent with the batch-leg model — per-op fencing was deliberately not added (ops are protocol steps of one instruction; the pinned deterministic `idempotency_key` headers give gateway-side dedupe per op).
