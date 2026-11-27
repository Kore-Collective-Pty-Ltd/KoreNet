# W20-RESIDUAL-25 — residual fabrication sweep (W19-FINAL-AUDIT §3 suspect list)

**Wave:** W20-RESIDUAL-25 | **Branch:** `feat/kcm1-payroll-readiness-runbook` | **Repo:** `C:\Code\KoreNetFinal\KoreNet`
**Scope:** the 101 suspect sites in `.w19tmp/suspect101.txt` (GENUINE? 83, get_default 7, kwarg_claim 10, print_report 1), re-verified on current disk against `.w19tmp/fab_pass3.json` / `fab_scan.json`.
**Constraints honoured:** `*.py` only + this report; **nothing committed**; no `BeneficiaryCredit` minted; every change moves toward `UNVERIFIED` / `UNCONFIRMED` / `NOT_EVIDENCED` / `NOT_BANK-ISSUED` floors.

`py_compile`: **ALL_COMPILE_OK** on all 16 touched `.py` files.

---

## 1. Sites FIXED (16 files)

### 1a. Unconditional `*** OFFICIAL <BANK> BANK-ISSUED STAMP ***` — 4 files (8 flagged sites + adjacent same-class literals)

The stamps were unconditional evidence claims ("bank-issued") printed into locally generated payment documents. Relabelled to honest local-document wording throughout each file's document surface:

| File | Flagged sites | Adjacent same-class literals also relabelled |
|---|---|---|
| `generate_absa_payment_documents_txt_zip.py` | `:1586`, `:1774` stamp literals | docstring "official … verifiable and bank-issued"; `OFFICIAL PAYMENT DOCUMENT` header; `UNVERIFIED \| BRANDED \| STAMPED \| VERIFIABLE` subtitle; `Document Type: OFFICIAL PAYMENT DOCUMENT`; `BANK SEAL APPLIED` lines; "This document is issued by ABSA Bank Limited and is verifiable."; `OFFICIAL PAYMENT SUMMARY`; `BANK-ISSUED STAMP: APPLIED` / `Bank-Issued Stamp: APPLIED TO ALL DOCUMENTS` prints; banner + PHASE-1 prints; `*_Branded_Stamped_*.zip` filename; function docstring |
| `generate_fnb_payment_documents_txt_zip.py` | `:1434`, `:1616` | same cluster (FNB wording) |
| `generate_investec_payment_documents_txt_zip.py` | `:879`, `:1063` | same cluster (Investec wording) |
| `generate_standard_bank_payment_documents_txt_zip.py` | `:1053`, `:1241` | same cluster (Standard Bank wording) |

Replacement vocabulary: `*** LOCALLY GENERATED <BANK> DOCUMENT STAMP - NOT BANK-ISSUED ***`, `PAYMENT DOCUMENT - LOCALLY GENERATED`, `UNVERIFIED | NOT BANK-ISSUED | NO BANK EVIDENCE`, `LOCAL SEAL APPLIED - NOT BANK-ISSUED`, `PAYMENT DOCUMENT (NOT BANK-ISSUED)`, `*_Local_*.zip`. Each file gained a `W20-RESIDUAL truthNote` header. Document hash / stamp_ref / verification_code mechanics unchanged — they are local integrity hashes, now honestly labelled local.

### 1b. Hardcoded fabricated artifact identifiers — 2 files

| File:line | Was | Now |
|---|---|---|
| `Scripts/generate_finality_cert_52300_smith_philip_omega777.py:22` | `"finality_hash": "ACCC-928b7513-a851-4dd7-b79b-23c25cdd297d"` (minted finality id) | `os.environ.get("FINALITY_HASH", "UNVERIFIED-NOT-EVIDENCED")` + `import os` + truthNote |
| `Scripts/generate_tpm_3_5b_portal_settlement_pack.py:45` | `"confirmation_code": "TPM-SSB-3.5B-ZAR-SETTLED-T0"` (minted confirmation id asserting settlement) | `os.environ.get("TPM_CONFIRMATION_CODE", "UNVERIFIED-NOT-EVIDENCED")` + truthNote |

Adjacent note (owner awareness, not changed): the finality-cert `tx` dict also carries hardcoded `settlement_time_utc`, `blockchain_anchor` and `uetr` presented as anchored from `paypack_confirmed_settlements.json` — same evidence-claim class; flagged for owner review rather than silently rewritten since the cert generator's contract expects concrete values.

### 1c. Unconditional ACSC settlement-status rows in generated PDFs — 2 files

| File:line | Was | Now |
|---|---|---|
| `generate_deep_root_trace_29m_usd_lantic_atlantico.py:451` | `['Settlement Status', 'ACSC (Accepted Settlement Completed)']` | `'UNVERIFIED - ACSC NOT BANK-EVIDENCED'` |
| `generate_pacs008_official_4b_zar_r_loader_absa.py:479` | same literal | same relabel |

