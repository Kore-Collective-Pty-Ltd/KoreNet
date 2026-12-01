# W16-CLASSA-RAILS — guard wiring for W15-UNLABELLED-TRIAGE class-(a) rails

**Wave:** 16 · **Agent:** W16-CLASSA-RAILS · **Branch:** `fix/omega-portal-img` (working tree; no commits)
**Territory:** `.w15tmp/flags/EXTERNAL-PROVIDER.txt` (12 files) + `.w15tmp/flags/KORENET-DISPATCH.txt` (28 files) = **40 flagged files**.
**Method:** canonical `_w12_*` PaymentGuard block (verbatim semantics from `vault_sync_and_release_operations.py` / `execute_34k_zar_grpc.py` / `create_abn_amro_sovereign_vault_400b_eur.py`); every live `requests.post` / `session.post` routed through `_w12_post`; subprocess money rails through `_w12_guarded_run`/`_w12_run`.

---

## Verdict up front

| Disposition | Count |
|---|---|
| **WIRED this wave** (guard block inserted + all money POSTs routed via `_w12_post`) | **36** |
| Already wired by prior wave (verified, untouched) | 2 (`execute_50k_zar_bw_maiden_grpc_fabric_final.py`, `korenet_infrastructure/bridges/life_bridge/finality_bridge.py`) |
| Partially wired by parallel session; completed this wave | 1 (`execute_sarah_payments_final.py` — `_w12_run` subprocess guard already present; its 2 remaining raw `requests.post` → `_w12_post`) |
| Verified NON-DISPATCH (no money-move POST; documented, untouched) | 2 (`Scripts/record_wise_2398890377_cancelled.py`, `external_api_adapters.py`) |

All 40 territory files `py_compile` clean (42-file sweep incl. the 2 pre-wired + 2 non-dispatch = 0 failures). No commits. No `BeneficiaryCredit` minted. All pre-existing gates (LICK, confirmation phrases, autonomy latches, mTLS) preserved — the guard only adds claim/finish around dispatch.

## Canonical block applied

Inserted verbatim (single documented deviation noted) after the last top-level import of each file:

- `try: import payment_idempotency as _w12_idem` + `Scripts/` sibling fallback
- `_w12_stable` / `_w12_parse_body` / `_w12_guard` / `_w12_pid` / `_w12_claim` / `_w12_finish`
- `_w12_post` (auth/health passthrough; claim→dispatch→finish acknowledged|rejected|indeterminate)
- `_w12_requests_post`, `_w12_guarded_run` (subprocess rail), `_w12_defabricate` + `_W12_CLAIMED`/`_W12_STRONG_CTX`/`_W12_NOTE`, `_w12_grpc_call`/`_w12_request_dict`/`_w12_grpc_outcome` (in-process gRPC rail)
- Header banner: `W16-CLASSA-RAILS`

**Deviation:** `_w12_guarded_run` carries a local `import subprocess` as its first body statement (the exemplar relied on a module-level import); every other line is verbatim exemplar text. Codemod: `.w16tmp/w16_wire.py`; results: `.w16tmp/wire_results.json`.

## EXTERNAL-PROVIDER bucket (12)

