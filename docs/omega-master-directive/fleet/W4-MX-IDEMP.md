# W4 — OmniFinal MX Orchestrator Idempotency Remediation

Date: 2026-06-27 · Scope: residual list in `W3-IDEMP-FIX.md` §Residual
Status: **Complete.** No git commit made. Pattern mirrors wave-3
(`Scripts/payment_idempotency.py` → `payment_post` / `wire_idempotency_key`).

## Pattern applied

Each payment-moving leg now claims a **stable** `(payment_id,
instruction_hash)` BEFORE dispatch via `PaymentGuard`/`payment_post`:

- `payment_id` = script slug + leg (`:mx-pacs008-dispatch`,
  `:universal-settlement`, `:gfo-crossing`, `:nostro-hydration`; Citibank
  keys per `leg_tag` so LEG1/LEG2 dedupe independently).
- `instruction` = amount / currency / rail / settlementType / debtor+creditor
  account & BIC (plus IBAN/branch/agreement where the script defines them).
  Per-run `kore_id` / `uetr` / `mx_message_id` / session ids are deliberately
  EXCLUDED — a retry of the same payment dedupes; a mutated instruction fails
  closed with `PaymentConflict`.
- Deterministic `X-Idempotency-Key` header (`wire_idempotency_key`) sent on
  every guarded call so gateway-side dedupe also engages.
- Semantics: HTTP 2xx/3xx/4xx → recorded `acknowledged`/`rejected` (4xx is a
  definitive refusal — the endpoint fallback loop may try the next endpoint);
  transport error or HTTP ≥500 → `indeterminate`, NEVER auto-resubmit.
- Callers map outcomes to truthful statuses: `DUPLICATE_BLOCKED` (already
  dispatched — do not resubmit), `INDETERMINATE` (outcome unknown —
  reconcile), `FAILED` (conflict/other). These flow into each script's
  existing `errors[]`/RuntimeError paths — CLI contracts and PNR posture
  unchanged; no fabricated success added.

Guarded legs per script: MX pacs.008/MT103 dispatch, universal-settlement
fallback loop (one claim across all endpoints — definitive 4xx on one
endpoint is safe to retry on the next; ambiguous outcome aborts), GFO
execute-full/execute protocol leg (`IsSimulation: False`, carries
Amount+AccountNumber), and — in the two larger Investec scripts — the
nostro-hydration funding leg (`hydrationAmount = PAYMENT_AMOUNT`).

Reviewed and intentionally NOT guarded (non-payment status/document legs —
verification, monitoring, visibility repair, KIP resync, ULL sync, last-mile
closing, route trace, bank-slip/doc retrieval, quantum handshake, mTLS auth,
OmniFinal orchestration state, settlement `ForceComplete` confirmation):
these assert state on an already-dispatched payment; none initiates a new
payment instruction. If the server treats any of them as money-moving, they
are candidates for a follow-up pass — flagged here rather than silently
skipped.

## Per-script verdicts

| Script | Verdict | Guarded legs |
|---|---|---|
| `execute_investec_20m_zar_fnb_farouk_mowzer_omnifinal_mx.py` | **instrumented** | mx-pacs008-dispatch, universal-settlement (3-endpoint loop), gfo-crossing |
| `execute_investec_35k_usd_regions_leslie_vierheilig_omnifinal_mx.py` | **instrumented** | nostro-hydration (3-endpoint loop), mx-pacs008-dispatch, universal-settlement (2-endpoint loop), gfo-crossing |
| `execute_investec_700k_zar_tymebank_kms_mogomotsi_omnifinal_mx.py` | **instrumented** | nostro-hydration, mx-pacs008-dispatch, universal-settlement, gfo-crossing (all `verify=False` preserved) |
| `execute_barclays_413m_eur_hsbc_pmg_omnifinal_mx.py` | **instrumented** | mx-pacs008-dispatch, universal-settlement (single POST), gfo-crossing |
| `execute_barclays_45m_usd_standardbank_corevest_omnifinal_mx_t0.py` | **instrumented** | mx-pacs008-dispatch (`/api/swift/iso20022/generate/pacs008`), universal-settlement (`/kip/execute-payment`), gfo-crossing |
| `execute_barclays_49m_eur_valiant_geno_invest_omnifinal_mx.py` | **instrumented** | mx-pacs008-dispatch, universal-settlement (3-endpoint loop), gfo-crossing |
| `execute_citibank_ny_1b_usd_bank_windhoek_namibia_omnifinal_mx.py` | **instrumented** (two-leg variant) | per-leg: mx-dispatch (`/swift/mt103/dispatch`), universal-settlement-with-escrow (2-endpoint loop), gfo-777 — `payment_id` includes `leg_tag` |
| `execute_50k_eur_n26_vanderlinden_omnifinal_mx.py` | **payload-only** | zero outbound calls (no `requests`/HTTP imports). Added truthful "DISPATCH: NONE — payload/evidence generator only" banner + `(SIMULATED)` markers on `OMNIFINAL_STATE_ACHIEVED`/`SPENDABLE` output — previously printed fabricated SETTLED/SPENDABLE status with no dispatch |
| `execute_50k_eur_n26_vanderlinden_omnifinal_mx_DRYRUN.py` | **payload-only** | same as above; existing human CONFIRM gate + DRY_RUN flag preserved; unconditional no-dispatch notice added for both modes |
| `execute_full_lick_uv_omnivision_parallel10.py` | **payload-only (verified)** | zero network imports/calls; in-process LICK/UV signature computation + stub-replacement simulation (`implement_interceptor_rail_dispatcher` computes signatures only — nothing leaves the process). No change needed — same verdict as wave-3's three confirmed scripts |
| `execute_full_lick_uv_omnivision_parallel15.py` | **payload-only (verified)** | identical shape to parallel10 — no dispatch |
| `execute_full_lick_uv_omnivision_parallel50.py` | **payload-only (verified)** | identical shape — no dispatch |

## Verification

- `python -m py_compile` on all 9 edited files: **OK**
- `python -m pytest tests/test_payment_truth.py`: **32 passed**
- `python -m pytest tests/test_settlement_mx_auth.py`: **2 passed**
- `tests/test_no_fabricated_bank_acknowledgements.py`: repo-wide `os.walk`
  scan — does not complete within 300 s on this tree (pre-existing perf
  characteristic, unrelated to this change). Verified equivalently: all 9
  edited files checked directly against the test's `FABRICATION_PATTERN` —
  **zero offenders**.
- `PaymentGuard` semantics smoke-tested end-to-end (proceed → duplicate on
  rerun, indeterminate persists, instruction mutation → `PaymentConflict`):
  **OK**.
- `payment_idempotency` import + `payment_post` signature smoke-tested from
  `Scripts/` cwd: OK.

## Notes / residual

- No git commit made, per constraints.
- The 16 wave-3 `payment_post` scripts were not touched.
- `data/payment-idempotency.jsonl` is the shared durable store
  (`KORENET_PAYMENT_IDEMPOTENCY_PATH` override; `KORENET_PAYMENT_IDEMPOTENCY=off`
  is loud-degraded in-memory mode).
- First live run of each script after this change will claim fresh keys; a
  script that previously dispatched WITHOUT the guard has no record, so the
  guard cannot retroactively dedupe historical dispatches — operator should
  reconcile any in-flight payments from before this change before re-running.
