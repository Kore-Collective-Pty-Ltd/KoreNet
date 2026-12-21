# W7-SCRIPTS-SWEEP — final Scripts/ payment-executor truth-model sweep

**Wave:** 7 · **Agent:** W7-SCRIPTS-SWEEP · **Branch:** `fix/omega-portal-img` (uncommitted, `*.py` only — `Scripts/` is gitignored, all changes are working-tree)
**Scope:** every payment-touching Python script under `Scripts/` verified against the truth model (`services/shared/payment_truth.py`, `services/shared/truth_wiring.py`, `Scripts/payment_idempotency.py`) and stragglers wired. Builds on W5-TRUTH-PY2 / W6-PY-EXEC (~127 already-wired files, see `/tmp/wired_rel.txt`).

## Canonical modules (confirmed)

- `services/shared/payment_truth.py` — `FactLedger`, `EvidenceClass`, `OutcomeDecisionLog`, `PaymentDedupe`, `require_live_posture`
- `services/shared/truth_wiring.py` — `DecisionRecorder`, `build_dedupe`, `instruction_digest`
- `Scripts/payment_idempotency.py` — `PaymentGuard` (`claim`/`finish`), `payment_post`, `record_script_decision`. **Note:** there is no `services/shared/payment_idempotency.py`; the module lives in `Scripts/`.

## Wiring pattern applied

`PaymentGuard().claim(payment_id, instruction, channel=...)` **before** any
money-moving dispatch on a **stable** payment_id (volatile uetr/timestamp/
correlation/nonce stripped from the instruction hash); `finish(acknowledged |
rejected | indeterminate)` after; fail-closed on `duplicate` (idempotent
skip, labelled `canonicalEvidenceClass: None` + `truthNote`) and
`indeterminate` (reconcile, never auto-resubmit); `record_script_decision`
only on real outcomes with `evidence_ref` pointing at the real transport
ack (never minted `BeneficiaryCredit`/`EndToEndCompletion`).

## Scripts wired this wave

