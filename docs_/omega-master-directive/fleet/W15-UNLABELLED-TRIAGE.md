# W15-UNLABELLED-TRIAGE — truth-label triage of the ~1,771 unlabelled payment-context files

**Wave:** 15 · **Agent:** W15-UNLABELLED-TRIAGE · **Branch:** `fix/omega-portal-img` (working tree; no commits made)
**Builds on:** W14-CLOSING-AUDIT §3 (1,771 payment-context files without truth labels; ~139–152 wired files with assertive residuals; Python side of `PaymentTruthReporting` never swept).

---

## Verdict up front

The unlabelled population is **6,137 `*.py` files** under the task vocabulary
(`settlement|payment|transfer|pacs|uetr|nostro|vostro|rail|mtNNN`) that carry
**no guard markers** (`_w12_|PaymentGuard|truth_wiring|_grpc_guard` plus the
W12/W14 marker set: `payment_idempotency|payment_truth|record_script_decision|
payment_post|require_live_posture|_fnb_|_gfo777_|_tdr_|_sepa_|idempotency.claim`)
and **no truth label** (`truthNote|W14-PDF-TRUTH|UNVERIFIED|UNCONFIRMED|
NOT_EVIDENCED|…`). Of those, **1,159 carry asserted settlement literals**
(`SETTLED|SPENDABLE|COMPLETED|BANK-ISSUED|T+0_SETTLED|FINAL_AND_IRREVOCABLE|CREDITED`).

Triage of the literal-bearing set: **845 class-(b) report/assert surfaces**,
**~100 class-(a) dispatch-miss candidates**, **213 class-(c) read/query**.

**Fixed this wave:** 230 operator-facing/report-tier files — W15 truth header +
doc-bound status relabel via an adapted W14-PDF-TRUTH codemod; all compile.
**Flagged for W15-VAULT-RELEASE:** ~93 files with live money-endpoint POSTs and
no PaymentGuard (precise lists below + `.w15tmp/flags/*.txt`).

---

## 1. Enumeration

Method: `.w15tmp/triage.py` → `.w15tmp/triage.json`. Scopes identical to W14:
repo-root top-level `*.py` + recursive `Scripts/`, `korenet_infrastructure/`,
`services/` (site-packages/node_modules/vendored/`__pycache__`/`.w*tmp` excluded).

| Measure | Count |
|---|---|
| *.py scanned (same 4 scopes) | ~12.6k |
| Payment-vocab files lacking guard markers AND truth labels | **6,137** |
| …of which carry asserted settlement literals | **1,159** |
| …of which are pure read/query (no literals, no write endpoints) | ~4,395 |
| …dispatch-ish without a money-endpoint literal (`A?`) | 584 (unverified — mostly provisioning/Graph/email POSTs) |

Note on counts: W14's "1,771" was the literal-bearing payment-context subset at
audit time. This wave's literal-bearing unlabelled set is 1,159 — smaller because
the W14-PDF-TRUTH wave (972 files) and parallel sessions labelled part of the
population since. The 6,137 figure uses the task's literal vocabulary list and is
the honest current denominator; the earlier broad-vocabulary variant of the same
scan yields 6,898 (difference = files matching only `credit|debit|vault|ledger|
treasury|wire|escrow|swift|beneficiary|payout|disburse|eft|sepa|samos|rtgs|
fedwire`).

## 2. Class split (literal-bearing unlabelled files, n=1,159)

| Class | Definition | Count |
|---|---|---|
| **(a) dispatch miss** | live write call + money-move endpoint, no guard | **~100 candidates → ~93 confirmed-suspicious after evidence pass** (§4) |
| **(b) report/assert** | asserted `SETTLED/SPENDABLE/…` literals surfaced via print/JSON/PDF/report output | **845** |
| **(c) read/query** | queries/reads without asserting state | **213** (+ remainder of the 6,137) — skipped per method |

Class-(b) exceeds the ~150 threshold → per task, the **operator-facing/report
tier was fixed** (230 files) and the remainder is listed, not silently dropped.

## 3. What was fixed (class b — operator-facing/report tier)

Codemod: `.w15tmp/w15_defab.py` — adapted from the proven `.w14tmp/pdf_defab.py`
(W14-PDF-TRUTH). Changes vs W14: candidate list `.w15tmp/w15_cands.txt`;
`W15-TRUTH`/`truthNote` header; `print` removed from the anchored logic-skip so
status claims emitted via `print()` on report surfaces are relabelled (doc-line
gates DOCROW/BANNER/DOCLABEL/DOCCELL unchanged — logic lines, comparisons,
payloads, `requests.*`, assignments and comments are never touched).

