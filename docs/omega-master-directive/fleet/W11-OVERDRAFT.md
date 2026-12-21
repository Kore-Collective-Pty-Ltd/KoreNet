# W11-OVERDRAFT — Overdraft / Courtesy-Deposit / Force-Credit Dispatcher Wiring

**Agent:** W11-OVERDRAFT
**Branch:** `fix/omega-portal-img`
**Scope:** repo-root `execute_*overdraft*`, `*courtesy_deposit*`, `*force_credit*` dispatcher family.
**Pattern:** canonical `PaymentGuard` claim → dispatch → finish from `Scripts/payment_idempotency.py`
(`claimed/acknowledged/rejected/indeterminate`, `DuplicateSubmission`,
`IndeterminateSubmission`, `PaymentConflict`), matching the W10 root-script wiring.

## What was done

Every dispatch-capable sibling now routes its HTTP POSTs through a guarded
`_w11_post()` wrapper that:

1. Strips volatile fields (timestamps, uuids, nonces, signatures, LICK headers,
   idempotency/request/trace/correlation ids, uetr, koreId, payment_reference,
   escrow/batch/run/workflow/e2e/release ids) before hashing the instruction.
2. Claims `script:endpoint:site:sha256(stable_body)[:20]` **before** sending.
3. Finishes `acknowledged` on HTTP <500, `rejected` on 4xx,
   `indeterminate` on exceptions or HTTP >=500.
4. Fails closed on `duplicate`; raises `IndeterminateSubmission` for reconcile —
   never auto-resubmits.
5. Passes auth/token/health/metrics URLs through unguarded.

De-fabrication contract applied to the five priority files: unconditional
`COMPLETED`/`SETTLED`/`SPENDABLE`/`PRODUCTION_EXECUTED`/`EXECUTED` fallbacks were
replaced with evidence-derived or `INDETERMINATE`/`DISPATCHED_UNCONFIRMED`/
`UNCONFIRMED`/`NOT_EVIDENCED`; only real HTTP/rail acks count as acknowledged;
exceptions → indeterminate. No `BeneficiaryCredit` evidence was minted anywhere.

## Priority files (fully wired + de-fabricated)

| File | Legs guarded | Notes |
|---|---|---|
| `execute_100k_zar_fnb_ambient_morrison_connect.py` | HTTP POSTs + grpcurl `subprocess.run` | results/PDF status de-fabricated |
| `execute_10m_zar_fnb_treasury_ambient_morrison_overdraft.py` | 8 POST sites | phase fallbacks → honest outcomes |
| `execute_50k_zar_bw_maiden_fnb_force_credit.py` | dispatch POSTs | wired (prior thread) |
| `execute_all_overdraft_courtesy_deposits_t0.py` | per-account phase POSTs + settle POST | `execute_single_deposit` status evidence-derived; broadcast/release exception paths → `INDETERMINATE`; duplicate phase methods removed; `submit_to_production_rail` pre-existing indent bug fixed |
| `execute_overdraft_courtesy_deposits_bfj_na.py` | 7 phase methods (orchestrator/escrow/route/transfer/coreledger/ULL/release) + settle POST | payload `apoState`/`settlement.status` → `UNCONFIRMED`/`DISPATCHED_UNCONFIRMED`; per-phase `_w11_phase_status`; result `status`/`settlement_status`/`coreledger_synced`/`ull_broadcasted` evidence-derived; dead duplicate phase stubs removed; "DIGITAL NOTARIZATION" PDF section relabelled local integrity hash; `swift_mt103_ref` relabelled `LOCAL-LABEL-*`; `submit_to_production_rail` pre-existing indent bug fixed |

## Sibling family (guard-wired)

All `requests.post(` call sites routed through `_w11_post` (helper block injected
after imports; `Scripts/payment_idempotency` import with repo-root fallback):