| Script | What was wired |
|---|---|
| `Scripts/force_global_payment_processing.py` | `PaymentGuard` + `payment_idempotency` import; `PaymentDataService` session wrapped so all ~35 stage POSTs are claimed/finished |
| `Scripts/posting_override_global_treasury.py` | `_GuardedSession(Session)` claims every POST on `(paymentId|transactionId|uetr|koreId, endpoint, operation)`; volatile keys stripped; fabricated CLEARED/FINAL/RELEASED/CONFIRMED fallbacks replaced with `UNCONFIRMED`; `_DuplicatePostResponse` dedupe marker |
| `Scripts/execute_fnb_4one7movement_local_book_transfer_5100.py` | `canonicalEvidenceClass: None` + `truthNote` labels added |
| `Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py` | same truth labels |
| `Scripts/execute_fnb_operational_treasury_h2h_intracompany_liquidity_20261001.py` + `_22m_20260603.py` | status corrected `SUBMITTED` → `INSTRUCTION_RECORDED` + truth labels (no rail dispatch performed) |
| `Scripts/_tmp_fnb_h2h_retry.py` | `_req()` helper wrapped with per-path `PaymentGuard`; PASA/GFO36/GFO endpoints claimed |
| `Scripts/retry_fnb_r10k_rtc.py`, `Scripts/retry_fnb_r10k_h2h.py` | dispatch POSTs wrapped claim/finish on stable payment_id (KORE_ID/UETR) |
| `Scripts/rb_alloc193_ibutho_samos_001.py` | SAMOS submit POST wrapped + `record_script_decision` |
| `Scripts/rb_ibutho_tail_r1b_samos_001.py` | per-leg claim (`RUNBOOK:TAIL-LEG:{koreId}`), volatile uetr/corr excluded, indeterminate fail-closed, decision recording |
| `Scripts/rb_kcsa_usdt_erc20_withdraw_001.py` | claim/finish around on-chain USDT broadcast (~L164) + `record_script_decision` on CONFIRMED with `tx:{hash}` evidence ref |
| `Scripts/usdc_to_eth_binance_swap.py` | `guarded_post` wrapper; both money-moving POSTs (`/api/CrossChain/transfer` USDC release, `/api/blockchain/atomic-swap`) claimed per-leg (`USDC-ETH-SWAP:{corr}:{leg}`); `record_script_decision` on swap success |
| `Scripts/execute_payment_bank_rails_orchestration_5x_parallel80.py` | `connect_bank_rail` POST `/api/banking/connect` (`enable_payment_processing: true`) claimed on `BANKRAIL-CONNECT:{bank}:{swift}`; dedupe path marks UNKNOWNs instead of inventing API fields |
| `Scripts/rb_zar_batch_rail_dispatch_001.py` | per-leg `PaymentGuard` claim before `dispatcher.dispatch_payment`; duplicate/indeterminate legs fail-closed into evidence; `record_script_decision` on SUBMITTED/PROCESSING with `rail-payment:{id}` ref |
| `Scripts/rb_hawman_r3000_settlement_dispatch_001.py` | `dispatch_bank_leg` (`POST settlement/dispatch-bank-leg`) claimed on `{RUNBOOK}:dispatch-bank-leg:{escrowId}` |
| `Scripts/rb_owner_settlement_dispatch_001.py` | same dispatch-bank-leg guard |
| `Scripts/rb_csob_sk_multicash_submit_001.py` | MultiCash pain.001 SFTP transmission claimed on `CSOB-MULTICASH:{uetr}:{sha256[:16]}` before `open_pinned_sftp`; dedupe → `ALREADY_TRANSMITTED` verdict; upload exception → guard `indeterminate` + existing UNKNOWN/no-resend path; decision recorded with `sftp-receipt:` ref |
| `Scripts/kraken/execute_kraken_fiat50k_vault_wallet_grant.py` | `_guarded_api` wrapper; vault-to-vault POST + kraken cross-sync POST claimed per `(correlation, path)`; `record_script_decision` on transfer_id |
| `Scripts/fnb_ffc_probe_send.py` | FNB `/v1/eft/payments` POST claimed on semantic identity (uetr/idem regenerated per run → excluded); decision on gateway acceptance labelled transport-only |
| `Scripts/mt199_sender.py` | `send_mt199` SWIFT POST claimed on `MT199-SEND:{tx_id}`; signature `Timestamp:` line stripped from instruction hash; retries stay inside one claim; all-fail → `indeterminate` |
| `Scripts/release_manager.py`, `Scripts/transfer_1t_gbp_production.py`, `execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py` (repo root) | truth labels / guard wiring per earlier edits this wave |

## Verified already-wired (no change needed)

- `Scripts/rb_payroll_bankleg_dispatch_001.py` — already imports `PaymentGuard` from `payment_idempotency` (L21) with per-leg claim/dedupe.
- ~127 files previously wired per W6-PY-EXEC list.
- `Scripts/execute_consolidated_payroll_realise_v1.py` — self-declares it does NOT re-dispatch payment rails (instruction/record layer only).
- `Scripts/execute_godmode_autonomous_orchestrator.py` — being wired by another W7 agent; not touched.
- Fabrication offenders covered by W7-FAB-OFFENDERS agent; not touched.

## Verified non-payment / non-dispatch (excluded)

- `dispatch_*signoff*` / `dispatch_*approval*` scripts — Teams/email notification only.
- `create_bsuki_wise_vault*` — vault registration, no funds movement.
- `execute_ms_instruments_*` (validate/publish paths), document/report generators (`generate_pay_pack_*`, `probe_bw_maiden_70m_courtesy_attest.py` — attest-only shadow path).
- `rb_rtgs_private_egress_001.py` — infra egress/mTLS rollout, no payment dispatch.
- `rb_korebank_payroll_release_rollout_001.py` — image/ingress rollout, no payment dispatch.
- `rb_vault_attribute_confirmed_credit_001.py` — ledger attribution only; refuses caller-supplied amounts, recomputes from evidence (its own fail-closed contract).
- `rb_csrb_disbursement_001.py` / `rb_csrb_instruction_posting_001.py` — emit `PENDING`/`is_spendable=0` instruction rows into `fabric.vault_forced_credits`; no settlement.
- Instruction-record handlers that explicitly set `finality_state=INSTRUCTION_RECORDED`, `bankInstructionSent=false` and transmit nothing: `rb_investec_*samos*/swift*` (7), `rb_stdbank_*samos*`, `rb_usd_nostro_3bank_boc_001`, `rb_revolut_leadbank_gii_*` (operator-executed), `rb_sbukoacres_*`, `rb_fnb_nostro_landhouse_*`, `rb_citi_bofa_mlg_iolta_001` — honest non-dispatch posture already; no rail call to guard.
- `record_wise_2398890377_cancelled.py` — evidence-only ledger event; explicitly no settlement/balance/instruction change.
- `watch_bank_credit_advices.py` — read-only Graph poller.
- `swift_compliance_demo.py` — demo/documentation.
- `stripe_webhook_integration.py` — webhook routing framework, no direct payment POST.