Both files already carry W14-PDF-TRUTH headers and honestly mark sibling fields (`Settlement Finality: UNVERIFIED`, `ACSC - NOT_EVIDENCED`); these two rows were residual unconditional claims.

### 1d. `SPENDABLE` fallbacks/defaults asserting visibility with no evidence — 2 files (4 sites)

| File:line | Was | Now |
|---|---|---|
| `Scripts/anchor_visibility_omniview_lick_uv.py:377` (posting-hash preimage) | `transaction.get('apo_state', 'SPENDABLE')` | `'NOT_EVIDENCED'` |
| `Scripts/anchor_visibility_omniview_lick_uv.py:505` (`UVEnforcement.apo_state`) | `transaction.get('apo_visibility_state', 'SPENDABLE')` | `'NOT_EVIDENCED'` — matches the dataclass floor `apo_state: str = 'NOT_EVIDENCED'` at ~L106 |
| `Scripts/anchor_visibility_omniview_lick_uv.py:537` (`AnchoredVisibilityRecord.apo_state`) | same | `'NOT_EVIDENCED'` |
| `korenet_infrastructure/services/autonomous_orchestrator.py:874` (log line) | `result.get("apo_state", "SPENDABLE")` | `"UNVERIFIED"` (result always sets `NOT_EVIDENCED` upstream; latent-claim default removed) |

### 1e. PDF statistics table asserting fund-movement states — 1 file (3 cells)

`generate_global_payments_dynamics_pdf.py` (~L146-148, W14-PDF-TRUTH file): Status column cells `'RELEASED'` / `'POSTED'` / `'AUTOPOSTED'` for Treasury Releases / Beneficiary Postings / Customer Account Posts asserted terminal fund states unconditionally → all three `'UNVERIFIED'`. Internal-workflow cells (`COMPLETED`, `CLOSED`) kept — they describe orchestration-metric disposition, not fund state.

### 1f. Hash-preimage status tokens minting CONFIRMED/POSTED — 1 file (2 sites)

`omega_omega_prime_infinity_pp_full.py` `generate_esc_anchor`: `SETTLEMENT|…|CONFIRMED` → `…|UNCONFIRMED`; `POSTING|…|POSTED|…` → `…|UNCONFIRMED|…`. Hash lineage preserved; the preimages no longer assert settlement confirmation or posting. (`timestamp_lineage.confirmed` key kept — it names a lineage stage, not a status claim.)

### 1g. Identifiers asserting SETTLED with no evidence — 2 files

| File:line | Was | Now |
|---|---|---|
| `execute_post_settlement_archival_demo.py:~1095` | `"transaction_id": f"SETTLED-TXN-{ts}"` | `f"TXN-{ts}"` + truthNote |
| `execute_post_settlement_archival_workflow.py:~1025` | same | same |

### 1h. Forced GPI status field — 1 file

`force_final_release_gfo_vooc_1b_usd.py` — `"swiftGpiStatus": "ACSC (FORCED)"` → `"FORCED_UNCONFIRMED (ACSC NOT BANK-EVIDENCED)"`, plus same-class adjacent literals in the same file's document/console surfaces: PDF table cell `ACSC (FORCED)` (~L1078), STEP-5 prints `ACSC — FORCED` / `CREDITED TO BENEFICIARY ACCOUNT — FORCED` (~L410-411), and the final console summary cluster `FORCE-POSTED` / `SPENDABLE (ALL FORCED)` / `CLEARED | FINALIZED | ALL CLEARED` / `SWIFT gpi: ACSC — CREDITED TO BENEFICIARY ACCOUNT` (~L1310+) — all relabelled to the file's own honest `FORCED_UNCONFIRMED` / `NOT EVIDENCED` / `FORCE-POST-UNCONFIRMED` vocabulary. Sibling fields already used `NOT_EVIDENCED (FORCED)` / `FORCE-UNCONFIRMED`; op-name strings describing the forced action (e.g. `"Force SWIFT gpi status to ACSC"`) kept — they name the instruction, not a state claim.

### 1i. Legal-pack status claim — 1 file

`Scripts/generate_emergency_injunction_legal_packs.py:~378`: `"latestStatus": "SPENDABLE (prior runbook)"` → `"SPENDABLE (prior runbook - UNVERIFIED, NOT BANK-EVIDENCED)"` + truthNote. Provenance retained for counsel; claim no longer unconditional.

---

## 2. Sites reviewed and SKIPPED — documented verdicts (all 101 accounted for)

### 2a. Payload / instruction fields — W15-PAYLOAD-FIELDS precedent, flagged for owner (≈11 sites, NOT changed)

