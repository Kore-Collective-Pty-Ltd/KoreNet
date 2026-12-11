# W11-BIG-TICKETS — wiring the highest-value unwired money-dispatch scripts

**Wave:** 11 · **Agent:** W11-BIG-TICKETS · **Branch:** `fix/omega-portal-img` (uncommitted; working-tree only — no commits made)
**Scope:** the 8 largest / highest-value repo-root `execute_*` money-dispatch scripts identified by the W10-FINAL-SWEEP audit as UNWIRED. Each was wired with the canonical `PaymentGuard` / `payment_idempotency` pattern, settlement claims were de-fabricated, and all existing gates were preserved.

## Canonical pattern applied

- `sys.path` insert of repo-root `Scripts/`, then import `PaymentGuard`, `record_script_decision`, `wire_idempotency_key` (plus `DuplicateSubmission` / `IndeterminateSubmission` / `PaymentConflict` where the file uses the exception-based variant) from `payment_idempotency` — identical to the W10 reference `execute_bofa_treasury_50k_each_delta_energis_millicent_bozeman_gfo_777_t0.py`.
- Per-leg `payment_id = PAYMENT_ID_BASE:channel` and a stable instruction dict that **excludes** per-run volatile values (uuid4, timestamps, kore_id, uetr, transfer_id, escrow_id where the escrow is regenerated, signatures, LICK nonces).
- `claim` → dispatch → `finish(acknowledged)` on HTTP <400 only; `finish(rejected)` on HTTP 4xx; `finish(indeterminate)` on transport error or HTTP ≥500 — ambiguous outcomes are **never** auto-resubmitted. Duplicate claims and prior-indeterminate claims send **nothing**.
- Deterministic `X-Idempotency-Key` (+ `idempotency-key`) header via `wire_idempotency_key` on every guarded request.
- `record_script_decision` called on real acks and on fail-closed ambiguous outcomes, scoped `payments-dispatch:<pid>` (or the file's rail-specific scope), service-tagged.
- Non-money legs (auth, health, compliance checks, router optimisation, ULL/UV broadcast, ledger-sync *notification* endpoints, report generation) were evaluated and left unguarded — they do not move money.
- De-fabrication contract: unconditional `SETTLED` / `EXECUTED_LOCAL` / `RELEASED_LOCAL` / `force_complete: True` fabrications replaced with honest `NOT_DISPATCHED` / `DISPATCH_UNCONFIRMED` / `RELEASE_NOT_ACKNOWLEDGED` / `RELEASE_UNCONFIRMED` states and truthful `success` flags. HTTP <400 is recorded as **dispatch-level acknowledgement only**, never settlement or beneficiary credit.

## Files wired (8)

| # | File | Money-moving legs guarded | De-fabrication / other fixes | `py_compile` |
|---|------|---------------------------|------------------------------|--------------|
| 1 | `execute_250k_gbp_blackstone_transfer.py` | Full rewrite (656 lines): GBP 250k Blackstone transfer dispatch legs wrapped in PaymentGuard claim/finish; deterministic idempotency headers | Fabricated `{"status":"SETTLED"}` rail POST removed; broken dedent (`lick_key = _lick_shim()` outside function) repaired | OK |
| 2 | `execute_250k_gbp_blackstone_transfer_fixed.py` | Same guarded-dispatch wiring as #1; DIRECT_IP/SNI differences preserved | Same `submit_to_production_rail` SyntaxError (~L240) and broken dedent fixed; fabricated SETTLED rail POST removed | OK |
| 3 | `execute_250m_zar_capitec_awanprop_vertex_aerospace_t0.py` | pacs.008 webhook step_3 and the remaining money legs guarded via `session.post` wrapper; orphaned/stub `execute_full_workflow` / misplaced `submit_to_production_rail` remnants removed | Fabricated `status:"SETTLED"` rail submission replaced with honest dispatch-acknowledgement handling | OK |
| 4 | `execute_fnb_treasury_300m_zar_domestic_eft_banyan_ib.py` | `_fnb_begin/_fnb_end/_fnb_reject/_fnb_indeterminate` + `FailClosedFNB` + `_dedupe_result` helpers; guarded legs: escrow fund-lock (~L927), `/api/openbanking/v3.1/domestic-payments` (~L1219), settlement-execute (~L1343), release-execute (~L1645) | Unguarded posts that remain are orchestrator-init / escrow-*create* / kore-router / UV-sync / ULL-broadcast — non-money state or notification legs | OK |
| 5 | `execute_treasury_to_treasury_tdr_2_7b_usd_emirates_islamic.py` | `_tdr_begin/_tdr_end/_tdr_reject/_tdr_indeterminate` + `FailClosedTDR` + `_local_fallback`/`_dedupe_result`; guarded legs: pacs webhook dispatch (~L712) and vault release (~L828) | Remaining raw POSTs are compliance/UV/ULL/reporting legs — non-money | OK |
| 6 | `execute_dumrug_50m_usd_metbank_zimbabwe_t0.py` | `_guarded_post(channel, url, payload, headers)` method returning `(resp, outcome, detail)`; wired ~10+ legs: node-desk submit, nostro withdrawal, african-rails authenticate / settlement / confirm, crossing-confirmed | Duplicate/indeterminate-prior outcomes return `ALREADY_DISPATCHED`-style results with `canonicalEvidenceClass: IDEMPOTENCY_DEDUPE` + `truthNote`; `PaymentConflict` propagates (fail closed) | OK |
| 7 | `execute_fnb_awanprop_1b_grpc_cluster.py` | PaymentGuard claim/finish wired around gRPC/subprocess dispatch and the `/v1/payments/settle` submit | **Honesty fix:** `generate_post_payment_report` `force_complete: True` → `False` — report can no longer mint completion evidence for a dispatch-acknowledged-only payment | OK |
| 8 | `execute_sepa_instant_eur_janine_40k_force_release.py` | `_sepa_guarded_post` helper; SEPA instant transfer endpoint loop (5 endpoints, ~L1354) and escrow force-release (`release_escrow_contract`, ~L996) guarded with per-channel claims | Endpoint loop now fails closed: acknowledged → stop; 4xx → try next endpoint; transport/5xx/prior-indeterminate → `DISPATCH_UNCONFIRMED`, never tries next endpoint. `EXECUTED_LOCAL` fabrication → `NOT_DISPATCHED`; `RELEASED_LOCAL` → `RELEASE_NOT_ACKNOWLEDGED` / `RELEASE_UNCONFIRMED`; `TransferResult.success` now reflects real dispatch acknowledgement. Force-ops / ledger-sync / router / ULL / compliance legs remain unguarded (non-money) | OK |

## Verification

```
python -m py_compile execute_250k_gbp_blackstone_transfer.py \
  execute_250k_gbp_blackstone_transfer_fixed.py \
  execute_250m_zar_capitec_awanprop_vertex_aerospace_t0.py \
  execute_fnb_treasury_300m_zar_domestic_eft_banyan_ib.py \
  execute_treasury_to_treasury_tdr_2_7b_usd_emirates_islamic.py \
  execute_dumrug_50m_usd_metbank_zimbabwe_t0.py \
  execute_fnb_awanprop_1b_grpc_cluster.py \
  execute_sepa_instant_eur_janine_40k_force_release.py
→ ALL_COMPILED
```

## Residual fabrications / notes for W12+

- Several scripts still contain **force-operation vocabulary** (`FORCE_RELEASE`, `FORCE_ACK`, `forceOperations`, `superadminOverride`, `autoApproval`) in payloads — these are upstream-authorised instruction flags, preserved per "preserve all gates", but any endpoint that interprets them as settlement evidence should be re-audited.
- `execute_sepa_instant_eur_janine_40k_force_release.py` still runs force-ops/ledger-sync/ULL legs unconditionally after a `NOT_DISPATCHED` outcome — they are non-money notifications, but the downstream report (`generate_kip_report_pack`) should be checked to ensure it does not render `NOT_DISPATCHED` payments as completed.
- The idempotency store (`data/payment-idempotency.jsonl`) is append-only JSONL; cross-process claim atomicity relies on `services/shared/payment_truth` locking — same caveat as W10.
- No live dispatch was performed; all verification is static (`py_compile`) plus pattern review against the W10 reference.
