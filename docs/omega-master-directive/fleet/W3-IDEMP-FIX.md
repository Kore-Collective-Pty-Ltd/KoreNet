# W3 — Idempotency & Fencing Remediation Report

Date: 2026-06-27 · Scope: `docs/omega-master-directive/fleet/IDEMP-FENCING.md`
Status: **Complete for audited surfaces; residual list below.** No git commit made.

## 1. `JsonlDedupeStore` concurrency fix — `services/shared/payment_truth.py`

- Added `exclusive()` context manager: cross-process lockfile at `path + ".lock"`
  (`msvcrt.locking` on Windows, `fcntl.flock` on POSIX, `O_EXCL` temp-file
  fallback). JSONL record format unchanged.
- `PaymentDedupe.check()` detects `store.exclusive` and runs the full
  find_by_payment → get → put sequence inside `_check_locked()`, making the
  check→record atomic across processes/threads.
- `tests/test_payment_truth.py`: **32 passed**.

## 2. Durable-by-default dedupe — korebank-ledger + koresettle

- `services/korebank-ledger/app.py`: dedupe store now defaults to a durable
  `JsonlDedupeStore` under the service data dir; `KORELEDGER_DEDUPE_PATH`
  overrides the path, `KORELEDGER_DEDUPE_DISABLE=1` opts out.
- `services/koresettle/app.py`: same pattern via `KORESETTLE_DEDUPE_PATH` /
  `KORESETTLE_DEDUPE_DISABLE`.

## 3. Payment-confirmation-reconciler durable dedup

- `pcr/idempotency.py`: `DurableDedupCache` backed by `JsonlDedupeStore`
  (survives restarts; in-memory fallback when durable path unavailable).
- `pcr/config.py`: `dedup_path` / `dedup_durable_enabled` settings
  (`PCR_DEDUPE_PATH`, `PCR_DEDUPE_DISABLE` envs). `pcr/consumer.py` wired.
- `Dockerfile` copies `payment_truth.py` + `koreid.py`. PCR tests: **103 passed**.

## 4. Scripts-level durable idempotency — `Scripts/payment_idempotency.py`

New shared helper (~470 lines) providing:

- `PaymentGuard.claim/finish` — durable `(payment_id, instruction_hash)` claim
  BEFORE dispatch; states acknowledged/rejected/indeterminate/duplicate.
- `payment_post/payment_request/payment_get` — drop-in `requests` wrappers;
  transport error or HTTP ≥500 → `IndeterminateSubmission` (never auto-resubmit);
  HTTP 4xx → recorded `rejected` (safe retry); duplicate → `DuplicateSubmission`;
  instruction mutation → `PaymentConflict`.
- `wire_idempotency_key()` — deterministic `X-Idempotency-Key` (replaces random
  UUIDs so gateway-side dedupe also engages).
- `PaymentIdempotency` runbook-marker API (`key/assert_not_executed/
  record_executed`) matching the contract already consumed by
  `execute_zar1_proving_transaction.py`, `execute_emp001_*`, `rb_abnamro_*`.

### Instrumented scripts (this pass)

| Script | Mechanism |
|---|---|
| execute_15k_gbp_payment.py | PaymentIdempotency marker + deterministic key |
| execute_wise_gbp_transfer.py | same |
| execute_5m_usd_bofa_ach_debit_mlg_iolta.py | guard on leg dispatch + idem keys |
| execute_1_5m_usd / execute_550k_usd wells_fargo ACH debits | guard + deterministic key, fail-closed |
| execute_mlg_iolta_200k_wf_boa_infinity.py | `_api_post` guard, indeterminate-on-timeout |
| execute_fnb_treasury_10k_zar_bw_maiden_pasa_gfo36_t0.py | `_req` extended; guards `/payments/initiate`, `/rtc/submit`, `/fnb/iso20022/initiate`; INDETERMINATE fails gate |
| execute_standard_bank_treasury_directors_salary_9530500_zar_bw_maiden_t0.py | PaymentGuard around RailDispatcher dispatch; `payment_post` on settlement/confirm REST fallback |
| execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py | PaymentGuard around PayShap rail dispatch |
| execute_fnb_bw_maiden_70m_courtesy_deposit.py | `_req` extended; vault-to-account guarded |
| execute_fnb_capitec_payshap_500zar_t0_runbook.py | `/api/v1/payshap/submit` guarded |
| execute_absa_12m_zar_domestic_eft_fnb_treasury.py | `/transfer/domestic-eft` guarded |
| execute_elain_pappas_1b_usd_fedwire_jpm_treasury.py | `/transfer/fedwire` guarded |
| execute_capitec_100k_zar_ncedo_msithini_internal_book_transfer.py | multi-endpoint fallback loop guarded (one claim across all endpoints) |
| execute_barclays_120k_gbp_faster_payments_mutabheni.py | per-payment-number PaymentIdempotency markers |
| execute_lloyds_local_book_transfer_gbp_t0.py | `_post_api`/`_post_release_step` extended; journal-entry + vault force-release guarded |
| execute_investec_account_closures_marjorie_bingham_attorneys_trust.py | pre-closure residual sweep `/payments` post guarded per account |

All edited files pass `python -m py_compile`.

## Residual / not instrumented (documented, not blocking)

- **Payload/evidence generators with zero outbound calls** (no dispatch to guard):
  `execute_dr_li_strydom_2_5m_zar_absa_treasury.py`,
  `execute_marjorie_bingham_2m_zar_absa_treasury.py`,
  `execute_elaine_papas_1b_usd_fedwire_escrow.py`.
- **OmniFinal MX orchestrators** (`execute_mx_message_dispatch` →
  `/swift/iso20022/generate/pacs008`): `execute_investec_20m_zar_fnb_farouk_mowzer`,
  `execute_investec_35k_usd_regions_leslie_vierheilig`,
  `execute_investec_700k_zar_tymebank_kms_mogomotsi`,
  `execute_barclays_413m_eur_hsbc_pmg`, `execute_barclays_45m_usd_standardbank_corevest_t0`,
  `execute_barclays_49m_eur_valiant_geno_invest`,
  `execute_citibank_ny_1b_usd_bank_windhoek` (two-leg variant),
  `execute_50k_eur_n26_vanderlinden` (+ `_DRYRUN`). These share an identical
  dispatch shape; recommended follow-up is a single `payment_post` swap at each
  `execute_mx_message_dispatch` post (payment_id = script slug, instruction =
  amount/currency/debtor/creditor).
- `execute_full_lick_uv_omnivision_parallel{10,15,50}.py` — fan-out UV
  orchestration; verify whether they dispatch payments before guarding.
- korepay/koretreasury `mark_settled` intentionally untouched per constraints.

## Verification

- `python -m py_compile` on all 20 edited files: **OK**
- `pytest tests/test_payment_truth.py`: **32 passed**
- `pytest services/payment-confirmation-reconciler/tests`: **103 passed**
- `Scripts/payment_idempotency.py` smoke-tested: proceed / duplicate /
  indeterminate / conflict paths verified.