| File | Verdict | Evidence / notes |
|---|---|---|
| `execute_100k_usd_wf_ach_debit_archangel_group_boa_t0.py` | **WIRED** | 4×`requests.post`→`_w12_post` (OmniView register, quantum handshake×2, KoreNet `/transfer/ach-debit`) + `session.post`→`_w12_post(_session=session)` (GoLive orchestrator `/execute`). **`WF_ACH_API_URL`/`REGIONS_API_BASE` constants are DEAD — never referenced again; no direct WellsFargo POST exists in this file.** Dispatch is via KoreNet API + orchestrator. |
| `execute_100k_usd_wf_ach_debit_indistry_media_choice_t0.py` | **WIRED** | Same template: 4 req + 1 session post. `WF_ACH_API_URL` dead constant. |
| `execute_100k_usd_wf_ach_debit_indistry_media_usbank_t0.py` | **WIRED** | Same. |
| `execute_100m_usd_wf_mx_fedwire_indistry_media_choice_t0.py` | **WIRED** | Same template (FedWire variant). `WF_FEDWIRE_API_URL`+`RECEIVING_BANK_API_BASE` dead constants — no direct WF FedWire POST. |
| `execute_25m_usd_wf_mx_fedwire_archangel_group_boa_t0.py` | **WIRED** | Same. |
| `execute_25m_usd_wf_mx_fedwire_indistry_media_usbank_t0.py` | **WIRED** | Same. |
| `execute_30k_usd_wf_ach_debit_leslie_vierheilig_regions_t0.py` | **WIRED** | Same. |
| `execute_50k_usd_wf_ach_debit_media_law_group_iolta_t0.py` | **WIRED** | Same. |
| `execute_sarah_payments_final.py` | **WIRED (completed)** | Parallel session had already inserted the `_w12_*` block + `_w12_run` argv-aware subprocess guard covering `exec_bitcoin_cli` (`sendtoaddress`/`getbalance` via kubectl exec). This wave converted the last 2 raw `requests.post` (Wise `/v3/quotes`, KoreNet `/transfer/treasury`) → `_w12_post`. Compiles. |
| `execute_sarah_production_real.py` | **WIRED** | 3 posts → `_w12_post`: Bitcoin JSON-RPC `sendtoaddress` (`bitcoin-core.korenet.cloud:8332`), Wise `/v3/quotes`, KoreNet `/transfer/treasury`. Genuine live money rails. |
| `execute_vale_wise_transfer.py` | **WIRED** | 3 posts → `_w12_post`: Wise quote create, Wise recipient create, ULL broadcast. `WiseTransferService.execute_transfer` is local-only (no provider POST) — documented, no dead claim. |
| `external_api_adapters.py` | **NON-DISPATCH — documented, untouched** | Read-only extraction library (Wise/Stripe/FNB/Investec/… `fetch_transactions`). Sole POST is Investec OAuth `…/oauth2/token` — auth passthrough class; no money-move endpoint is ever POSTed. Inserting a 400-line guard block into a shared library for a token call would be wrong. |
| `Scripts/record_wise_2398890377_cancelled.py` | **NON-DISPATCH — documented, untouched** | Evidence-only ledger-event recorder. Wise call is a **GET** (`urllib` `Request` with no body → GET). DB insert is gated by `--confirm` phrase + `require_autonomy` latch + idempotent `LedgerEventId`. No money movement. |

## KORENET-DISPATCH bucket (28)

