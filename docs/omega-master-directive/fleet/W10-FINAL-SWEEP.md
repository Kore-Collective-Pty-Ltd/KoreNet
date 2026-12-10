# W10-FINAL-SWEEP — closing audit of payment-touching Python surfaces

**Wave:** 10 (final) · **Agent:** W10-FINAL-SWEEP · **Branch:** `fix/omega-portal-img` (uncommitted; `*.py` only — `Scripts/` is gitignored, all changes are working-tree)
**Scope:** enumerate every payment-dispatching Python file in the repo, classify WIRED / NON-DISPATCH / UNWIRED, wire the highest-risk unwired dispatchers with the canonical `PaymentGuard`/`payment_idempotency` pattern, sweep for fabricated settlement statuses, and hand the remainder to W11.

Builds on W4-TRUTH-PY, W5-TRUTH-PY2, W6-PY-EXEC, W7-SCRIPTS-SWEEP, W7-FAB-OFFENDERS.

## Canonical modules (confirmed, unchanged)

- `services/shared/payment_truth.py` — `FactLedger`, `EvidenceClass` (`transport_ack` / `rail_settlement` / `destination_posting` / `beneficiary_credit` / `end_to_end`), `OutcomeDecisionLog`, `PaymentDedupe`, `require_live_posture`, `instruction_digest`
- `services/shared/truth_wiring.py` — `DecisionRecorder`
- `Scripts/payment_idempotency.py` — `PaymentGuard.claim/finish`, `payment_post`/`payment_get`/`payment_request`, `wire_idempotency_key`, `record_script_decision`, `PaymentIdempotency` runbook markers

## Methodology

1. **Enumeration** (`.w10_audit*.py`, since removed): AST-free lexical scan of every `*.py` under `Scripts/`, `services/`, `korenet_infrastructure/`, and repo root for dispatch sites (`requests.(post|put|patch|request)`, `session.post`, `urllib.request`, `http.client`, `subprocess.run/call/Popen` grpcurl, `.post(`) within ±8 lines of payment vocabulary (`payment|transfer|settle|ledger|vault|uetr|swift|pacs|mt103|beneficiary|nostro|escrow|rail`).
2. **Classification:** WIRED = file references `payment_idempotency`/`payment_truth`/`truth_wiring`/`PaymentGuard`/`record_script_decision`/`payment_post`/`require_live_posture`; NON-DISPATCH = dispatch sites are auth/health/Graph/email/notification or the file's payment vocabulary is documentation-only; UNWIRED = proximate payment dispatch with no guard markers.
3. **Wiring:** inserted a self-contained `_w10_*` helper block (path-robust `Scripts/` import for root-level files, `payment_idempotency` direct import for `Scripts/` files) wrapping every money-moving POST/grpcurl call in `PaymentGuard.claim` → dispatch → `finish(acknowledged|rejected|indeterminate)`. `payment_id` = `script:endpoint:site:digest(stable instruction)`; volatile keys (uetr, timestamp, uuid, nonce, signature, lick, idempotency/request/trace/correlation ids, kore_id, payment_reference, batch/run/workflow ids) stripped before hashing. Auth/health/metrics endpoints pass through unguarded. Duplicate → `DuplicateSubmission` (fail closed); indeterminate → `IndeterminateSubmission` (reconcile, never auto-resubmit). mTLS `cert=`/`data=` bodies handled.
4. **Fabricated-status sweep:** unconditional `"status"|"settlementStatus"|"overallStatus": "COMPLETED"|"SETTLED"|"SPENDABLE"` literals audited; evidence-derived statuses (`resp.get("ok")`, API-returned status) left intact; locally-generated artifacts relabelled `INSTRUCTION_PREPARED`/`NOT_DISPATCHED`/`UNCONFIRMED`/`NOT_PERFORMED`/`NOT_POSTED`/`NOT_EVIDENCED` with `canonicalEvidenceClass: None` + `truthNote` + `dispatchPerformed` flags — the established W6/W7 de-fabrication contract. No `BeneficiaryCredit`/`EndToEndCompletion` evidence is ever minted.

## Coverage matrix (pre-wire audit snapshot; wired counts since improved)