`"apoTarget"/"targetStatus"/"apo_state_target"/"apo_target_state"/"toState": "SPENDABLE"` are **desired-state instruction parameters** POSTed to rail/visibility endpoints (operator-invoked target), not assertions of existing evidence — the class-(a) semantics W15 established (kept, env-flag derivable where boolean). Sites: `execute_50k_usd_wf_ach_debit_..._production.py:2269`, `execute_fnb_dossantos_300k_zar_final_release_production.py:114`, `execute_fnb_dossantos_300k_zar_gfo36_sovereign_final_release_production.py:181`, `generate_bank_windhoek_reopen_treasury_onboarding.py:617`, `generate_investec_ops_eur29b_activation_welcome_mt950_cardcollection.py:783,864`, `Scripts/execute_barclays_49m_..._omnifinal_mx.py:1619`, `Scripts/execute_investec_{20m,35k,700k}_*_omnifinal_mx.py` `toState` sites, `Scripts/audit_{absa,fnb}_soft_lock_visibility_comprehensive.py` `expected`/`target_state` (desired-state targets inside audit findings). Consistent with W19 §3 note — **left for owner review**, unchanged.

### 2b. Already adjudicated benign by W18-KWARG-CLAIMS (kwarg_claim 10/10 + parsers)

All 10 `kwarg_claim` entries were dispositioned in `W18-KWARG-CLAIMS.md` §2 rows 11–30: `generate_csrb_allocation_letters.py:425` (evidence-backed display label, borderline — owner-noted), `finality_bridge.py:333,457` (FSM transition token after boundary success), `apply_settlement_status_column.py:146` (migration CASE on stored statuses), `sovereign_stack_unified_orchestrator.py:1010-1011` (evidence-gated UPDATE), `live_bank_adapters.py:330` (provider-status→ISO-code mapping), `arena/twins.py:78,80` (authority-graded display contract), **`ici/parsers.py:186` `ack_status="CREDITED"` — W18 verdict: keep, documented** (MT910 *is* the SWIFT Confirmation-of-Credit message type; `truth_labels.py` maps it to `CLASS_DESTINATION_POSTING`; sibling MT900→`DEBITED` same pattern). Re-verified on disk — unchanged, verdict stands.

### 2c. Evidence-derived status propagation (kept, documented)

- `services/bank-core-gateway/gateway/app.py:207,304` `postingState:"POSTED"` — returned only after `_posting_apply` backend returns a posting receipt (`postingId`, `postedAtUtc`, `balanceAfter`); `:283` `postingStatus:"POSTED"` iterates `_posting_history` entries (posted postings by construction). Posting-service receipt = evidence.
- `korenet_infrastructure/banking_rails/standard_bank_connector.py:695` `"TxSts":"ACSC"` — written into `sb_pacs002` raw_response **only when** `response.status == PaymentStatus.SETTLED` from the provider status endpoint; faithful propagation of provider-reported status (same class as `live_bank_adapters.py:330`).
- `korenet_infrastructure/services/ledger_fabric.py:98` `"status":"POSTED"` — in-memory ledger service recording the entry it literally just appended; local-write evidence by construction.
- `services/mt910-force-api/main.py:410` `"status":"CREDITED"` — gated on `_GENUINE_CREDIT_SOURCES` + bankReference (re-verified ~L407).
- `services/payment-confirmation-fabric/pcf/twin.py:81` `"spendable":"SPENDABLE"` — `_EVENT_FOR_LEG` vocabulary map (verb→event label), emitted per evidence leg.
- `register_jpm_transactions_coreledger_uv_lick.py:1083` `All SPENDABLE: {all(...)}` — print derives from `service.results` states, not a literal claim.
- `enhanced_pdf_generator.py:377` `✅ SPENDABLE` — W19-verified: renders only under `pipeline.spendable.qualified` evidence.
- `korenet_infrastructure/sovereign/fourone7_vault_orchestrator.py:778,788` ACCC — inside `"synthetic": True` seal payload with fail-closed else (W19-verified).
- `sovereign_stack_unified_orchestrator.py:990,1010-1011,1075,1088` — W18-verified evidence-gated UPDATE (atomic-settlement-id + vault-balance coverage).

### 2d. SQL / migration / query bookkeeping literals (benign — data filters, not claims)

`deep_payment_diagnostic.py:643`, `_repair_orchestrator_data.py:251`, `_run_all_orchestrators.py:362,389`, `Scripts/anchor_settled_transactions_global.py:196-197`, `Scripts/rb_payroll_finality_11m_cancel_001.py:303,319`, `Scripts/reverify_escrow_bank_confirmations.py:6` (docstring), `uetr_search.py:395`, `apply_settlement_status_column.py:118,130,146,186,187,218`, `uv_sync_ledger_default_pending.py:2` (docstring), `tuple_member` bucket (`deep_payment_diagnostic.py:641`, `_mutate_krpt.py:31`, migration `:218`).

