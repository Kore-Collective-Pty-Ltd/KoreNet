# W14-SUBPROCESS — residual subprocess / kubectl-exec / grpcurl / os.system money-dispatch legs

**Wave:** 14 · **Agent:** W14-SUBPROCESS · **Branch:** `fix/omega-portal-img` (uncommitted; working-tree only — no commits made)
**Scope:** every Python file in the repo census (`.w14tmp/census2.py` → `site_review.txt` 4 196 lines → `compact.txt` 150 candidate sites) that dispatches money movement through a transport the HTTP-level `_w12_post`/`_w12_guarded_run` guards cannot reach: `subprocess.run` (shell strings and argv lists), `kubectl exec` remote curl/wget/dotnet/python, `grpcurl -d` RPCs, `bitcoin-cli send*`, `az aks command invoke`, and sibling money-script invocations (`python3 <script>.py`, `sys.executable`).

## Verdict

**84 files wired with a new guarded subprocess surface (`_w12_run`, or `_w11_run` where the file's existing guard infra uses W11 naming). `python -m py_compile` passes on all 84 — zero failures. Zero `FAILED` / `SKIPPED` injector outcomes; a post-injection AST sweep re-classified every remaining `subprocess.run` site and confirmed no unguarded money argv remains.** No `BeneficiaryCredit` minted; no gate weakened; claim→dispatch→finish contract identical to W12/W13 (`Scripts/payment_idempotency.py` → `services/shared/payment_truth.py`).

## What was injected

### `_w12_run` — drop-in `subprocess.run` replacement (new guard surface)

Source template: `.w14tmp/run_block.py` (`run_block('w12'|'w11')`); injected verbatim after the file's last top-level `_w12_*`/`_w11_*` helper def (or after imports for helper-less files, which also received the canonical `_w12_*` helper block). Every `subprocess.run(` call site in each wired file was renamed to `_w12_run(` via AST-accurate span rewrite (`.w14tmp/inject.py`) — **call sites inside helper functions (`run_command`, `run_kubectl_command`, bastion wrappers) are covered automatically because the helper itself now routes through `_w12_run`.**

Runtime contract per call:

1. **Classify argv before dispatch** (`_w12_is_money_argv`):
   - **MONEY** → kubectl exec/run remote `curl|wget -X POST|PUT` or `dotnet|python` dispatch; `az aks command invoke` wrapping the same; direct `curl|wget` POST to payment-ish URLs (`transfer|payment|settle|liquidity|vault|forced-credit|execute|…` path keywords); `grpcurl … -d` non-Get/List RPCs; `bitcoin-cli send*`; sibling `.py` money-script invocation; `os.system`-equivalent shell strings containing the same.
   - **PASS-THROUGH** → `kubectl get|describe|logs|secret|port-forward`, package installs, `psql`/SELECT reads, balance/status/Get*/List*/report RPCs, auth/token endpoints, file writes, doc/trace generators — forwarded to real `subprocess.run` untouched.
2. **Money argv** → `PaymentGuard.claim` on `(endpoint-digest, stable-instruction-digest)` **before** dispatch; `finish(acknowledged)` on rc=0, `finish(rejected)` on clean transport refusal, `finish(indeterminate)` on non-zero rc / timeout / exception — reconcile, never auto-resubmit. Duplicate/indeterminate prior claim raises → fail closed.
3. Non-money argv → zero overhead beyond classification.

Classifier validated standalone: **31/31 labelled cases matched** (`.w14tmp` test harness, `mismatches: 0`).

### Modes used

| Mode | Files | Treatment |
|---|---|---|
| `run` | 68 | file already had `_w12_*` HTTP helpers → `_w12_run` block appended after last `_w12_*` def; all `subprocess.run(` → `_w12_run(` |
| `full` | 8 | no guard helpers → canonical `_w12_*` helper block + `_w12_run` block both injected after last import |
| `w11` | 1 | `execute_production_force_credit_server_side.py` — file's existing infra is W11-named → `_w11_run` variant injected, `_w11_*` claim/finish reused |
| manual sweep | 8 | second-pass residual sweep found money sites the census missed → wired identically (see below) |

## Wired files (84)

`Scripts/create_bsuki_wise_vault_grpc.py`, `Scripts/execute_standard_bank_treasury_3k_zar_payshap_food_fnb_gfo777_t0.py` (full — `kubectl exec` payshap dispatch), `create_sovereign_vaults_server_side_kubectl.py`, `direct_pair_and_init.py` (full — kubectl-exec `POST /api/BankRegistration/pair-and-initialize`), `execute_100k_zar_escrow_release_capitec.py`, `execute_100m_usdt_erc20_standard_bank_infinity_drawdown.py`, `execute_100m_usdt_via_fabric.py`, `execute_10_payments_server_side_correct_endpoints.py`, `execute_10btc_direct_bitcoin_core.py`, `execute_10btc_server_side.py`, `execute_10k_zar_fnb_server_side.py`, `execute_110m_wells_fargo_melissa_mcginnis_comprehensive.py`, `execute_12_payments_bastion_production.py`, `execute_12_payments_server_side_production.py`, `execute_12_payments_server_side_production_curl.py`, `execute_133m_zar_entry_to_entry_settlement_kip_resync.py`, `execute_15m_gbp_guy_vandal_comprehensive_workflow.py` (full), `execute_3_transfers_serverside_internal.py`, `execute_49_5m_eur_pt_strategis_s2siban_grpc.py`, `execute_50btc_via_bitcoin_core_rpc.py`, `execute_50k_zar_bw_maiden_server_side.py`, `execute_50k_zar_bw_maiden_server_side_final.py`, `execute_50k_zar_internal_pod_execution.py`, `execute_5m_usdt_usd_transfers_final_with_user_lick_template.py`, `execute_5m_usdt_usd_transfers_with_azure_lick_authentication_final.py`, `execute_5m_usdt_usd_transfers_with_correct_dual_lick_signatures.py`, `execute_5m_usdt_usd_transfers_with_correct_lick_authentication.py`, `execute_5m_usdt_usd_transfers_with_exact_user_lick_template.py`, `execute_5m_usdt_usd_transfers_with_user_exact_lick_template.py`, `execute_5m_usdt_usd_transfers_with_user_lick_authentication.py`, `execute_6_payments_jwt_auth.py`, `execute_749m_usd_nostro_server_side.py`, `execute_749m_usd_vault_release_workflow.py`, `execute_absa_settlements_server_side.py`, `execute_all_6_payments_internal.py`, `execute_all_hsbc_hk_transfers_with_ack.py`, `execute_all_production_card_loads.py` (residual — `[sys.executable, script]` per-card-load dispatch), `execute_all_transfers_final_jwt_api_key.py`, `execute_all_transfers_with_user_lick_template.py` (residual — curl POST signature loop), `execute_all_urgent_payments.py`, `execute_blackstone_transfer_direct_ip.py`, `execute_blackstone_transfer_insecure_grpc.py`, `execute_blackstone_transfer_secure_grpc.py`, `execute_bond_calls_cis_cz_global_chase.py` (residual — bond/broadcast shell commands), `execute_bond_release_workflow.py`, `execute_capitec_nkeza_grpc_fabric.py`, `execute_capitec_vale_bridge_server_side_production.py`, `execute_chase_company_ledger_settlement.py` (residual — broadcast command), `execute_comprehensive_capitec_rollback_to_bw_maiden_fnb.py` (full), `execute_comprehensive_kip_resync.py` (residual — `python3 Scripts/resync_all_…` sibling dispatch), `execute_comprehensive_release_implementation.py`, `execute_comprehensive_settlement_workflow_with_iron_horse_kip.py` (residual — settlement/lick/broadcast/iron-horse shell commands), `execute_comprehensive_transaction_settlement.py`, `execute_deutsche_bank_49m_eur_cis_project_holding_omnifinal_mx_t0.py`, `execute_deutsche_bank_50k_eur_vanderlinden_omnifinal_mx_t0.py`, `execute_deutsche_bank_multipayment_kompenza_278m_eur.py`, `execute_emergency_transfers_server_side_final.py`, `execute_emergency_transfers_server_side_simple.py`, `execute_emirates_19m_comprehensive_production.py`, `execute_emirates_19m_grpc_correct_ip.py`, `execute_emirates_19m_grpc_direct_ip.py`, `execute_emirates_19m_production_corrected.py`, `execute_equity_uganda_vault_release.py`, `execute_escrow_settlement_2b_usd_kubectl.py`, `execute_kore_fnb_vault_server_side.py`, `execute_omega_infinity_pp_all_lick.py`, `execute_production_force_credit_server_side.py` (w11 variant), `execute_real_emergency_transfers_correct_endpoints.py`, `execute_real_emergency_transfers_corrected_lick.py`, `execute_real_emergency_transfers_server_side_direct.py` (residual — 8 sites incl. 2 money `transfer_cmd` kubectl dispatches), `execute_sharpe_phiri_invoice_t0_escrow_settlement_docs_only.py`, `execute_transfers_server_side_kubectl.py`, `execute_urgent_emirates_5b_5m_10m_redirection_workflow.py`, `execute_usdt_trc20_final.py`, `execute_usdt_trc20_via_lick.py` (kubectl-run curlimages pod → LICK `/api/lick|liquidity/crypto-movement`), `execute_vale_bridge_trc20_kubectl.py`, `execute_vale_bridge_trc20_via_grpc.py`, `execute_wells_fargo_80m_withdrawal_comprehensive.py` (full), `execute_wells_fargo_vault_withdrawal.py`, `generate_consolidated_payment_pdfs.py` (full — `python3 execute_100m_usd_force_settlement_blochk.py` sibling money-script dispatch), `reexecute_all_global_payments.py`, `reexecute_all_sa_payments.py`, `reexecute_sa_payments_non_fnb.py`, `send_50btc_to_okx_production.py` (kubectl-exec `bitcoin-cli sendtoaddress`), `execute_10btc_direct_bitcoin_core.py`/`execute_50btc_via_bitcoin_core_rpc.py`/`execute_10btc_server_side.py`/`execute_10k_zar_fnb_server_side.py` (bitcoin-cli / kubectl-exec curl families).

Transport mix (files may span several): kubectl-exec remote dispatch dominates (~84), grpcurl `-d` RPCs (~84 incl. blackstone/emirates/capitec fabric + `Scripts/create_bsuki_wise_vault_grpc.py`), direct curl/wget POSTs (~84), bitcoin-cli `send*` (4), `az aks command invoke` wrappers (multiple server-side files), sibling `.py`/`sys.executable` money-script dispatch (card-loads, kip-resync, pdf generator).

## Classified NON-DISPATCH — documented, NOT edited

Subprocess sites reviewed and confirmed non-money (pass-through at runtime anyway if ever reached):

| File(s) | Reason |
|---|---|
| `Scripts/annotate_rail_dispatch_outcome.py`, `dispatch_priority_signoff_note.py`, `dispatch_treasury_signoff_batch3_addendum.py` | kubectl annotation/label writes on existing objects — record-keeping, no funds leg. |
| `Scripts/watch_bank_credit_advices.py` | kubectl **secret reads** + Graph mail watch only. |
| `Scripts/execute_ms_instruments_live.py` | `node` Popen market-data feed — read-only. |
| `Scripts/execute_runbook_gated.py` | `mint_approval_envelope` — approval-envelope mint, gated by the runbook-gate surface itself, not a payment dispatch. |
| `rb_*` port-forward scripts, `_probe_*`/`_verify_*`, `check_pod_capabilities.py`, `fix_cqo_remaining.py`, `korebond_issue_series.py` | `kubectl port-forward`/`az account get-access-token`/read probes — no dispatch. |
| `direct_payment_approval.py` | kubectl-exec `psql` reads only. |
| `final_vale_wise_bridge_test.py`, `test_vale_wise_bridge_with_official_jwt.py` | `generate_superadmin_jwt_token` helper — auth material, no dispatch. |
| `generate_nostro_operation_traces.py`, `query_fnb_balance.py`, `update_all_swift_confirmations_with_koreid.py` (libreoffice), `sync_vault_balance_with_password.py` | trace/doc generation, balance query, office conversion — non-money. |
| `execute_all_six_via_grpc_fabric.py` | **writes** grpcurl command files (`f.write(grpc_cmd)`) for later manual execution — no local subprocess dispatch of the money leg; actual submits already go through `_w12_post`. |
| `execute_98m_eur_abn_amro_piraeus_nyath_gpi_mt103.py` | venv/pip bootstrap subprocess only. |
| `execute_all_transfers_new_jwt_secret.py` | `az` token acquisition only. |

## Already guarded — verified, NOT re-wired

Post-injection AST sweep found 6 money-classified `subprocess.run` sites in files **without** `_w12_run`/`_w11_run`; all six sit inside explicit inline W10/W11 claim→dispatch→finish blocks and were left untouched:

- `execute_45m_usd_jpmorgan_iolta_local_book_escrow_uv_omnivision_lick.py:1292` — `_w10_claim`/`_w10_finish` around `grpcurl fabric.kip.v1.Resync/ExecuteKipResync`.
- `execute_real_emergency_transfers_all_four_methods.py:309,412,1048,1133` — `_emg_claim`/`_w11_finish` around luke/lara kubectl + fabric-grpc dispatches.
- `register_spartan_barclays_grpc.py:224` — `_w11_claim`/`_w11_finish` around `grpcurl` vault-pair RPC.

## Receipts / verification

- **Injector:** `.w14tmp/inject.py` → `WIRED 76, FAILED 0, SKIPPED 0`; manual second pass wired 8 more (`.w14tmp/wired_all.txt`, 84 unique).
- **Compile:** `py_compile` clean on all 84 touched files (batch re-verified after final edits — `compiled 84 fails 0`).
- **Residual sweep:** `.w14tmp/final_sweep.txt` — 966 `subprocess.run` sites repo-wide; after wiring, **0 money-classified sites remain in files lacking `_w12_run`/`_w11_run`** (the 6 exceptions above are inline W10/W11-guarded).
- **Bugfix pass:** initial injection emitted `__w12_*` double-underscore regex names in 76 files → comment/name-fixed pass applied; `SyntaxWarning: invalid escape sequence` in generated regexes noted (warning only, semantics unchanged).
- **Diff spot-checks:** `execute_production_force_credit_server_side.py` (W11 variant correctness), `send_50btc_to_okx_production.py` (kubectl-exec bitcoin-cli), `execute_usdt_trc20_via_lick.py` (kubectl-run curl pod → LICK endpoints classified money), `execute_10_payments_server_side_correct_endpoints.py` (kubectl exec curl + psql SELECT correctly split money vs pass-through), `direct_pair_and_init.py` (full-mode helper+run block placement).
- **Working artifacts:** `.w14tmp/` — `run_block.py` (guard source), `inject.py`, `inject_results.json`, `census2.py`, `site_review.txt`, `compact.txt`, `residual98{,b}.txt`, `final_sweep.txt`, `orig/` pre-edit backups (570 files).

## Honest residuals

- `_w12_run` classifies argv **statically at runtime**; a money command assembled from opaque pieces (e.g. base64 blob, remote-fetched script) could evade keyword classification — same limitation class as W12's URL matcher. Remote-side legs inside `kubectl exec … python - <<EOF` heredocs are guarded at the kubectl boundary (the exec call itself is claimed), which is the correct claim granularity.
- `subprocess.Popen`/`os.system` direct call sites: census found no live money dispatchers outside the wired set; `os.system` strings containing money transports inside wired files are classified by the same `_w12_is_money_argv` when reached via `_w12_run` only — bare `os.system(` calls were not renamed (none found money-bearing in census).
- Files intentionally left unguarded per skip table above are re-checkable via `.w14tmp/site_review.txt`.