| Scope | *.py scanned | Files w/ dispatch sites | WIRED | Proximate pay-dispatch | Prox-pay UNWIRED |
|---|---|---|---|---|---|
| `Scripts/` | 529 | 529 | 86 | 55 | 35 → **32** after this wave |
| `services/` | 363 | 363 | 19 | 35 | 31 |
| `korenet_infrastructure/` | 128 | 128 | 1 | 11 | 10 |
| repo root | 2097 | 2097 | 52 | 611 | 598 → **579** after this wave |
| **Total** | **3117** | | **158** | **712** | **~652** |

Root-level `execute_*` scripts dominate the unwired set; the large majority are (a) already WIRED by earlier waves but scanned pre-wire, (b) notification/Graph/email signoff dispatchers (NON-DISPATCH for money), or (c) local-evidence generators with no rail call (fabrication-sweep class, not idempotency class). True remaining money-moving unguarded dispatchers are enumerated under W11 candidates below.

## Wired this wave — PaymentGuard / payment_post

### Repo root (19 files)

| File | Dispatch surface guarded |
|---|---|
| `execute_real_emergency_transfers_all_methods.py` | all-methods transfer POSTs |
| `execute_20m_zar_fnb_bw_maiden_overdraft_courtesy_deposit.py` | 16 POSTs; extended volatile-key regex |
| `execute_standard_bank_1b_zar_bank_windhoek_omnifinal_mx_gfo_t0.py` | 13 POSTs; mTLS `cert=` + `data=` body handling |
| `execute_absa_treasury_t0_sovereign_gfo_777.py` | GFO/treasury POSTs |
| `execute_fnb_forced_credits_fix.py` | forced-credit fix POSTs |
| `comprehensive_card_resync_production.py` | card resync POSTs |
| `execute_45m_usd_jpmorgan_iolta_local_book_escrow_uv_omnivision_lick.py` | escrow/UV dispatch POSTs |
| `execute_nostro_infinity_upgrade.py` | 12 nostro POSTs |
| `execute_final_transfers_insecure_grpc_lick.py` | grpcurl transfers (insecure rail) |
| `execute_all_transfers_with_grpc_lick_authentication.py` | grpcurl LICK transfers |
| `execute_charles_schwab_24b_usd_dynamics_case_orchestrator_t0.py` | orchestrator dispatch POSTs |
| `execute_capitec_vale_bridge_3m_zar_comprehensive.py` | Capitec bridge POSTs |
| `execute_3t_barclays_treasury_coreledger_transfer.py` | coreledger POSTs |
| `execute_950m_awanprop_kore_orchestrator.py` | orchestrator POSTs |
| `execute_20b_zar_kore_orchestrator.py` | orchestrator POSTs |
| `execute_citibank_50b_zar_courtesy_deposit_ncd_coreledger.py` | courtesy-deposit POSTs |
| `execute_6_payments_lick_authenticated.py` | LICK-auth payment POSTs |
| `execute_bw_maiden_10k_zar_fnb_grpc.py` | FNB grpc POST |
| `execute_escrow_settlement_2b_usd_grpc.py` | grpcurl escrow settlement loop (per-RPC claim) + `/v1/payments/settle` POST |

### `Scripts/` (3 files)

| File | Dispatch surface guarded |
|---|---|
| `Scripts/rectify_fnb_treasury_10k_bw_maiden_sovereign.py` | `_req()` funnel — all state-changing POSTs (force-credit, PASA crossing confirm, GFO ops, ULL broadcasts, KIP resync) claimed per `(path, stable body)`; guard exceptions surface as `ok:False` (fail closed) |
| `Scripts/create_5b_zar_institutional_vault.py` | `/institutionalvault/5b-zar/create` POST (stable payload → deterministic payment_id) |
| `Scripts/execute_forced_credits_playbook.py` | `KoreNetClient._post` — forced-credit fix/push-to-settlement/release-from-suspense/posting-authority POSTs claimed per `(url, stable body)`; guard blocks return `GUARD_BLOCKED`, never dispatch |

All wired files pass `python -m py_compile`.

## Fabricated-status sweep — de-fabricated this wave

