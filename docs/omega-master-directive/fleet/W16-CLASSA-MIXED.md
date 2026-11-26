# W16-CLASSA-MIXED — PaymentGuard wiring report

**Agent:** W16-CLASSA-MIXED (Class-A mixed territory: SERVICE-DEF routers + OTHER/mixed files)
**Branch:** `fix/omega-portal-img` (no commits)
**Scope source:** `.w15tmp/flags/SERVICE-DEF.txt` (17 files), `.w15tmp/flags/OTHER.txt` (52 files), verdicts from `.w15tmp/classA_verdicts.json`
**Sibling boundary:** W16-CLASSA-RAILS territory (EXTERNAL-PROVIDER + KORENET-DISPATCH) untouched. `execute_sarah_payments_final.py` was completed by W16-RAILS.
**Constraint honoured:** `*.py` files + this report only; no BeneficiaryCredit minted; all existing gates (LICK/PNR/SENTINEL/arming/killswitch) preserved.

## Canonical pattern applied

Every live money-dispatch site now performs **claim → dispatch → finish**
around the shared durable `PaymentGuard`
(`services/shared/payment_idempotency.py`, reached in-package via
`korenet_infrastructure.payment.idempotency`, or via the
`Scripts/payment_idempotency.py` shim for Scripts-layer executors):

- `payment_id` = stable **economic obligation identity** (never timestamps,
  UUIDs, correlation ids, or run ids).
- `instruction` = full economic content; any mutation raises
  `PaymentConflict` → fail-closed, never a second payment.
- Outcomes: 2xx/3xx → `acknowledged`; explicit 4xx → `rejected` (safe
  retry); 5xx/transport/ambiguous → `indeterminate` (never auto-resubmit).
- Guard unavailable / duplicate / indeterminate prior claim → **dispatch
  refused**. An unguarded money leg is never sent.

## A. WIRED — batch codemod (`.w16tmp/w16_wire_mixed.py`, results `.w16tmp/wire_mixed_results.json`)

37 files rewritten: `requests.post` → `_w12_post`, `session.post` →
`_w12_post(_session=...)`, canonical `_w12_*` block inserted after the last
import. All 37 pass `py_compile`.

| File | Posts wired |
|---|---|
| `Scripts/activate_credit_lines_kore_iolta.py` | 2 |
| `Scripts/fix_standard_bank_overdraft_urgent.py` | 2 |
| `Scripts/provision_philip_smith_uganda_accounts.py` | 2* |
| `Scripts/run_bic_directory_sovereign_activation.py` | 1 |
| `Scripts/run_full_sovereign_bank_onboarding_all.py` | 2 |
| `Scripts/run_targeted_corridor_activations.py` | 2 |
| `Scripts/run_unify_topology_orchestration.py` | 1 |
| `create_equity_uganda_10b_vault_escrow.py` | 6 (session) |
| `execute_100eur_currency_cloud_production.py` | 3 |
| `execute_100eur_currency_cloud_transfer.py` | 3 |
| `execute_100k_zar_investec_treasury_to_capitec_business_rtc.py` | 1 |
| `execute_150btc_flashloan_ovex_operation.py` | 4 |
| `execute_156btc_flashloan_ovex_buy_withdraw_and_settle.py` | 1 |
| `execute_20b_fund_release_server_side.py` | 1 (+ dead PUT branch, see D) |
| `execute_3_transfers_with_LICK_auth.py` | 1 |
| `execute_3_transfers_with_internal_call.py` | 1 |
| `execute_50k_usd_wf_ach_debit_media_law_group_iolta_t0_production.py` | 9 |
| `execute_5b_dtc_jpmorgan_hamilton_reserve_comprehensive_release.py` | 12 |
| `execute_all_global_payments_and_workflows.py` | 1 (+ dead PUT/`requests.request`, see D) |
| `execute_comprehensive_eth_transfer.py` | 1 |
| `execute_comprehensive_vault_release_all_types.py` | 1 (+ dead PUT, see D) |
| `execute_comprehensive_workflow_fixed.py` | 1 |
| `execute_devin_credits_payment_5000usd.py` | 4 |
| `execute_direct_api_calls.py` | 1 |
| `execute_entry_to_entry_reset.py` | 5 |
| `execute_gfo_sovereign_full_sequence.py` | 1 |
| `execute_global_post_transfer_all_variants.py` | 1 |
| `execute_global_release_with_ledger_repair.py` | 1 (+ dead PUT, see D) |
| `execute_ibutho_500b_kip_resync_gfo36_post_completion.py` | 1 |
| `execute_nbb_50b_eur_sovereign_vault_production.py` | 1 |
| `execute_production_transfers_with_superadmin_lick.py` | 1 |
| `execute_production_usdt_trc20.py` | 1 |
| `execute_real_escrow_settlement_2b_usd.py` | 1 |
| `execute_release_workflow_for_transfer.py` | 1 |
| `execute_sohar_50btc_transfer_production.py` | 1 (+ dead PUT, see D) |
| `execute_spectrocoin_final_with_latest_token.py` | 1 |
| `execute_szl_eswatini_payments.py` | 1 |