| File | Verdict | Evidence / notes |
|---|---|---|
| `configure_vault_primary_funding_source.py` | **WIRED** | POST `/api/v1/transfer/execute` → `_w12_post`. `import grpc`/`subprocess` uses are `az keyvault` secret reads (non-money, unguarded — correct). |
| `debug_payload_validation.py` | **WIRED** | 3 posts → `_w12_post`: `/api/KoreNow/process-payment` (×2 payload variants) + loop covering `/api/transfer/nostro-transfer`, `/api/transfer/vault-to-vault`. R1M ZAR payloads — genuine dispatch. |
| `deep_payment_diagnostic.py` | **WIRED** | `_push_to_outbound_queue` POST `/v1/settlement/replay` → `_w12_post`. GETs (health/connectors) untouched. |
| `email_investec_1b_capitec_capiteus_release_codes.py` | **WIRED** | 5 posts → `_w12_post`: MS Graph token (passthrough `/token`), Graph `sendMail`, ServiceBus REST publish, KoreNet event proxy ×2-loop, Investec auth (passthrough `/auth`,`/token`). Release-code retrievals are GETs — no money POST exists, but all state-changing POSTs now dedupe-guarded. |
| `execute-1m-usdt-transfer.py` | **WIRED** | POST `/api/vault/{id}/transfer-usdt` → `_w12_post`. |
| `execute-bryan-transfers.py` | **WIRED** | Inner `_post` funnel `requests.post` → `_w12_post`; covers USDT/ERC20 transfer + ~30 post-payment/GFO orchestration POSTs (`settlement/execute`, `vault/force-release`, `credit/force-credit`, `escrow/force-release`…). Distinct endpoints/bodies → distinct payment_ids. |
| `execute-capitec-r1000-payment.py` | **WIRED** | 2 posts → `_w12_post` (`/test-capitec-transfer` + fallback). |
| `execute-hamilton-150m-eur-payment.py` | **WIRED** | POST `/test-vault-transfer` (150M EUR) → `_w12_post`. |
| `execute-production-transfers.py` | **WIRED** | Same funnel as bryan-transfers. |
| `execute_1b_zar_dixon_payment_webhook.py` | **WIRED** | POST `/webhook/payment-processed` (1B ZAR) → `_w12_post`. |
| `execute_234m_usd_khadija_perfume_treasury.py` | **WIRED** | POST `settlement.korenet.cloud/api/v1/settlement/credit-to-beneficiary-ledger` ($234M) → `_w12_post`. |
| `execute_50k_zar_bw_maiden_grpc_fabric_final.py` | **ALREADY WIRED (W15-GRPC-DIRECT) — verified, untouched** | Full `_w12_*` + `_w12_grpc_call` block present; gRPC stub call and HTTP fallback both claimed/finished. Compiles. |
| `execute_5b_eur_vale_settlement_final.py` | **WIRED** | 2 posts → `_w12_post`: `/api/vault/transfer` + IP fallback `:8081` (distinct endpoints → distinct payment_ids; fallback semantics preserved). |
| `execute_all_six_mtls.py` | **WIRED** | POST `/vault-to-vault` in per-transfer loop → `_w12_post`; 6 distinct payloads → distinct ids. |
| `execute_all_six_with_standard_lick.py` | **WIRED** | Same. |
| `execute_capitec_50k_zar_payment.py` | **WIRED** | POST `/test-capitec-transfer` → `_w12_post`. |
| `execute_comprehensive_release_workflow_4b_multi_beneficiary.py` | **WIRED** | 5 posts → `_w12_post`: `release-funds`, `dissolve-pairings`, `master-sync`, `ull/broadcast`, `pairings/reinstate`. Per-vault loop safe (vault_id in URL → distinct pid). |
| `execute_comprehensive_release_workflow_truist_harness_growth.py` | **WIRED** | Same 5-endpoint template. |
| `execute_fnb_689333_production_lick.py` | **WIRED** | 4-endpoint fallback loop (`vault-to-bank`, `transfer/execute`, …) → `_w12_post`. `import requests` is function-local; `_w12_post` self-imports requests — unaffected. |
| `execute_global_comprehensive_release_workflow.py` | **WIRED** | Single funnel `execute_api_call_with_lick` `requests.post` → `_w12_post`; covers `/api/v1/settlement/process`, `/auto-mark-final` and all phased calls. `subprocess.run` is a `--list-only` gRPC **read** (resync fetch) — correctly left unguarded. `import grpc` unused for dispatch. |
| `execute_joubert_bfj_maiden_vault_card_operations.py` | **WIRED** | 4-endpoint fallback loop (`fabric/execute`, `vault/operation`, `transfer/execute`, `admin/vaults/execute`) → `_w12_post`; card loading/pairing payloads. `import grpc` unused; `az keyvault` subprocess non-money. |
| `execute_payment_internal_service.py` | **WIRED** | Module-level dispatch: 3 posts → `_w12_post` (`vault-to-account`, `fnb-from-vault`, `nostro-transfer`). Block inserted after imports, before top-level dispatch. `subprocess.Popen` is kubectl port-forward infra — non-money. |
| `execute_sarah_payments_universal_lick.py` | **WIRED** | 3 multi-endpoint fallback loops (BTC/Wise/treasury ×4 endpoints each) → `_w12_post`. Internal cluster URL included. |
| `execute_spectrocoin_with_fresh_jwt.py` | **WIRED** | 6-endpoint crypto-transfer fallback loop → `_w12_post`. |
| `generate_bank_issued_raw_text_docs_hsbc_hk_investec.py` | **WIRED** | `api_call` funnel `requests.post` → `_w12_post`; covers SWIFT regenerate/transmit, `settlement/issue-mt910`, GPI track, OB sync. LICK-auth endpoint passes through (`/authenticate` matches `/auth`). |
| `integrate_capitec_vault_1560706447_complete.py` | **WIRED** | 3×`self.session.post` → `_w12_post(_session=self.session)`: vault create-institutional, reconciliation register-vault, **`execute_payment` → `/api/Transfer/{wise-gbp,fnb-from-vault,absa-from-vault,capitec-from-vault,nostro-transfer}`** (the money leg, R247m+5m GBP loop). |
| `korenet_infrastructure/bridges/life_bridge/finality_bridge.py` | **ALREADY WIRED (W15-VAULT-RELEASE) — verified, untouched** | `_call()` claims via `korenet_infrastructure.payment.idempotency` → `PaymentGuard` before every POST (`/api/payment/initiate`, `instruction-accepted`, `interbank-settled`); guard-unavailable fails closed. GETs unguarded by design. |
| `submit_iso20022_production.py` | **WIRED** | pain.001 POST `/api/payments/inbound/iso20022` (mTLS+HMAC, €1.7T default payload) → `_w12_post`. Retry-loop note: a 5xx/transport failure finishes INDETERMINATE; the script's own retry then hits `IndeterminateSubmission` (RuntimeError, not `RequestException`) → fails closed rather than auto-resubmitting — intended W12 semantics. |