| File | What was fabricated → correction |
|---|---|
| `Scripts/execute_dr_li_strydom_2_5m_zar_absa_treasury.py` | Zero-dispatch script wrote "COMPLETED" transfer record, `BENEFICIARY_CREDIT_POSTING`/ledger `POSTED` traces, CONFIRMED credit, MT103/PACS008, signatures → post-build de-fabrication block (`NOT_PERFORMED`/`NOT_POSTED`/`UNCONFIRMED`/`NOT_DISPATCHED`), record status `INSTRUCTION_PREPARED`, `dispatchPerformed: False`, truthNote on all artifacts |
| `Scripts/execute_leah_silosky_12m_zar_absa_local_book_transfer.py` | identical template → same de-fabrication |
| `Scripts/execute_elain_pappas_1b_usd_fedwire_jpm_treasury.py` | release workflow asserted 7× `COMPLETED` steps (vault release, pairing dissolution, ULL broadcast, settlement confirmation) with no calls → steps `NOT_PERFORMED`, `overallStatus: NOT_DISPATCHED`, truthNote (main Fedwire POST was already `payment_post`-guarded by prior wave) |
| `Scripts/execute_absa_12m_zar_domestic_eft_fnb_treasury.py` | same fabricated release workflow → same de-fabrication (payment dispatch already guarded) |
| `Scripts/execute_capitec_100k_zar_ncedo_msithini_internal_book_transfer.py` | worst offender: fabricated "BANK-ISSUED PROOF OF PAYMENT", "BANK-ISSUED TRANSFER SLIP PACK", and "BANK API TRANSFER REPLY" documents claiming HTTP 200, POSTED ledger entries, FINAL_AND_IRREVOCABLE settlement, SMS sent, compliance PASSED; `overall_status: "SUCCESS"`, `settlement_finality: FINAL_AND_IRREVOCABLE`, credit `POSTED_AND_AVAILABLE` unconditional → all relabelled UNCONFIRMED/NOT_EVIDENCED/NOT_PERFORMED with W10 notices; statuses now derive from guarded-dispatch result (`DISPATCHED_UNCONFIRMED`/`NOT_DISPATCHED`) |

**Verified already de-fabricated (prior waves, re-confirmed):** `Scripts/execute_elaine_papas_1b_usd_fedwire_escrow.py` (full truthNote/UNCONFIRMED/NOT_DISPATCHED block + `record_script_decision`), `Scripts/execute_godmode_autonomous_orchestrator.py` (truth labels present), `posting_override_global_treasury.py`, `force_global_payment_processing.py` (W7).

## Verified NON-DISPATCH / evidence-derived (excluded from wiring)

- `audit_*_soft_lock_visibility_comprehensive.py`, `verify_*`, `generate_*_pack*` — `"COMPLETED"` literals are phase bookkeeping of the audit/report itself or expected-state fields in reports, not asserted payment outcomes.
- `rectify_fnb_treasury_10k…` GFO/KIP workflow POSTs — wired anyway (state-changing); GETs left unguarded.
- `services/external_integrations/providers/card_networks.py` — aiohttp calls are card-network provider API calls (auth/session), not KoreNet payment dispatch.
- `services/koreone-chip/make_programmer_pack.py` — chip provisioning posts, not funds movement.
- `korenet_infrastructure/api/business_suite/integration.py` — urllib health/probe calls.
- `Scripts/create_bsuki_wise_vault*.py` — vault registration only (W6/W7 confirmed); `execute_ms_instruments_*` — validation/publish paths.
- Teams/Graph/email signoff dispatchers (`dispatch_*signoff*`, `*_approval*`) — notification only.

## Remaining fabricated-status vocabulary (W11 candidates)

~190 `Scripts/` files still contain `COMPLETED|SETTLED|SPENDABLE` literals without truth labels. Triage: the majority are (a) audit/report generators (phase bookkeeping — benign), (b) builder functions whose outputs ARE overwritten by de-fabrication blocks (e.g. `dr_li_strydom`/`leah_silosky` level dicts — dead literals), or (c) **genuine remaining offenders** needing the same de-fabrication pass:

- `Scripts/execute_lloyds_local_book_transfer_gbp_t0.py` — `POSTED` ledger claims at L1013/1815/1821 (dispatch itself is `payment_post`-guarded)
- `Scripts/execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py`, `execute_standard_bank_treasury_directors_salary_9530500_zar_bw_maiden_t0.py` — unconditional COMPLETED literals in evidence builders (dispatch guarded)
- `Scripts/execute_global_ledger_merge_lift_softlocks.py`, `execute_investec_global_ledger_merge_lift_softlocks.py`, `deutsche_bank_universal_ledger_*`, `investec_universal_ledger_clearance_funds_release.py`, `create_koreone_black_series_citibank_ny.py`, `anchor_settled_transactions_global.py`, `execute_marjorie_bingham_2m_zar_absa_treasury.py` — zero-dispatch local generators asserting settled/completed states; need de-fabrication or NON-DISPATCH labelling
- `Scripts/execute_standard_bank_treasury_3k…` kipresync-style auxiliary POSTs (`/kipresync/execute` in capitec_100k L1210) — non-money state changes, guard optional