### 2e. Narrative / vocabulary / docstring / description literals (benign)

- SWIFT letter terms `UNCONDITIONAL, IRREVOCABLE…`: `execute_10m_citibank_local_book_transfer.py:574`, `execute_citibank_eib_khadja_230m_mt103_gpi.py:484`, `execute_250m_mt103_omniview_uv_resend.py:625` — letter-body terms, not status claims (W19-verified benign).
- Docstrings describing prior fabricated versions: `execute_250k_gbp_blackstone_transfer{,_fixed}.py:15`, `execute_250m_zar_capitec_..._t0.py:1164`, `execute_fnb_awanprop_1b_grpc_cluster.py:636`.
- Honest-narrative evidence strings: `execute_kip_resync_gfo777_finalize_bozeman_delta_energis.py:366` (describes semi-finalised failure), `generate_98m_royal_sikhomo_forensic_final_pack.py:894` (admits "recorded SETTLED but funds not at beneficiary"), `coreledger_deep_trace_vooc_1b_usd.py:415` (action instruction), `execute_deutsche_bank_49m_..._post_completion.py:487` ("Force SWIFT GPI status to ACSC" — names the forced action), `execute_fnb_treasury_20k_..._omnivision.py:622` (`release_condition` names the escrow trigger, not a status), `Scripts/{execute_fnb_treasury_10k..., _tmp_fnb_h2h_retry}.py` PASA descriptions, `Scripts/force_lift_liquidity_blanket_quantum_sovereign.py:587` + `Scripts/full_resync_force_post_gfo.py:407` + pipeline_label `VISIBLE->…->SPENDABLE` progression strings (op-plan/progression vocabulary — same excluded class as the 18 `pipeline_label` entries), `Scripts/generate_emp001_guides.py:32` / `generate_governance_guide_pdfs.py:52` (`NOT BANK-ISSUED` disclaimers), `services/arena/arena/sla.py:61` + `ici/truth_labels.py:62` (docstrings), `Scripts/rb_ibutho_sovereign_attestations_001.py:167` (reconciliation disposition token recording sovereign-attested settlement metadata — bookkeeping annotation, not a status field), `Scripts/generate_paypack_v777_owner_directive_batch.py:281,293,305` (`SETTLED_INTERNAL`/`INTERNAL LEDGER` labels explicitly scoped internal with "EXTERNAL … EVIDENCE PENDING" disclosure), `Scripts/generate_emergency_injunction_legal_packs.py` other rows (derive from data).

### 2f. Report/print surfaces deriving from data

`generate_beneficiary_visibility_report.py:280` (APO-state legend row + counted summary), `query_outstanding_payments_apply_omnivision_uv.py:429` (manifest count print), `print_report`/`get_default` remainder — labels keyed to actual summary dicts.

---

## 3. Receipts

- **Files edited (16):** `generate_absa_payment_documents_txt_zip.py`, `generate_fnb_payment_documents_txt_zip.py`, `generate_investec_payment_documents_txt_zip.py`, `generate_standard_bank_payment_documents_txt_zip.py`, `Scripts/generate_finality_cert_52300_smith_philip_omega777.py`, `Scripts/generate_tpm_3_5b_portal_settlement_pack.py`, `generate_deep_root_trace_29m_usd_lantic_atlantico.py`, `generate_pacs008_official_4b_zar_r_loader_absa.py`, `Scripts/anchor_visibility_omniview_lick_uv.py`, `korenet_infrastructure/services/autonomous_orchestrator.py`, `generate_global_payments_dynamics_pdf.py`, `omega_omega_prime_infinity_pp_full.py`, `execute_post_settlement_archival_demo.py`, `execute_post_settlement_archival_workflow.py`, `force_final_release_gfo_vooc_1b_usd.py`, `Scripts/generate_emergency_injunction_legal_packs.py`.
- **`py_compile`:** all 16 → `ALL_COMPILE_OK`.
- **Nothing committed** (working tree only). No gate logic, manifests, or authority text touched. No `BeneficiaryCredit` minted; all edits move claims toward `NOT_*`/`UNCONFIRMED*`/`UNVERIFIED`/`NOT BANK-ISSUED`/`NOT_EVIDENCED` floors.
- **Owner-review flags carried forward:** (a) ~11 `SPENDABLE` payload-instruction fields (W15 class-a precedent); (b) finality-cert sibling hardcoded evidence fields (`settlement_time_utc`, `blockchain_anchor`, `uetr`); (c) `arena/twins.py` display contract + `generate_csrb_allocation_letters.py` POSTED label (W18 borderline notes).