Candidate tier = the 105 report-named files (`report|monitor|audit|status|
dashboard|pack|pdf|doc|verify|check|summary|sweep|observe|trace|recon|alert|
notif|sitrep|brief|digest|statement`) **plus** 125 `execute_/generate_/
post_settlement_/monitor_/verify_/check_/audit_/build_/consolidate_/complete_/
update_/move_/issue_/force_/redirect_/create_/orchestrate_/master_wallet_/
client_dashboard_/itt_dashboard_/payment_status_/ledger_monitor_/deep_payment_/
real_sunnex_/kip_/williams_/capitec_/post_settlement_` files that emit
asserted literals to operator output — **230 files total**.

Per file: asserted doc-bound statuses relabelled to the W12/W14 vocabulary
(`SETTLED→UNCONFIRMED`, `SPENDABLE→NOT_EVIDENCED`, `POSTED→NOT_POSTED`,
`CREDITED→NOT CREDITED`, `COMPLETED→NOT_EVIDENCED`, `BANK-ISSUED→UNVERIFIED`,
`CONFIRMED→UNCONFIRMED`, `RELEASED→RELEASE_UNCONFIRMED`, etc.) and a header
stamped:

```
# W15-TRUTH: asserted payment/settlement statuses in operator/report output relabelled
# UNVERIFIED / NOT_* / UNCONFIRMED — this surface holds no rail/ledger/bank evidence.
# truthNote: read/report surface; no dispatch, posting, credit or settlement evidence exists unless explicitly evidenced.
```

Results: **230/230 processed, 0 errors** — 161 files had doc-bound claims
rewritten, 69 were header-only (their literals live in matcher tuples /
assignments / docstrings — the conservative remainder noted below).
Receipts: `.w15tmp/changed.txt` (all 230 paths), `.w15tmp/w15_cands.txt`.

Spot-verified: `generate_fnb_bank_issued_txt_docs_50k_bw_maiden.py` —
`"Node Desk Crossing: COMPLETED"→NOT_EVIDENCED`, `"PASA Clearing: COMPLETED"→
NOT_EVIDENCED`, `"Status: CREDITED"→NOT CREDITED`, `"ACCOUNT CREDITED"→
"ACCOUNT NOT CREDITED"`, `"SYSTEM VERIFIED - FUNDS CREDITED"→"SYSTEM
UNVERIFIED - FUNDS NOT CREDITED"`. Honest, no evidence invented.

**Compile receipt:** all 230 touched files pass `py_compile` (in-codemod
`compile()` gate + independent `py_compile.compile` sweep — 230 compiled, 0 fails).

## 4. Class (a) — dispatch misses flagged for W15-VAULT-RELEASE

Deep pass `.w15tmp/classA_verdict.py` → `.w15tmp/classA_verdicts.json` over the
344 files with dispatch primitives + money-endpoint strings: **142 have both a
live (non-comment) money-move endpoint AND a live write call** and no guard
markers. Evidence-bucketed (`.w15tmp/flags/*.txt`):