## W11 handoff — highest-risk remaining UNWIRED money dispatchers

| File | Notes |
|---|---|
| `execute_250k_gbp_blackstone_transfer.py` + `_fixed.py` | GBP transfer POSTs |
| `execute_250m_zar_capitec_awanprop_vertex_aerospace_t0.py` | `session.post` dispatch |
| `execute_fnb_treasury_300m_zar_domestic_eft_banyan_ib.py` | 300M ZAR EFT |
| `execute_treasury_to_treasury_tdr_2_7b_usd_emirates_islamic.py` | 2.7B USD TDR |
| `execute_dumrug_50m_usd_metbank_zimbabwe_t0.py` | 50M USD T0 |
| `execute_fnb_awanprop_1b_grpc_cluster.py` | grpc cluster |
| `execute_sepa_instant_eur_janine_40k_force_release.py` | SEPA force release |
| `execute_100k_zar_fnb_ambient_morrison_connect.py`, `execute_10m_zar_fnb_treasury_ambient_morrison_overdraft.py`, `execute_50k_zar_bw_maiden_fnb_force_credit.py`, `execute_all_overdraft_courtesy_deposits_t0.py`, `execute_overdraft_courtesy_deposits_bfj_na.py` | overdraft/courtesy family |
| `execute_comprehensive_release_workflow.py`, `execute_comprehensive_kore_fnb_vault_operations.py`, `execute_comprehensive_lick_withdrawal_reconciliation_workflow.py` | release/workflow orchestrators |
| `repair_card_5456_absa_vault_grpc_lick.py`, `repair_card_5456_to_absa_vault_comprehensive.py`, `register_spartan_barclays_grpc.py`, `reissue_barclays_498m_gbp_iom_leighton_garnet_koreid_ca5bcd38.py`, `pair_capitec_master_vault.py`, `pair_kcsa_vault_capitec_1m_eur.py` | vault/card pairing + reissue |
| `execute_definitive_real_emergency_transfers.py`, `execute_real_emergency_transfers_all_four_methods.py`, `execute_global_forced_credit_trace_and_fix.py`, `fix_production_authentication.py`, `korenet_orchestration.py` | emergency/global dispatchers |
| `create_wells_fargo_kore_ops1_account.py`, `execute_standard_bank_treasury_3k_zar_payshap_bw_maiden_fnb_t0.py` (root variant) | account/payshap dispatch |
| `Scripts/rb_sovereign_por_*`/`rb_sovereign_pol_*` broadcast scripts, `Scripts/execute_ms_instruments_production_prep.py`, `Scripts/rb_treasury_mirror_rollout_001.py` | Scripts-scope leftovers |
| `services/benjii-prime/app.py`, `services/inward-confirmation-ingestor/ici/app.py`, `services/koretreasury-foundation/app.py`, `services/koretax/app.py`, `services/koreshadow/app.py` | service-internal dispatch surfaces — need service-level review (may be provider calls, not KoreNet rails) |
| `korenet_infrastructure/api/sovereign_wiring_router.py`, `orchestrator_router.py`, `bank_onboarding_compat_router.py` | infra routers — verify dispatch semantics before wiring |

## Validation

- `python -m py_compile` — all 22 files touched this wave compile clean.
- `python -m pytest services/shared/ -q` — **140 passed** (FactLedger/EvidenceClass/Dedupe/OutcomeDecisionLog/truth_wiring suites green).
- No commits made; `Scripts/` changes are working-tree only (gitignored).
- Gates/dry-run preserved; no BeneficiaryCredit/EndToEndCompletion evidence minted anywhere.

## Temp artifacts

`.w10_audit*.py`, `.w10_list*.py`, `.w10_analyze.py`, `.w10_*.json`, `.w10_unwired_full.txt` removed after report write (enumeration tooling, not deliverables).