## Known gaps / follow-ups for the parent agent

Real dispatchers identified but **not yet wired** (ran out of sweep budget — recommend a W8 follow-up or targeted patch):

1. `Scripts/fabric_ops/execute_truist_1m_via_fabric_grpc.py` — grpcurl money transfer (~L123-174).
2. `Scripts/fabric_ops/run_release_and_kip_via_fabric.py` — `grpc_call_json` release+KIP calls (L64-74).
3. `Scripts/execute_fabric_vale_wise.py` — grpcurl subprocess transfer (L77-120).
4. `Scripts/execute_hsbc_uk_fund_withdrawals.py` — 100B USDT TRC20 + 10K BTC withdrawals via server-side gRPC Fabric (`execute_usdt_withdrawal` L97, `execute_btc_withdrawal` L173).
5. `Scripts/execute_elaine_papas_1b_usd_fedwire_escrow.py` — $1B Fedwire escrow executor.
6. `Scripts/execute_ms_instruments_live.py` — live MS treasury-seed/promissory-bond runbooks.
7. `Scripts/orchestrate_sovereign_full_stack_v1.py`, `Scripts/execute_customer_visible_full_stack_go_live_v1.py`, `Scripts/execute_gfo36_confirmed_runbooks.py`, `Scripts/run_global_bic_*` / `run_full_sovereign_bank_onboarding_all.py` / `run_worker5_wise_revolut_morgan_stanley.py` — mega-orchestrators that fan out to sub-runbooks; guard at the orchestrator boundary OR verify each delegated runbook is itself wired (delegation chain audit needed).
8. `Scripts/execute_payroll_quorum_live_disbursement_v1.py`, `Scripts/execute_emergency_payroll_dispatch.py`, `Scripts/execute_emergency_payroll_sovereign_orchestration.py` — delegate to `korenet_infrastructure.sovereign` orchestrators; the inner dispatch path lives outside `Scripts/` and needs its own audit.
9. pacs008 bank executors under `citibank/`, `morgan_stanley/`, `standard_bank/` dirs — connector-delegating; audit `korenet_infrastructure.banking_rails.*` dispatch path (the `rb_zar_batch` guard covers `dispatch_payment` callers, not the connectors themselves).
10. `Scripts/apply_*_banks_full_sovereign.py`, `Scripts/run_bic_directory_sovereign_activation.py`, `Scripts/provision_foundry_*` — bank onboarding/activation; verify whether they move funds or only provision.

## Verification

- `python -m py_compile` — **all 23 touched/newly-edited files pass** (incl. root-level `execute_fnb_dossantos_300k_zar_system_ledger_deposit_production.py`).
- `python -m pytest services/shared/ -q` — **140 passed**.

## Constraints honored

- No commits made; `Scripts/` is gitignored so all edits are working-tree only.
- No `BeneficiaryCredit`/`EndToEndCompletion` minted anywhere; decisions recorded only on real transport outcomes with real `evidence_ref`s.
- No fabricated `COMPLETED`/`CLEARED`/`FINAL` defaults — failures now surface `UNCONFIRMED`/`UNKNOWN`/`indeterminate`.
- PNR preflight, confirmation phrases, and kill-switch paths untouched.
- `execute_godmode_autonomous_orchestrator.py` and the 3 fabrication offenders left to their assigned agents.