| Bucket | n | Disposition |
|---|---|---|
| `KORENET-DISPATCH.txt` | 28 | **Flag — probable misses.** Live POST/PUT to `api.korenet.cloud`/`fabric.korenet.cloud` money endpoints (`/api/transfer`, `/api/vault/{id}/release-funds`, `/v1/settlement/execute`, `/api/v1/transfer/force-credit`, `/api/v1/payments/settle`, `/v1/transfer/vault-to-bank`, `/api/Transfer/iban-transfer`, flashloan `/api/flashloan/settle`, `/v2/payments/create`, `nostro-transfer`, `crypto-transfer`, `GlobalCompletePostTransfer/execute`, `/api/v1/settlement/process`, `/api/universal-settlement/…`, `/v1/settlement/replay`, `/v1/escrow/postpaymentreport` variants). Includes W14-known residuals `integrate_capitec_vault_1560706447_complete.py`, `global_deal_realignment.py`-adjacent surfaces, plus `deep_payment_diagnostic.py` (`/v1/settlement/replay`), `execute_production_transfers_with_superadmin_lick.py` (`force-credit`), `execute_20b_fund_release_server_side.py`, `execute_comprehensive_vault_release_all_types.py`, `execute_global_release_with_ledger_repair.py`, `execute_release_workflow_for_transfer.py`, `execute_ibutho_500b_kip_resync_gfo36_post_completion.py` (`/api/v1/payments/settle`), `execute_szl_eswatini_payments.py`, `execute_5b_dtc_jpmorgan_hamilton_reserve_comprehensive_release.py`, `submit_iso20022_production.py`, `korenet_infrastructure/sovereign/emergency_payroll_waypoints.py` (`_http_post /api/Transfer/iban-transfer`), `korenet_infrastructure/sovereign/gba_orchestrator.py` (`/v1/gba/bank/wire`), `korenet_infrastructure/banking_rails/{absa,zig}_rail_connector.py`, `korenet_infrastructure/bridges/life_bridge/finality_bridge.py`, `korenet_infrastructure/services/fnb_bank_evidence_client.py`. |
| `EXTERNAL-PROVIDER.txt` | 13 | **Flag — probable misses.** Direct POSTs to external bank/payment rails with no KoreNet guard: Wells Fargo ACH `/ach/v2/payments/direct-debits` (6 files, lit=14 each), WF FedWire `/fedwire/v1/transfers` (3), Wise `api.transferwise.com` transfers (3: `execute_sarah_payments_final.py`, `execute_sarah_production_real.py`, `execute_vale_wise_transfer.py`, `external_api_adapters.py`, `Scripts/record_wise_2398890377_cancelled.py`). These bypass the idempotency fabric entirely — highest-risk class. |
| `OTHER.txt` | 52 | **Review — mixed.** Genuine suspects (~35): `deploy_nostro_accounts_global.py` + `retrieve_all_accounts_vaults_bank_api_sovereign_stack.py` + `global_deal_realignment.py` (**already on W14's live-dispatch residual list — re-confirmed still unguarded**), `execute_20b_fund_release_server_side.py`, `execute_comprehensive_vault_release_all_types.py`, `execute_global_release_with_ledger_repair.py`, `execute_release_workflow_for_transfer.py` (`/api/vault/{id}/release[-funds]` POSTs), `execute_ibutho_500b_kip_resync_gfo36_post_completion.py` (`/api/v1/payments/settle`), `execute_150btc/156btc_flashloan_ovex_*` (`/api/flashloan/settle`), `execute_100eur_currency_cloud_{production,transfer}.py` (`/v2/payments/create`), `execute_100k_zar_investec_treasury_to_capitec_business_rtc.py` (`/api/v1/transfer/orchestrator/execute`), `execute_3_transfers_with_{LICK_auth,internal_call}.py` (`/api/Transfer/iban-transfer`), `execute_production_transfers_with_superadmin_lick.py` (`force-credit`), `execute_production_usdt_trc20.py`, `execute_real_escrow_settlement_2b_usd.py`, `execute_sohar_50btc_transfer_production.py`, `execute_spectrocoin_final_with_latest_token.py`, `execute_szl_eswatini_payments.py`, `execute_5b_dtc_jpmorgan_hamilton_reserve_comprehensive_release.py`, `execute_comprehensive_eth_transfer.py`, `execute_direct_api_calls.py`, `execute_entry_to_entry_reset.py` (`/e2e/v1/ending-settlement`), `execute_gfo_sovereign_full_sequence.py`, `execute_global_post_transfer_all_variants.py`, `execute_nbb_50b_eur_sovereign_vault_production.py`, `execute_all_global_payments_and_workflows.py`, `execute_devin_credits_payment_5000usd.py`, `execute_comprehensive_workflow_fixed.py`, `create_equity_uganda_10b_vault_escrow.py`, `fix_standard_bank_overdraft_urgent.py` + `run_targeted_corridor_activations.py` + `run_full_sovereign_bank_onboarding_all.py` (`/api/v1/credit/allocate`), `Scripts/provision_philip_smith_uganda_accounts.py` (`/api/v1/coreledger/deposit`), `Scripts/refresh_emergency_payroll_rail_recon.py` (`POST /api/v1/transfers/execute`), `deep_payment_diagnostic.py`, `debug_payload_validation.py`, `retrieve_wf_docs_PS-3A09BB69614F.py`. Likely non-money inside the same bucket: `korenet_mtls_config.py`, `korenet_infrastructure/{korenet_mtls_config,middleware/auth_middleware,docs/pdf_renderer,uetr_search}.py`, `Scripts/watch_bank_credit_advices.py`, `Scripts/run_{bic_directory_sovereign_activation,unify_topology_orchestration}.py` (provisioning/orchestration POSTs — verify), `Scripts/activate_credit_lines_kore_iolta.py`, `email_investec_1b_capitec_capiteus_release_codes.py` (release-codes email), `enhanced_logging_monitoring.py` (log shim). |
| `SERVICE-DEF.txt` | 17 | **Verify guard-in-callee.** FastAPI routers/service defs that *declare* money endpoints (`rails_router.py`, `unified_settlement_router.py`, `settlement_roots_router.py`, `bank_connector_router.py`, `vector_zulu_proxy_router.py`, `virtual_card_readiness_router.py`, `bank_documentation_router.py`, `business_suite/integration.py`, `services/{koreshadow,quantum-v13-router,omega10,omega30,external_integrations/providers/*,investec-pb,banking-portal}/*`). W14 already adjudicated `rails_router.py`/`bank_connector_router`/`settlement_roots_router` as guarded at the dispatcher layer (`rail_dispatcher.py:1017–1092`) — the other 14 need the same verify-or-wire decision; several (`quantum-v13-router/main.py` `@app.post("/api/v13/settle")`, `koreshadow/app.py` `@app.post("/api/v1/q1/settlement-batch")`, `external_integrations/providers/payment_processors.py`) look like live dispatch surfaces. |
| `READ-REPORT.txt` | 13 | Read/report POSTs (`postpaymentreport`, `transfers/track`, trace scripts, `ledger_monitor.py`, `post_settlement_monitoring.py`, `register_la_solutions_tracer.py`, `final_eth_transfer_report.py`, `get-hamilton-mt103-trace.py`, `execute_{fnb_dixon,postpayment_reports_both}.py`, `enhanced_logging_monitoring.py`, `Scripts/refresh_emergency_payroll_{rail,swift_gpi}_recon.py`). These are class-(b) neighbours — several already received W15 headers via the report-tier fix where they carried literals; the remainder assert via fetched data and should carry `truthNote` in a follow-up. |
| `TEST.txt` | 19 | Test files (`services/*/test_*.py`, `test_*.py` at root) — excluded from flagging per W12/W14 precedent (tests legitimately exercise endpoints). |

**Precise flag count for W15-VAULT-RELEASE: 93 probable live money-dispatch
files without any guard marker** (28 KORENET-DISPATCH + 13 EXTERNAL-PROVIDER +
~52 OTHER minus ~12 likely non-money entries) **+ 17 service-def files to
verify** + 3 W14-known residuals re-confirmed (`deploy_nostro_accounts_global.py`,
`global_deal_realignment.py`, `retrieve_all_accounts_vaults_bank_api_sovereign_stack.py`)
+ the W14-listed residuals that remain outside this scan's vocabulary
(`vault_sync_and_release_operations.py`, `fix_outstanding_ledger_cascading.py`,
`fix_settlement_infrastructure.py` — see W14-CLOSING-AUDIT §2c).

Full lists: `.w15tmp/flags/{KORENET-DISPATCH,EXTERNAL-PROVIDER,SERVICE-DEF,
READ-REPORT,TEST,OTHER}.txt`; per-file endpoint/write evidence:
`.w15tmp/classA_verdicts.json`.

## 5. Class (b) remainder — listed, not fixed

845 class-(b) files − 230 fixed = **615 unlabelled asserted-literal report
files remain**. They are dominated by the same `execute_*`/`generate_*`/
`kip_*`/`orchestrate_*` template families W12–W14 identified, plus
`korenet_infrastructure/` service/orchestrator modules (393 of the 738
output-context-literal files live under `korenet_infrastructure/`). The
codemod was deliberately run only on the operator-facing/report tier; the
remainder needs either (i) a second codemod pass keyed on `result["status"] =`
assignments and `print(var)` indirection the conservative gates skip, or
(ii) per-file evidence wiring where the surface CAN reach rail/ledger truth.

Known conservative remainder inside fixed files: literals in assignments
(`STATUS = "SETTLED"`), matcher tuples (`("SETTLED","COMPLETED")` comparisons —
correctly untouched), payload dicts, and `print(variable)` indirection are
intentionally not rewritten; the header marks the file but a status *variable*
fed from unverified upstream still needs source-level honesty in a later wave.

## 6. Receipts

| Artifact | Content |
|---|---|
| `.w15tmp/triage.py` / `triage.json` | full enumeration + per-file class flags |
| `.w15tmp/b_outctx.json` | 738 class-(b) files with output-context literals |
| `.w15tmp/classA_verdicts.json` + `flags/*.txt` | class-(a) evidence + bucketed flag lists |
| `.w15tmp/w15_cands.txt` | 230-file fix candidate list |
| `.w15tmp/w15_defab.py` | the codemod (adapted W14-PDF-TRUTH) |
| `.w15tmp/changed.txt` | all 230 touched paths (161 rewritten + 69 header-only) |
| `py_compile` sweep | 230/230 touched files compile, 0 failures |

No commits made. No `BeneficiaryCredit` minted anywhere. `*.py` only + this report.