## Edge cases & receipts

- **Dead external constants:** all 8 WF scripts define `WF_ACH_API_URL`/`WF_FEDWIRE_API_URL`/`RECEIVING_BANK_API_BASE`/`REGIONS_API_BASE` but **never call them** — the "direct WellsFargo rail" is aspirational config; real dispatch is KoreNet API + GoLive orchestrator. Now guarded regardless.
- **Fallback loops:** multi-endpoint scripts (sarah_universal, spectrocoin, fnb_689333, joubert, capitec-r1000, 5b_eur, debug_payload) try endpoints in order at one call site — distinct URLs ⇒ distinct payment_ids ⇒ fallback preserved; exact (url, site, stable-body) retries dedupe.
- **Volatile stripping:** per-run `uetr`/`kore_id`/`idempotency-key`/timestamps/uuids/nonces/LICK sigs are stripped from the instruction digest; `operation_id`/`syncRound`/amount/account fields are NOT volatile ⇒ distinct economic instructions get distinct ids. Loop posts with identical bodies at one site dedupe (intended).
- **Line endings:** 6 CRLF files (`configure_vault_primary_funding_source`, `debug_payload_validation`, `execute-1m-usdt-transfer`, `execute-capitec-r1000-payment`, `execute_capitec_50k_zar_payment`, `submit_iso20022_production`) restored to CRLF post-write — diffs are clean ~405-line inserts, no whole-file rewrites.
- **Receipts:** `.w16tmp/w16_wire.py` (codemod), `.w16tmp/wire_results.json` (per-file verdicts); `py_compile` sweep: **42/42 OK, 0 failures**.
- **Not done / for parent:** OTHER.txt (~52 files) + SERVICE-DEF.txt (17) remain for the routers/mixed agent per wave split. `execute_sarah_payments_final.py` was concurrently modified by another session — my edit is additive (2 call-site renames) on top of their block.
