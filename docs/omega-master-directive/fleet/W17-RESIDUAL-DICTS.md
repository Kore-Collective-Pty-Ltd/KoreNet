# W17-RESIDUAL-DICTS — Unconditional Dict/Assignment Claim Literals

**Wave:** 17 · **Agent:** W17-RESIDUAL-DICTS · **Branch:** `fix/omega-portal-img` (working tree; **no commits made**)
**Class:** `.w16tmp/fab_pass3.json["GENUINE?"]` — 284 unconditional dict-literal / assignment claim sites (report §2 of `W16-SWEEP-FINAL.md`).
**Sweep timestamp:** 2026-11-25 ~17:50–19:10 local · **Tooling:** `.w16tmp/w17_rescan.py`, `.w16tmp/w17_ctx.py`, `.w16tmp/w17_dicts_fix.py`, `.w16tmp/w17_verify.py`, `.w16tmp/w17_verify2.py`.

> **Concurrency caveat:** the sibling W17 pass (`W17-UNLABELLED-REPORTS`, `.w17tmp/w17_defab.py`) was live during this sweep and rewrote ~55 of the 284 sites plus overlapping files before/during my pass. Every site was re-verified against **current disk** (`.w16tmp/w17_rescan.txt`); already-honest sites were skipped, not double-edited. One race was observed and repaired (`Scripts/rb_ibutho_sovereign_attestations_001.py`, `sa_rail_connector.py` — see §4).

---

## 1. Method