\* `provision_philip_smith_uganda_accounts.py`: the money leg
(`POST /api/v1/coreledger/deposit`) is guarded; the read-only OpenBanking
`accounts/lookup` POST was **deliberately reverted** to raw `requests.post`
(line ~714) — a durable duplicate claim would permanently refuse legitimate
repeated lookups.

CRLF endings restored on 4 files post-write:
`fix_standard_bank_overdraft_urgent.py`, `run_bic_directory_sovereign_activation.py`,
`run_full_sovereign_bank_onboarding_all.py`, `run_targeted_corridor_activations.py`.

## B. WIRED — manual guard blocks (non-`requests` transports)

| File | Leg(s) guarded | Mechanism |
|---|---|---|
| `services/banking-portal/quest_upgrade.py` | `POST kore-bridge /settle` (`quest_settle`) | `_guarded_settle_post` claim→`integration.post`→finish; mirrors sibling `escrow_smartcontract.py` (W15-VAULT-RELEASE). Sanctions screen + quantum handshake stay unguarded (non-money). `py_compile` OK. |
| `services/external_integrations/providers/card_networks.py` | Visa Direct `pushfundstransactions`, Mastercard Send `transfers/payment`, UnionPay `backTransReq.do` | `_GuardedAiohttpPost` async-CM wrapper: claim in `__aenter__`, outcome from response status in `__aexit__`; leg id = `CARDPAY:{net}:{sha256(economic fields)}` excluding timestamped refs. Guard refusal raises → caught by existing `except` → `{"success": False}` (fail-closed). Health/balance GETs unguarded. `py_compile` OK. |
| `services/investec-pb/investec_client.py` | `pay_multiple`, `transfer_multiple` (the only writes; `_post` backs both) | Claim→`httpx` POST→finish inside `_post`; leg id = `INVESTEC:{account}:{endpoint}:{beneficiary+amount digest}` (references excluded so a reference-mutated retry hits PaymentConflict). Guard unavailable/duplicate → `InvestecError` 503/409, never dispatched. Reads (`_get`) + OAuth token fetch unguarded. `py_compile` OK. |
| `korenet_infrastructure/api/business_suite/integration.py` | `fastpass_submit` → `POST /api/v1/settlements/submit` | Claim→`urllib` POST→finish; leg id `FASTPASS-SETTLE:{settlement_id|uetr|reference|econ digest}`. HTTPError classified by status; transport failure → indeterminate. `eternal_gateway_authorized` + health probes (GET) unguarded. `py_compile` OK. |
| `korenet_infrastructure/banking_rails/absa_connector.py` | `initiate_payment` → `POST {base}/transfers` | `_guarded_payment_post` wraps `_http_post`: leg `RAILPAY:ABSA:{request.payment_id}`, instruction = full payload. Refusal → honest `ok=False`/`IDEMPOTENT_*` result (PaymentResponse FAILED, no dispatch). `_http_post_form` (OAuth token, beneficiary validation) non-money, unguarded. `py_compile` OK. |
| `korenet_infrastructure/banking_rails/zig_rail_connector.py` | `initiate_payment` → `POST {base}/transfers/initiate` | Identical `_guarded_payment_post` pattern, leg `RAILPAY:ZIG:{request.payment_id}`. `py_compile` OK. |
| `korenet_infrastructure/sovereign/emergency_payroll_waypoints.py` | PASA node-desk submit, `/api/v1/rails/rtgs`, `/api/Transfer/iban-transfer` | `_guarded_leg_post` wraps `_http_post`; legs `EPR-PASA:{messageId}`, `EPR-RTGS:{reference}:{destAccount}`, `EPR-IBANAMD:{Reference}:{BeneficiaryIban}`. Verify/message-gen/reconcile steps (vault-pairing, ack-chain, mt199, pacs008 generate, kip reconcile, korechain anchor) non-money, unguarded. `py_compile` OK. |

## C. DOCUMENT-ONLY verdicts (analyzed, no money dispatch — no change)

**SERVICE-DEF routers (`korenet_infrastructure/api/`):**