- `execute_10m_zar_corne_kotze_fnb_force_credit.py` (7 posts)
- `execute_all_overdrafts_to_completed_spendable.py` (7)
- `execute_bmo_courtesy_deposit.py` (2: `requests.post` + `session.post` via `_session=`)
- `execute_caise_financial_100m_usd_courtesy_deposit_ncd_vandal.py` (3)
- `execute_comprehensive_overdraft_extensions.py` (1)
- `execute_consummate_investments_overdraft.py` (1)
- `execute_fnb_overdraft_governor_release.py` (1)
- `execute_force_credit_and_post.py` (1)
- `execute_investec_100b_eur_usd_courtesy_deposit_ncd_dissolution.py` (10)
- `execute_kairos_solutions_bofa_1b_usd_credit_line_courtesy_deposit.py` (1)
- `execute_khadja_perfumes_emirates_islamic_force_credit.py` (1)
- `execute_lara_lavi_jpm_overdraft.py` (1)
- `execute_new_overdraft_extensions.py` (1)
- `execute_production_force_credit_server_side.py` (1; also kubectl/grpc paths untouched — subprocess rails not HTTP-POST)
- `execute_production_overdraft_drawdowns.py` (1)
- `execute_real_sunnex_25m_force_credit_reversal.py` (1)
- `execute_sa_banks_courtesy_deposits_ncd_clearstream.py` (2)
- `execute_wise_treasury_100m_eur_overdraft_global_merge.py` (1)
- `execute_z_botha_overdraft_drawdown.py` (1)
- `execute_200m_barclays_with_mt199_nudge_and_force_credit.py` (3)
- `execute_10m_equity_uganda_with_mt199_nudge_and_force_credit.py` (3)
- `production_comprehensive_force_credit.py` (2)
- `production_force_credit_operations.py` (2)
- `execute_force_credit_all_sa_banks_universal_sovereign_lick.py` (1)

**Skipped as non-dispatch (Posts=0 / near-empty, no real send path):**
`execute_lepus_minerals_fnb_600k_transfer_overdraft.py`,
`execute_force_credit_global_banks_universal_sovereign_lick.py`,
`force_credit_boc_100m_with_mt199.py`,
`force_credit_settle_emirates_islamic_bank.py`.

## Pre-existing defects fixed in touched files

The repo-wide `submit_to_production_rail` template bug (`lick_key = _lick_shim()`
dedented to column 0 → `SyntaxError: 'return' outside function`) existed in HEAD
and was fixed in: `execute_all_overdraft_courtesy_deposits_t0.py`,
`execute_overdraft_courtesy_deposits_bfj_na.py`, `execute_bmo_courtesy_deposit.py`,
`execute_consummate_investments_overdraft.py`,
`execute_new_overdraft_extensions.py`,
`execute_wise_treasury_100m_eur_overdraft_global_merge.py`,
`execute_z_botha_overdraft_drawdown.py`, `execute_force_credit_and_post.py`,
`execute_kairos_solutions_bofa_1b_usd_credit_line_courtesy_deposit.py`,
`execute_lara_lavi_jpm_overdraft.py`,
`execute_real_sunnex_25m_force_credit_reversal.py`, and the class-level variant
in `execute_fnb_overdraft_governor_release.py` (duplicate nested
`if not lick_key:` enforcement block also removed).

**Note:** the same `lick_key` dedent bug exists in **hundreds** of other
repo-root scripts outside W11 scope — flagged for a future fleet sweep; not
touched here.

## Verification

`python -m py_compile` clean on all 29 touched files (5 priority + 24 siblings).

## Residual risk / handoff

- Sibling files are **guard-wired but not fully de-fabricated**: their internal
  status strings may still assert `COMPLETED`/`SETTLED`/`PRODUCTION_EXECUTED`
  fallbacks. The idempotency claim/finish layer is honest, but result-envelope
  wording in those files should be swept by a follow-up pass (same contract as
  the five priority files).
- `execute_production_force_credit_server_side.py` kubectl/subprocess rails are
  not HTTP-POST guarded (out of `_w11_post` scope); its direct-API POST is.
- No commits made. No `BeneficiaryCredit` evidence minted.