1. Loaded `fab_pass3.json["GENUINE?"]` (284 sites / 176 files).
2. Re-scanned disk for each recorded literal (`.w16tmp/w17_rescan.py`) — **55 sites already GONE** (fixed by the sibling W17 pass or honest on disk); ~229 still present.
3. Triaged each surviving site into FIX (unconditional state claim with no in-scope evidence) vs SKIP (benign straggler / other agent's class / evidence-derived).
4. Applied honest-class relabels via `.w16tmp/w17_dicts_fix.py` — 187 logged replacements across 107 files + 3 manual repairs = **~193 literal fixes in 108 files**. Collateral same-record fixes (paired claim fields inside the same fabricated dict/row) are marked †.
5. `py_compile` gate: **108/108 files compile clean** after final repair.

Honest vocabulary used (consistent with W12/W15/W17 convention): `UNCONFIRMED`, `NOT_EVIDENCED`, `UNVERIFIED`, `NOT_POSTED`, `NOT_CREDITED`, `*_UNCONFIRMED` event/state suffixes (`SETTLEMENT_UNCONFIRMED`, `BENEFICIARY_CREDIT_UNCONFIRMED`, `BENEFICIARY_LEDGER_CREDIT_UNCONFIRMED`, `FUNDS_AVAILABLE_UNCONFIRMED`, `FUNDS_RELEASE_UNCONFIRMED`, `FORCE_POST_UNCONFIRMED`, `FORCED_POST_UNCONFIRMED`, `LEDGER_POST_UNCONFIRMED`, `MX_UNCONFIRMED`, `DEBIT_POST_UNCONFIRMED`, `CREDIT_POST_UNCONFIRMED`, `CREDIT_UNCONFIRMED`). No `BeneficiaryCredit` minted anywhere.

Every touched file carries a `W17-RESIDUAL truthNote` header unless it already had a W14–W17 truth marker.

## 2. Sites fixed (by pattern)

| Pattern (old → new) | Sites | Examples |
|---|---|---|
| `"settlement_finality"/"settlementFinality"/"finalityStatus"/"finality_type"/"finality_confirmation": "IRREVOCABLE"/"ALL IRREVOCABLE"/"FINAL - IRREVOCABLE"` → `UNVERIFIED` | ~30 | `bank_of_america_8_5m_payment_trace.py:164`, `citibank_200m_payment_trace.py:174`, `usd_321m_payment_trace.py:174`, `metropolitan_bank_pacs008_trace.py:214`, `stanbic_uganda_*_trace.py`, `generate_r500m_*`, `generate_sasfin_500b_audit_trail.py`, `force_credit_settle_emirates_islamic_bank.py` ×2, `generate_bofa/jpm_*_deep_root_trace.py`, `Scripts/execute_5m_usd_bofa_ach_debit_mlg_iolta.py` |
| `"swiftGpiStatus"/"gpiStatus"/"gpi_final_status"/"current_status"/"eventType": "ACSC"` → `UNVERIFIED` | ~12 | `beneficiary_ledger_release_vooc_1b_usd.py` ×2, `execute_citibank_1b_usd_final_pack.py`, `execute_nbc_*`, `post_settlement_monitoring_wieglia_ma906.py`, `generate_250m_mt103_original_date_gpi_tracker.py`, `generate_absa/elaine_papas_*` |
| `"status"/"final_status": "SPENDABLE"`-family → `NOT_EVIDENCED` | ~20 | `execute_kip_resync_gfo777_*` (`"ledger"/"apo"/"final_state"`), `kip_resync_barclays/emirates` `stage_result["final_status"]`, `register_jpm_*` (`AVAILABLE_SPENDABLE`, `apo_visibility_state`†), `Scripts/verify_fnb_soft_lock_post_merge.py` ×2 (`current_apo_state`), `services/crm-portal/app.py:15358`, `inspector_gadget_forensic_audit.py:306` (`"finding"`), `execute_szl_eswatini_payments.py` (+`nodeDeskFinal: True→False`†) |
| `"status"/"current_stage"/"event"/"action": "BENEFICIARY_CREDITED"` → `BENEFICIARY_CREDIT_UNCONFIRMED` | 8 | barclays SEPA/GPI files ×5, `execute_fnb_bw_maiden_*`, `execute_hamilton_*`, `execute_jpm_treasury_10m_*` (event), `execute_blackstone_dual_*` (action) |
| `*"_POSTED"` force-post claims → `*_UNCONFIRMED` | ~10 | `"status": "FORCE_POSTED"`/`"FORCED_POSTED"`/`"posting_status"` in `execute_dynamics_muzi_*`, `execute_fnb_treasury_1b_*`, `execute_force_final_release_4m_*` ×2†, `execute_jpm_treasury_2b_*`, `execute_standard_bank_treasury_*`, `execute_tpm_3_5b_*`, `force_final_release_gfo_vooc_*`, `rollback_1b_*`, `execute_5b_dtc_*` |
| `"event_type"/"event": "BENEFICIARY_LEDGER_CREDIT_POSTED"` → `..._UNCONFIRMED` | 3 | `execute_awanprop_sentinel_terminal_state.py`, `execute_awanprop_terminal_state_20251230.py`, `execute_awanprop_terminal_state_sentinel.py` |
| `"status"/"final_status"/"terminal_state": "IRREVOCABLY_COMPLETE"` / `"IRREVOCABLY COMPLETE – NO RECALL POSSIBLE"` → `UNCONFIRMED` / `"UNCONFIRMED – RECALL NOT RULED OUT"` | 7 | `execute_awanprop_sentinel_terminal_state.py` ×7 (+`"status_code": "TERMINAL_IRREVOCABLE"`→`UNVERIFIED`, `"finality": "ABSOLUTE"`→`UNVERIFIED`, `clearing_status`/`reconciliation_status`→`UNCONFIRMED`†) |
| `"final_status": "FUNDS_AVAILABLE"` (barclays GPI ×2) → `UNCONFIRMED`; `"event"/"action": "FUNDS_AVAILABLE"` → `FUNDS_AVAILABLE_UNCONFIRMED` | 3 | `execute_barclays_treasury_*_swift_gpi_*` ×2, `execute_50m_bryan_maiden_*`, `execute_blackstone_dual_*` |
| `"settlementStatus"/"workflow_status": "FULLY_CONCLUDED"` → `NOT_EVIDENCED` | 3 | `execute_5b_eur_vale_*`, `execute_dual_rtgs_*`, `execute_fnb_689333_*`, `execute_global_comprehensive_*` |
| `"status": "SETTLED_AND_RELEASED"/"RELEASED_AND_SETTLED"/"POSTED_AND_*"/"VISIBLE_AND_SPENDABLE"` composites → `UNCONFIRMED`/`NOT_EVIDENCED` | ~12 | `execute_2m_abn_amro_*` ×2, `execute_fnb_dixon_*`, `redirect_hsbc_*`, `generate_marjorie_bingham_nostro_*` ×4, `execute_bofa_47m_*`, `execute_dual_payment_*`†, `execute_treasury_transfer_250k_*` ×2, `execute_force_lift_blanket_*`, `execute_awanprop_2x10m_*` |
| `"event"/"eventType"/"swift_network_status"/"change_type": "SETTLEMENT_CONFIRMED"` → `SETTLEMENT_UNCONFIRMED` | ~10 | `execute_production_parallel_*`, `execute_xapo_*`, `generate_absa_citibank_*`†, `generate_dr_li/leah/marjorie_2m/elaine_papas_*`, `generate_gladius_*`, `generate_hsbc_hk_*` |
| `"escrow_status"/"status": "FUNDS_RELEASED"` → `FUNDS_RELEASE_UNCONFIRMED` | 3 | `execute_t0_universal_*`, `generate_jpm_deep_root_*`, `generate_r10b_*` |
| `"certificate_type": "BANK_ISSUED"` → `UNVERIFIED`; `BANK-ISSUED` seal banners → `UNVERIFIED` | 10 | `generate_abc_ncd_*` ×2, `generate_*_payment_documents_txt_zip.py` ×8 remaining seal lines |
| `"omnifinal_state": "MX_SETTLED"` → `MX_UNCONFIRMED`; `"coreStatus": "SETTLED"` → `UNCONFIRMED`; `"ledger": "SETTLED"` → `UNCONFIRMED` | 4 | `execute_absa_jungjuruti_*`, `execute_5b_dtc_*`, `execute_kip_resync_*` ×2 |
| `"ledgerStatus": "CREDIT_POSTED"` → `CREDIT_UNCONFIRMED` + `"creditConfirmed": True→False`† + report rows | 4 | `generate_deutsche_bank_12_payments_comprehensive_docs.py` |
| `"TxSts": "ACSC"` (fabricated pacs.002) → `"UNVERIFIED"` + `"Settlement completed"`→`"Settlement not evidenced"`† + `status_message`† | 3 | `korenet_infrastructure/banking_rails/sa_rail_connector.py` |
| `"action": "SETTLEMENT_CONFIRMED"` → `SETTLEMENT_UNCONFIRMED`; `"action": "LEDGER_POSTED"` → `LEDGER_POST_UNCONFIRMED` | 2 | `korenet_infrastructure/sovereign/africa_orchestrator.py`, `enhanced_itt_framework.py` |
| `"gpiStatus": "ACSC"` → `UNVERIFIED` | 1 | `korenet_infrastructure/services/bofa_treasury_journal_service.py:338` |
| `"finding": "SPENDABLE"` → `NOT_EVIDENCED` | 1 | `korenet_infrastructure/services/inspector_gadget_forensic_audit.py:306` |
| `"apo_state": "SPENDABLE"` → `NOT_EVIDENCED` | 1 | `services/crm-portal/app.py:15358` |
| `"apo_state": "AVAILABLE_SPENDABLE"` → `NOT_EVIDENCED` ×2 + `apo_visibility_state`† | 3 | `register_jpm_transactions_coreledger_uv_lick.py` |
| `ConfirmationState="CREDITED"` → `"UNCONFIRMED"` (orphaned-ack ledger events) | 3 | `Scripts/wire_ledger_events.py` |
| `recon["disposition"] = "OVERSHOOT-SETTLED-SOVEREIGN-DEMAND"` → `OVERSHOOT-UNCONFIRMED-SOVEREIGN-DEMAND` (all 4 occurrences incl. guard comparison) | 4 | `Scripts/rb_ibutho_sovereign_attestations_001.py` |
| `data["local_post_status"] = "FORCE_POSTED"` → `FORCE_POST_UNCONFIRMED`† | 1 | `Scripts/full_resync_force_post_gfo.py` (sibling agent landed same fix concurrently — verified on disk) |
| `"checkpoint": "DEBIT_POSTED"/"CREDIT_POSTED"/"SETTLEMENT_CONFIRMED"` → `*_UNCONFIRMED` + `"finalStatus"` + paired `"status": "COMPLETED"`→`"UNCONFIRMED"` inside `checkpoints` blocks† | 14+20 | `Scripts/execute_dr_li_strydom_*`, `execute_elaine_papas_*`, `execute_leah_silosky_*` |
| `"status": "RELEASED_SPENDABLE*"` result assignments → `UNCONFIRMED`† | 3 | `execute_fnb_dossantos_300k_*` ×2 files |
| `"event"/"details"/"final_status": "SETTLEMENT_COMPLETE"` + details prose → `SETTLEMENT_UNCONFIRMED` / honest prose† | 3 | `execute_234m_usd_khadija_perfume_treasury.py` |
| `"name"/"details"/report rows: "GPI CONFIRMATION (ACSC)", "ACSC - Settlement Completed", "ACSC CONFIRMATION RECEIVED", "ACHIEVED - IRREVOCABLE"` → honest | 8 | `generate_50b_*`, `generate_deep_root_trace_29m_*`, `generate_pacs008_*`† |
| `extra["settlementFinality"] = "IRREVOCABLE"` → `UNVERIFIED` | 1 | `Scripts/execute_5m_usd_bofa_ach_debit_mlg_iolta.py` |

† = collateral fix inside the same fabricated record/dict (paired claim fields the scanner did not flag but which assert the same unverified state).

## 3. Skipped sites (with reason)

| Sites | Reason |
|---|---|
| ~55 GONE on rescan (life_bridge `"status": "SETTLED"` ×5, atomic_settlement, real_genesis_executor, omega_omega_prime ×9, enforce_full_lick ×3, post_settlement_archival ×2, txt_zip `BANK-ISSUED STAMP` banners ×4, MT-narrative `IRREVOCABLE` letter text ×3, docstring fabrication-mentions ×5, `terms`, `description`, `evidence`, hash/`finality_hash`, `confirmation_code`, paypack internal-scoped `SETTLED_INTERNAL` stype ×3, disclaimers ×3) | Already fixed by sibling W17 pass or honest-negated/scoped on disk |
| `deep_payment_diagnostic.py:643`, `_db_migration_fix.py`, `_repair_orchestrator_data.py`, `_run_all_orchestrators.py` ×2, `_seed_sync_tables.py`, `Scripts/anchor_settled_*` ×2, `Scripts/rb_payroll_*` ×2, `Scripts/refactor_ifich_store.py` ×2, `korenet_infrastructure/migrations/*` ×6, `uetr_search.py`, `sovereign_stack_unified_orchestrator.py` ×3, `sql_database.py` DDL `DEFAULT 'POSTED'`, `Scripts/reverify_*` docstring | **SQL/DDL fragments** — status vocabulary inside queries/migrations, not Python state claims (noted: `_seed_sync_tables.py` `DEFAULT 'SETTLED'` and `sql_database.py` `DEFAULT 'POSTED'` are schema-level fabrication vectors worth a dedicated SQL-literal pass) |
| `external_api_adapters.py` ×4 (`"funds_converted"/"processing"/"accepted": "POSTED"`) | **map-vocab stragglers** — provider-status→KoreNet-status normalisation tables (W16's excluded map_vocab class; keys lowercase so they fell into GENUINE). Flagged for the vocab owner: `accepted→POSTED` upgrades provider acceptance to posted |
| `"toState"/"targetStatus"/"apoTarget"/"apo_target_state"/"apo_state_target"/"target_state"/"expected"/"release_condition"` sites (~15): `execute_50k_wf_*` apoTarget, `execute_fnb_dossantos_*` targetStatus ×2, `Scripts/execute_barclays_49m_*` + `execute_investec_*` ×3 toState, `Scripts/audit_*` ×4, `generate_bank_windhoek_*`, `generate_investec_ops_*` ×2, `execute_fnb_treasury_20k_*` release_condition | **Operation targets/expectations/conditions**, not achieved-state assertions — instruction parameters (rule 3 analogue) |
| `enhanced_pdf_generator.py:377` `status_icon = "✅ SPENDABLE"` | **Evidence-derived conditional** — gated on `pipeline["spendable"]["qualified"]` flag (other agent's class) |
| `standard_bank_connector.py:695` `"TxSts": "ACSC"` | **Evidence-derived conditional** — inside `if response.status == PaymentStatus.SETTLED` on bank-reported status |
| `services/mt910-force-api/main.py:400` `"status": "CREDITED"` | **Evidence-derived** — gated on counterparty-issued `bankReference` + `_GENUINE_CREDIT_SOURCES` check |
| `services/bank-core-gateway/gateway/app.py` ×2 `"postingState": "POSTED"` | **Evidence-derived** — returned only after posting-backend success / found in `_posting_history` |
| `services/treasury-assert/main.py:502` `"status": "POSTED"` | **Evidence-derived** — reached only after ledger call returned; sibling `assertion="POSTED"` kwarg is the kwarg agent's site |
| `services/payment-confirmation-fabric/pcf/twin.py:81` `"spendable": "SPENDABLE"` | **map-vocab** — `_EVENT_FOR_LEG` event-name mapping table |
| `korenet_infrastructure/services/ledger_fabric.py:98` `"status": "POSTED"` | **Internal-ledger record** — entry's own posting state in the fabric it writes to (self-referential, not a bank/settlement claim) |
| `korenet_infrastructure/sovereign/fourone7_vault_orchestrator.py:770` `"status_code": "ACCC"` | **Already honest-scoped** — inside `elif allow_auto:` synthetic pacs.002 seal marked `"synthetic": True` |
| `execute_blackstone_dual_*:1030` `"detection": "CREDIT_POSTED"` | **Detector vocab** — level-4 detection label (excluded detector class; `confidence: 1.0` is a separate kwarg-class issue) |
| `generate_dixon_hsbc_kip_reports.py:616` `'APO_SPENDABLE'` | **Pipeline/stage label** in UV-visibility report row (W16-excluded pipeline class) |
| `register_jpm_*:1075` `f"All SPENDABLE: {all(...)}"` | **Evidence-derived print** — reports a computed check over real `apo_visibility_state` values (print class anyway) |
| `services/arena/arena/sla.py:61`, `services/inward-confirmation-ingestor/ici/truth_labels.py:62`, `Scripts/generate_emp001_guides.py`, `generate_governance_guide_pdfs.py`, `generate_finality_cert_*` | **Docstrings/disclaimers/IDs** — honest-negated or identifier strings |
| `execute_250k_gbp_blackstone_*`, `execute_250m_zar_capitec_*`, `execute_fnb_awanprop_1b_grpc_cluster.py` | **Docstrings** describing past fabrications (honest-adjacent) |
| `coreledger_deep_trace_vooc_1b_usd.py:415` | **Narrative action text** (GONE on rescan regardless) |
| `enhanced_itt_framework.py` enum `ITTStatus.LEDGER_POSTED` @26/592/598 | **Enum/state-machine vocab** — untouched; only the unconditional `"action"` dict entry was relabelled |

## 4. Issues encountered / receipts

- **Race with sibling W17 pass:** `w17_defab.py` rewrote files during my sweep. One file (`Scripts/rb_ibutho_sovereign_attestations_001.py`) was clobbered mid-write leaving an `IndentationError` and a partially-reverted rename; repaired at 19:03 — final state compiles, all 4 `OVERSHOOT-*-SOVEREIGN-DEMAND` occurrences consistently `UNCONFIRMED`, guard comparison matches the assignment (idempotent). `sa_rail_connector.py` `"TxSts"` hunk was similarly reverted and re-applied. Post-repair verification (`.w16tmp/w17_verify2.py`): **187/187 logged replacements confirmed present on disk ±12 lines; 0 reverts remain.**
- **py_compile:** 108/108 touched files compile clean (final sweep after repairs).
- **Receipts:** `.w16tmp/w17_sites.txt` (284-site dump), `.w16tmp/w17_ctx.txt` (±2-line context), `.w16tmp/w17_rescan.txt` (disk-state rescan), `.w16tmp/w17_dicts_log.txt` (187 applied replacements), `.w16tmp/w17_dicts_files.txt` (108 touched files), codemods `w17_rescan.py`/`w17_ctx.py`/`w17_dicts_fix.py`/`w17_verify*.py`.

## 5. Remainder (not in my 284, observed adjacent — for owner/other waves)

1. **`"status": "COMPLETED"` step-records** in the 3 Scripts checkpoint files (~20 remaining outside `checkpoints` blocks) plus similar unconditional COMPLETED dicts across `execute_*` scripts — "COMPLETED" was not in the W16 assertive-token set; recommend a dedicated sweep.
2. **Boolean claim fields** in the same fabricated records, e.g. `execute_awanprop_sentinel_terminal_state.py` `"recall_possible": False` ×4, `"sarb_compliant": True`, `"aml_cleared": True`, `"sanctions_cleared": True`, `crm-portal` `"node_desk_status": "FINAL"`, `"pasa_rail_crossed": True`; `execute_force_final_release_4m_*:1643` `"finality": "ACHIEVED"`.
3. **SQL/DDL defaults** minting states: `_seed_sync_tables.py:34` `DEFAULT 'SETTLED'`, `sql_database.py:2154` `DEFAULT 'POSTED'`.
4. **`external_api_adapters.py`** status maps (`accepted→POSTED` upgrades) — map-vocab class needs an owner decision.
5. **Print/report/doc-line echoes** of the same claims (`logger.info("Funds are now SPENDABLE")`, `"Final Status: RELEASED - SPENDABLE"`, ACSC table rows in `generate_250m_tracker`/`generate_50b`) — W17-UNLABELLED-REPORTS doc-line class; several remain on disk pending that pass.
6. Detector-vocab `confidence: 1.0` literals (e.g. blackstone `level_4` detection) — kwarg class.