| File | Verdict |
|---|---|
| `rails_router.py` | Delegates to guarded `RailDispatcher.dispatch_payment` / `proxy_to_korenet_api` — callee-guarded. |
| `bank_connector_router.py` | Document-generation endpoints only (GET/POST generate docs) — non-money. |
| `bank_documentation_router.py` | Doc-generation service calls — non-money. |
| `unified_settlement_router.py` | `POST /submit` + `/coreledger-sync` dispatch through engine carrying its own `IdempotencyStore` + actor live-fire gating — callee-guarded. |
| `settlement_roots_router.py` | Fail-closed engine (`BANK_GATEWAY_MISSING`, no gateways wired) — nothing to guard. |
| `vector_zulu_proxy_router.py` | Transparent proxy → `proxy_to_korenet_api` — callee-guarded. |
| `virtual_card_readiness_router.py` | Read-only verification — non-money. |

**SERVICE-DEF services/*:**

| File | Verdict |
|---|---|
| `services/banking-portal/escrow_smartcontract.py` | **Already guarded** (W15-VAULT-RELEASE `_guarded_integration_post`, verified). |
| `services/external_integrations/providers/payment_processors.py` | **Already guarded** (W15-VAULT-RELEASE `_GuardedAiohttpPost` on all processor POSTs; verified — only GETs remain raw). |
| `services/koreshadow/app.py` | Read-only shadow analytics — non-money. |
| `services/omega10/settlement-intelligence/app.py` | Read-only intelligence; docstring: "never executes settlement state changes". |
| `services/omega30/settlement-risk-intelligence/setrisk/app.py` | SHADOW-MODE read-only propose-only. |
| `services/quantum-v13-router/main.py` | Settlement **simulator** (`settlementEvidence: NONE_SIMULATED`); `engine.settle` is simulated, already idempotent on payload — not a live money rail. |

**OTHER korenet_infrastructure internals + misc:**

| File | Verdict |
|---|---|
| `korenet_infrastructure/sovereign/gba_orchestrator.py` | `_http_post` serves rail **probe** (health), corridor health, and `bank/wire` correspondent **wiring** (no amount/account — recurring infra action inside perpetual `orchestrate()` loop). Not a funds leg; durable claiming would break legitimate repeat runs. Non-money. |
| `korenet_infrastructure/uetr_search.py` | httpx → event-bus publish + search GETs — non-money. |
| `korenet_infrastructure/services/fnb_bank_evidence_client.py` | All POSTs are evidence/document RPCs (`/bank-documentation/*`, `/payments/v1/{uetr}/proof-of-payment|deposit-slip|wire-confirmation`) — retrieval, non-money. |
| `korenet_infrastructure/middleware/auth_middleware.py` | Route decorators/dependency injection only — no dispatch. |
| `korenet_infrastructure/docs/pdf_renderer.py` | No HTTP at all — document rendering. |
| `korenet_mtls_config.py`, `korenet_infrastructure/korenet_mtls_config.py` | mTLS cert manager; `session.post` appears only in docstring usage example; subprocess = cert probe — infra, non-money. |
| `Scripts/watch_bank_credit_advices.py` | Graph mail polling + Wise **GET** status — read-only. |
| `retrieve_wf_docs_PS-3A09BB69614F.py` | GET-only document retrieval — non-money. |

**Already wired before this wave (verified, skipped):**
`deploy_nostro_accounts_global.py`, `global_deal_realignment.py`,
`retrieve_all_accounts_vaults_bank_api_sovereign_stack.py` (all carry the
`_w12_*` block, 6 markers each).

## D. Dead/non-money leftovers (inspected, intentionally unguarded)

- `requests.put` / `requests.request` remnants in
  `execute_20b_fund_release_server_side.py`,
  `execute_all_global_payments_and_workflows.py`,
  `execute_comprehensive_vault_release_all_types.py`,
  `execute_global_release_with_ledger_repair.py`,
  `execute_sohar_50btc_transfer_production.py` — dead branches (PUT paths
  never reached; `requests.request` only a fallback after guarded POST).
- Subprocess calls in wired scripts are infra only (az login, Key Vault
  cert download, openssl, kubectl port-forward, powershell deploy) — no
  money semantics; codemod correctly did not touch them.

## E. Receipts

- `py_compile`: **all 37 batch-wired files + 7 manually wired files = 44/44 OK**
  (batch sweep `.w16tmp/wire_mixed_results.json` re-verified post-edits).
- Residual raw-post sweep over every touched file: only intentional
  read-only lookup (`provision_philip_smith` openbanking), in-helper
  transport internals behind `_guarded_payment_post`, and a docstring.
- No commits made. No files outside `*.py` + this report touched.
- Sibling W16-RAILS files untouched (`execute_sarah_payments_final.py`
  already carried 128 guard markers from their pass).
