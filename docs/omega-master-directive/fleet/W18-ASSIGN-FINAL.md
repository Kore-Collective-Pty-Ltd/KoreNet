# W18-ASSIGN-FINAL - Assignment-Indirection Remainder: Document-Tier Sink Analysis

**Wave:** W18-ASSIGN-FINAL (final pass) | **Branch:** fix/omega-portal-img | **Scope:** *.py only, no commits, no BeneficiaryCredit minted.
**Input:** W17 remainder - `.w14tmp/w17_still.json` minus `.w14tmp/w17_touched.json` = **132 files / 395 sites**.

## Method

For every remainder file:

1. **Doc-sink proof** - located every document producer (SimpleDocTemplate/doc.build/story.append/Paragraph(/Table(/canvas/drawString/cell(/.output(), computed enclosing function bodies, and built the *document region* (doc-builder bodies + module-level doc calls).
2. **Flow check** - for each site extracted the assign target (dict key / dotted attr / root var / literal) and tested whether that token is read inside the document region. Sites whose container never appears in doc code cannot flow into the output (JSON-side only; W13 `_w12_defabricate` covers those sinks).
3. **Manual adjudication** of every hit - 75 strong (container-name) hits + 87 weak (key/literal-only, incl. container-name mismatches) were each traced to the actual render line or proven post-document bookkeeping.

Receipts: `.w14tmp/w18_{scan,strong,buckets,keycheck,strong_evid,reach2,verdicts,final_rows}.json/.txt`, `.w14tmp/w18_table.txt`.

## Verdict summary

| Verdict | Files | Sites |
|---|---|---|
| **FIXED** (document-reaching -> relabel/derive) | 16 | 25 listed + bonus edits |
| **BENIGN** (provably internal-only / derived / post-doc / already-honest) | 116 | 370 |
| **AMBIGUOUS** | 0 hard blockers | residuals listed below |

`py_compile`: clean on all touched files (verified after each batch).

## FIXED - document-reaching fabrications relabelled

| File:line | Was | Now | Render path |
|---|---|---|---|
| `execute_global_omnivision_ledger_sync.py` 955,994,1037,1072,1128,1177,1536 | `"COMPLETED"` | `"COMPLETED_LOCAL"` | phase results + `OPERATION_RESULTS` hashed into PDF Blockchain Anchor (`json.dumps` ~1458); `generate_pdf()` runs ~1552 after assigns |
| `execute_kore_collective_capitec_and_drawdowns.py:875` | `overall_status="COMPLETED"` | `"COMPLETED_LOCAL"` | rendered `results["overall_status"]` ~623; PDF built ~888 after assign |
| `execute_koreledger_coreledger_merge.py:1266` | `status="COMPLETED"` | `"COMPLETED_LOCAL"` | rendered `results.get("status")` ~769; PDF ~1276 after assign |
| `execute_global_apex_sovereign_and_account_orchestrator.py:1740` | `self.result.status="COMPLETED"` | `"COMPLETED_LOCAL"` | rendered `["Status", self.result.status]` ~1806 via `_save_results->_generate_pdf_report`; exit-check ~1998 updated to accept `COMPLETED_LOCAL` (preserves CLI contract honestly) |
| `execute_sa_treasury_transfer_300b.py:1502` | `receipt.status="COMPLETED"` | `"UNCONFIRMED_NOT_EVIDENCED"` | rendered `["Status", receipt.status]` ~1160 in doc pack; no `==` consumers |
| `execute_20k_eur_zaheer_sheik_wise_sepa_barclays_treasury.py:909` | `status="RECONCILED"` | `"UNVERIFIED"` | `NostroReconciliationResult` rendered `["Status", ...]` ~1308 + `["Matched", ...]` ~1309 (balances are local constants - reconciliation not bank-evidenced). Residual: `matched=True` ~911 still renders `True` (bool, outside assign-literal scope) |
| `execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0.py:1689` | `status="COMPLETED"` | `"COMPLETED_LOCAL"` | `OmniFinalMXPaymentResult.status` rendered `["Status:", result.status]` ~1281 |
| `execute_pan_pacific_hsbc_hk_to_bofa_e2e_omega_settlement.py:733` | `spendable_status="SPENDABLE"` | `"NOT_EVIDENCED"` | rendered `["Spendable Status", ...]` ~1463. `status="SUCCESS"` ~721 kept - derived from HTTP 200/201. Bonus fix ~732: `visibility_status="VISIBLE"` -> `"UNVERIFIED"` (rendered ~1462) |
| `execute_nature_env_treasury_account_registration.py:361` | `status="ACTIVE"` | `"UNVERIFIED"` | `AccountRegistration.status` rendered `["Status:", account.status]` ~714 + f-string ~914; account numbers locally generated - no bank issuance evidence |
| `execute_master_transfers_2026_mx_t0_citibank_treasury.py:1001` | `status="RECONCILED"` | `"UNVERIFIED"` | `asdict(nostro)` -> `["Status", nostro["status"]]` ~1767; reconciliation computed from local constants |
| `execute_investec_nostro_39_5t_eur_vault_registration.py:162` | `status="REGISTERED"` (fallback path) | `"REGISTERED_UNVERIFIED"` | rendered `["Status", vault_reg.get("status")]` ~364; gate ~510 updated to `in ("REGISTERED","REGISTERED_UNVERIFIED")` preserving flow while PDF shows honest label. ~147 kept - `"REGISTERED"` only on real HTTP 200 |
| `fix_outstanding_ledger_cascading.py` 431,560,615 (+bonus 368) | outcome-asserting `resolution` narratives | honest "commands executed ... UNVERIFIED" texts | rendered verbatim per-item ~791 (`r.get('resolution')`) and ~831; statuses/counts are derived from real `api_responses[*].success` flags -> benign |
| `create_citibank_ny_treasury_accounts_nem_kore_maiden.py` 666,1071 | `"VERIFIED"` / `"REGISTERED"` | `"UNVERIFIED"` / `"UNVERIFIED"` | `verification_payload["status"]="VERIFIED"` was unconditional even on `API_UNAVAILABLE` -> feeds `biometric_results` -> `all(=="VERIFIED")` gate ~1893 + rendered ~1951; `registrationStatus="REGISTERED"` unconditional after failed API -> embedded ~1198 -> confirmation PDF. Both now fail closed |
| `deploy_uae_banks_vault_sync_production.py:1126` | `sync_results["status"]="COMPLETED"` | `"COMPLETED_LOCAL"` | `ledger_sync_results.json` is `zipf.write`-bundled into the documentation ZIP ~1951 |
| `global_vault_sync_replication.py:1641` | `sync_results["status"]="COMPLETED"` | `"COMPLETED_LOCAL"` | `ledger_sync_results` embedded in `GLOBAL_DOCUMENTATION_*.zip` manifest ~1976-1982 |
| `retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py:1083` | `resp.get("status","COMPLETED")` | default `"UNVERIFIED"` | step statuses rendered in PayPack PDF ~1835 (`kip_resync_result["results"]` loop) - fabricated fallback when API omits `status` |

## BENIGN - proof categories

- **Post-document bookkeeping** (literal assigned *after* the PDF/doc was built; JSON-side only): `execute_2m_usd_abn_amro_gladius_sa_t0_escrow_settlement.py:1707`, `execute_98m_eur_abn_amro_piraeus_nyath_gpi_mt103.py:2300`, `execute_investec_nostro_39_5t_eur_vault_registration.py:530`, `execute_nostro_vale_bridge_global_resync.py:1491`, `execute_swv_brothers_vault_creation_treasury_transfer.py:2332`, `execute_mt199_hsbc_hk_franchi_redirection_investec.py:1882`, `execute_navy_federal_credit_union_100m_usd_credit_line_treasury_transfer.py:1932`, `issue_emirates_islamic_35b_usd_ncd_coreledger.py:1723`, `issue_jpm_bofa_5b_usd_ncd_coreledger.py:724`, `send_hsbc_ncd_intrabank_manila.py:647`, `execute_absa_treasury_to_fnb_bw_maiden_5m_zar.py:863`, `create_kore_collective_sovereign_treasury_comprehensive_all_features.py:2473`, `fnb_20b_fund_withdrawal_rollback_system.py:313`, `execute_comprehensive_capitec_rollback_to_bw_maiden_fnb.py:748`, `deploy_uae_banks_vault_sync_production.py:2159`, `global_vault_sync_all_banks_dlt.py:1506`, `global_vault_sync_replication.py:2070`.
- **API/evidence-derived** (literal follows a real `status_code`/`raise_for_status`/`success` flag; honest fallbacks already present): `execute_access_bank_treasury_10m_usd_infinite_phoenix_local_book_t0.py:754`, `execute_pan_pacific...:721`, `execute_nature_env...:514,575`, `execute_comprehensive_capitec_rollback...:799`, all `execute_nostro_infinity_upgrade.py` weak sites, all `execute_swv_brothers...` API-derived sites, `execute_deutsche_bank_kore_usdt_vault_166b_usdt_20k_eth.py:1711`, `retrieve_citibank_treasury_statement_openbanking.py:537` + `_with_auth.py:403`, `issue_emirates...:941,1037,1129`, `send_hsbc_ncd_intrabank_manila.py:801`, `Scripts/sovereignty_proof/verify_bundle.py:357` (verdict computed from real hash checks), `generate_jukruti_account_confirmations_sovereign.py:633` + `generate_morgan_stanley_account_confirmations_sovereign.py:636`, `generate_release_workflow_for_3_payments.py:513`, `repair_r500m_marjorie_bingham_fund_verification.py:287,530,551,555`, `generate_sovereign_bank_docs_3_transfers.py:2258,2533`, `execute_kore_ops1_ach_direct_debit_media_law.py:1814`, `execute_truist_5m_usd_harness_growth_10phase_escalation.py:1519,1521,1708,1898`, `generate_sa_universal_treasury_enablement_ops_pack.py:2506,2597`, `generate_ithala_combined_pdf.py:296`, `generate_marjorie_bingham_blackscreen_hires_pdf.py:273`, `fix_outstanding_ledger_cascading.py` all status/count/label sites, `execute_bofa_card_vault_release_workflow.py:247,768,871,893`, `execute_gfo_protocol_both_transfers.py:518,600`, `execute_multi_bank_treasury_ncd_transfers_comprehensive.py:1402,2062`, `execute_bofa_treasury_121_transfers_omnifinal_mx_t0.py:2044`, `execute_post_release_operational_finalisation.py:817,956`, `execute_vector_zulu_btc_vault_withdrawal_50btc.py:504`, `execute_20k_eur...:875`, `kore_collective_sovereign_treasury_genesis_celestial_quantum_*.py` workflow_results success sites (canvas draws fixed entity text; status already NOT_EVIDENCED), `execute_gpi_genesis_orchestration_barclays_lcm_nta.py:637`, `post_settlement_monitoring_*.py` enum consts (W15 skip-class).
- **Internal-only / dead consts / console-only** (container absent from every doc-builder region): `execute_all_overdrafts_to_completed_spendable.py:505` (dead const; prose already honest), unused enum consts in `execute_bofa_treasury_10m...`, `execute_bofa_treasury_121...`, `execute_citibank_cibc...`, `execute_master_transfers...`, `execute_absa_treasury_1b...`, `execute_global_operations.py` x9 phase dicts, `execute_krpt_1_1_pair_repair.py` x3, `execute_release_preservation_dissolve_escrow_remove_exclusion.py:752`, `execute_global_apex...` x7 phase-local results (only self.result.status renders), `execute_nature_env...:1072`, `execute_xapo_10m_eur_kip_resync_force_release.py:952,1036` (rendered items already NOT_EVIDENCED), `execute_fnb_treasury_awanprop_transfers_20251231.py:1071` (gfo_status never read by PDF), `execute_absa_treasury_to_fnb_bw_maiden_5m_zar.py:531` (SYNCED feeds JSON only; PDF status table is hardcoded literals - see Residuals), `enhanced_pdf_generator.py:377` (icon derived), `create_blackstone_uk_treasury_accounts.py:962` (icon derived), `execute_20k_eur...:868` (trace_id f-string), `reissue_barclays_498m...:2594,3363` + `retrieve_hsbc...:701` + `retrieve_metrobank...` URL sites (endpoint strings), kore_collective description/operation-ID sites, `Scripts/generate_absa_zambia_rtgs_handoff.py:79` + `Scripts/generate_gregory_vierheilig_client_document_pack.py:341,611` (already-honest text).
- **Already-honest document content**: `generate_98m_royal_sikhomo_forensic_final_pack.py:894` (forensic discrepancy note), `generate_evidence_pack_20261123_abn_amro.py:244,421` (historical incident headers), `generate_global_release_vault_card_resync.py:518` (column headers), `generate_mt950_*.py` uv_table_data header rows (cells already UNVERIFIED), `generate_jpm_trade_kyc_comprehensive.py:1198` (board-resolution narrative).

## Residuals / ambiguous (documented, not churned)

1. **Adjacent non-assign fabrications still rendered** (dict-literal/copy-edit waves' scope): `execute_nature_env...:759` hardcoded `["Status:", "ACTIVE"]` + `access_platform_enabled=True` + generated IB credentials; `execute_absa_treasury_to_fnb...:749-754` hardcoded status table; `execute_20k_eur...:911` `matched=True` renders "Matched: True"; `activate_charles_schwab...:1324,1350` hardcoded `["Status:","ACTIVE"]`.
2. **JSON sinks without `_w12_defabricate`** observed (W13-followup scope, not document tier): `execute_mt199...:1912`, `issue_emirates...:1189`, `issue_jpm_bofa...:978`, `send_hsbc...:887`, `create_kore_collective...:2235`, `execute_absa_treasury_to_fnb...:814`, `execute_nature_env...:1077`, `deploy_uae...:2165`, `global_vault_sync_all_banks_dlt.py:1495,1509`, `global_vault_sync_replication.py:2076`.
3. **Time-derived simulation states** in `post_settlement_monitoring_*.py` (LedgerState/APOStatus from elapsed hours) - enum consts themselves benign; state machine is simulation logic outside assign-indirection scope.
4. **`execute_pan_pacific...:721` `status="SUCCESS"`** kept as HTTP-200-derived; flagged because the same dataclass also carries now-honest spendable/visibility status.

## Per-file verdicts

| File | Sites | Fixed lines | Verdict |
|---|---|---|---|
| `Scripts/generate_absa_zambia_rtgs_handoff.py` | 1 | - | benign |
| `Scripts/generate_gregory_vierheilig_client_document_pack.py` | 2 | - | benign |
| `Scripts/sovereignty_proof/verify_bundle.py` | 1 | - | benign |
| `activate_charles_schwab_2t_credit_line_liquidity_pool.py` | 1 | - | benign |
| `create_blackstone_uk_treasury_accounts.py` | 1 | - | benign |
| `create_citibank_ny_treasury_accounts_nem_kore_maiden.py` | 2 | 666,1071 | FIXED |
| `create_kore_collective_sovereign_treasury_comprehensive_all_features.py` | 1 | - | benign |
| `deploy_uae_banks_vault_sync_production.py` | 2 | 1126 | FIXED |
| `enhanced_pdf_generator.py` | 1 | - | benign |
| `execute_10m_zar_fnb_treasury_ambient_morrison_overdraft.py` | 2 | - | benign |
| `execute_1b_usd_mhrecruits_caixabank_visa_api.py` | 5 | - | benign |
| `execute_1b_usd_vooc_citibank_singapore_common_account_t0.py` | 1 | - | benign |
| `execute_20k_eur_zaheer_sheik_wise_sepa_barclays_treasury.py` | 3 | 909 | FIXED |
| `execute_250k_gbp_barclays_treasury_fps_fitzgerald_rea.py` | 1 | - | benign |
| `execute_2m_usd_abn_amro_gladius_sa_t0_escrow_settlement.py` | 2 | - | benign |
| `execute_98m_eur_abn_amro_piraeus_nyath_gpi_mt103.py` | 2 | - | benign |
| `execute_absa_1m_zar_jj_pereira_omnifinal_mx_t0.py` | 1 | - | benign |
| `execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0.py` | 3 | 1689 | FIXED |
| `execute_absa_treasury_to_fnb_bw_maiden_5m_zar.py` | 5 | - | benign |
| `execute_access_bank_treasury_10m_usd_infinite_phoenix_local_book_t0.py` | 2 | - | benign |
| `execute_all_global_payments_dynamics_case_treasury_release_muzi_mavuso.py` | 1 | - | benign |
| `execute_all_overdrafts_to_completed_spendable.py` | 1 | - | benign |
| `execute_awanprop_2x10m_final_release_workflow.py` | 3 | - | benign |
| `execute_awanprop_sentinel_terminal_state.py` | 3 | - | benign |
| `execute_barclays_10m_gbp_inayat_gfo_t0_pay_pack.py` | 3 | - | benign |
| `execute_bny_mellon_1t_treasury_transfer_coreledger_dlt.py` | 4 | - | benign |
| `execute_bofa_card_vault_release_workflow.py` | 5 | - | benign |
| `execute_bofa_exec_prime_token_network_sync.py` | 4 | - | benign |
| `execute_bofa_treasury_10m_usd_media_law_group_iolta_pay_pack_v777.py` | 5 | - | benign |
| `execute_bofa_treasury_121_transfers_omnifinal_mx_t0.py` | 6 | - | benign |
| `execute_bofa_treasury_30k_usd_cibc_guy_vandal_lynx_slip.py` | 5 | - | benign |
| `execute_bofa_treasury_50k_each_delta_energis_millicent_bozeman_gfo_777_t0.py` | 5 | - | benign |
| `execute_capitec_business_1b_zar_absa_treasury_samos_t0.py` | 2 | - | benign |
| `execute_capitec_treasury_3k_zar_fnb_payshap.py` | 2 | - | benign |
| `execute_charles_schwab_24b_usd_dynamics_case_orchestrator_t0.py` | 5 | - | benign |
| `execute_chris_visser_250k_zar_capitec_omnifinal_mx_t0.py` | 1 | - | benign |
| `execute_chris_visser_300k_zar_sarb_rtgs_capitec_rtgs_t0.py` | 1 | - | benign |
| `execute_citibank_100m_usd_tvrc_bofa_gpi_mt103.py` | 5 | - | benign |
| `execute_citibank_cibc_guy_vandal_lynx_t0_pay_pack_v777.py` | 5 | - | benign |
| `execute_comprehensive_capitec_rollback_to_bw_maiden_fnb.py` | 2 | - | benign |
| `execute_comprehensive_release_implementation.py` | 1 | - | benign |
| `execute_deutsche_bank_kore_usdt_vault_166b_usdt_20k_eth.py` | 2 | - | benign |
| `execute_fnb_bw_maiden_4b_zar_gfo_production.py` | 2 | - | benign |
| `execute_fnb_treasury_20k_zar_bw_maiden_t0_eft_omnivision.py` | 2 | - | benign |
| `execute_fnb_treasury_300m_zar_domestic_eft_banyan_ib.py` | 4 | - | benign |
| `execute_fnb_treasury_5k_zar_capitec_business_t0.py` | 1 | - | benign |
| `execute_fnb_treasury_awanprop_transfers_20251231.py` | 2 | - | benign |
| `execute_forced_credit_release_settle_universal_bank_instruction.py` | 1 | - | benign |
| `execute_gapa_patch_final_release.py` | 2 | - | benign |
| `execute_gfo_complete_19_ops_all_transactions.py` | 2 | - | benign |
| `execute_gfo_protocol_both_transfers.py` | 2 | - | benign |
| `execute_global_apex_sovereign_and_account_orchestrator.py` | 8 | 1740 | FIXED |
| `execute_global_force_ledger_merge_kore_core_all_ledgers.py` | 1 | - | benign |
| `execute_global_forced_operations_all_transactions.py` | 2 | - | benign |
| `execute_global_omnivision_ledger_sync.py` | 7 | 955,994,1037,1072,1128,1177,1536 | FIXED |
| `execute_global_operations.py` | 9 | - | benign |
| `execute_global_override_auth_ack_release_orchestration.py` | 4 | - | benign |
| `execute_global_vault_sync_and_pairing_release.py` | 9 | - | benign |
| `execute_gpi_genesis_orchestration_barclays_lcm_nta.py` | 1 | - | benign |
| `execute_hamilton_150m_usd_finhanced_bofa_gfo_t0.py` | 2 | - | benign |
| `execute_investec_nostro_39_5t_eur_vault_registration.py` | 3 | 162 | FIXED |
| `execute_investec_treasury_17_payments_t0.py` | 6 | - | benign |
| `execute_jpm_deutsche_treasury_dual_transfers_t0.py` | 2 | - | benign |
| `execute_jpm_treasury_1b_usd_bofa_kairos_mx_t0.py` | 2 | - | benign |
| `execute_jpm_treasury_2b_usd_mt103_202_stp_attijariwafa_morocco.py` | 7 | - | benign |
| `execute_kore_collective_capitec_and_drawdowns.py` | 1 | 875 | FIXED |
| `execute_kore_ops1_ach_direct_debit_media_law.py` | 1 | - | benign |
| `execute_koreledger_coreledger_merge.py` | 2 | 1266 | FIXED |
| `execute_krpt_1_1_pair_repair.py` | 3 | - | benign |
| `execute_master_transfers_2026_mx_t0_citibank_treasury.py` | 6 | 1001 | FIXED |
| `execute_mlg_1m_usd_bofa_iolta_sovereign_stack.py` | 1 | - | benign |
| `execute_mt199_hsbc_hk_franchi_redirection_investec.py` | 2 | - | benign |
| `execute_multi_bank_treasury_ncd_transfers_comprehensive.py` | 2 | - | benign |
| `execute_multi_beneficiary_e2e_payments.py` | 1 | - | benign |
| `execute_nature_env_treasury_account_registration.py` | 4 | 361 | FIXED |
| `execute_navy_federal_credit_union_100m_usd_credit_line_treasury_transfer.py` | 4 | - | benign |
| `execute_nostro_infinity_upgrade.py` | 10 | - | benign |
| `execute_nostro_vale_bridge_global_resync.py` | 1 | - | benign |
| `execute_pan_pacific_hsbc_hk_to_bofa_e2e_omega_settlement.py` | 2 | 733 | FIXED |
| `execute_post_release_operational_finalisation.py` | 4 | - | benign |
| `execute_release_preservation_dissolve_escrow_remove_exclusion.py` | 1 | - | benign |
| `execute_sa_treasury_transfer_300b.py` | 2 | 1502 | FIXED |
| `execute_sarb_treasury_114k_castello_di_monte_fnb_nostro_omnifinal_mx_t0.py` | 3 | - | benign |
| `execute_spartan_global_jpm_fed_treasury_registration.py` | 3 | - | benign |
| `execute_standardbank_treasury_3k_zar_fnb_payshap.py` | 1 | - | benign |
| `execute_swv_brothers_vault_creation_treasury_transfer.py` | 9 | - | benign |
| `execute_truist_5m_usd_harness_growth_10phase_escalation.py` | 4 | - | benign |
| `execute_vector_zulu_btc_vault_withdrawal_50btc.py` | 4 | - | benign |
| `execute_wise_treasury_40m_eur_sepa_wieglia_beheer_production.py` | 4 | - | benign |
| `execute_xapo_10m_eur_kip_resync_force_release.py` | 4 | - | benign |
| `execute_xapo_uma_100k_usd_tim180_payment.py` | 3 | - | benign |
| `execute_xapo_uma_10m_eur_payment.py` | 3 | - | benign |
| `execute_xapo_uma_davidford_1000_eur_payment.py` | 3 | - | benign |
| `fix_outstanding_ledger_cascading.py` | 36 | 431,560,615 | FIXED |
| `fnb_20b_fund_withdrawal_rollback_system.py` | 1 | - | benign |
| `generate_98m_royal_sikhomo_forensic_final_pack.py` | 1 | - | benign |
| `generate_evidence_pack_20261123_abn_amro.py` | 2 | - | benign |
| `generate_global_release_vault_card_resync.py` | 1 | - | benign |
| `generate_ithala_combined_pdf.py` | 1 | - | benign |
| `generate_jpm_trade_kyc_comprehensive.py` | 1 | - | benign |
| `generate_jukruti_account_confirmations_sovereign.py` | 1 | - | benign |
| `generate_marjorie_bingham_blackscreen_hires_pdf.py` | 1 | - | benign |
| `generate_morgan_stanley_account_confirmations_sovereign.py` | 1 | - | benign |
| `generate_mt950_equity_assets_wells_fargo.py` | 1 | - | benign |
| `generate_mt950_fnb_cfc_global_usd.py` | 1 | - | benign |
| `generate_mt950_fnb_platinum_business.py` | 1 | - | benign |
| `generate_mt950_guy_vandal_cibc.py` | 1 | - | benign |
| `generate_mt950_jukruti_logistics_absa.py` | 1 | - | benign |
| `generate_mt950_zizhou_fnb_cfc_global_usd.py` | 1 | - | benign |
| `generate_mt950_zizhou_fnb_platinum_business.py` | 1 | - | benign |
| `generate_release_workflow_for_3_payments.py` | 1 | - | benign |
| `generate_sa_universal_treasury_enablement_ops_pack.py` | 2 | - | benign |
| `generate_sovereign_bank_docs_3_transfers.py` | 2 | - | benign |
| `global_vault_sync_all_banks_dlt.py` | 2 | - | benign |
| `global_vault_sync_replication.py` | 2 | 1641 | FIXED |
| `issue_emirates_islamic_35b_usd_ncd_coreledger.py` | 5 | - | benign |
| `issue_jpm_bofa_5b_usd_ncd_coreledger.py` | 1 | - | benign |
| `kore_collective_sovereign_treasury_genesis_celestial_quantum_10x_parallel20.py` | 4 | - | benign |
| `kore_collective_sovereign_treasury_genesis_celestial_quantum_25x_parallel20.py` | 4 | - | benign |
| `kore_collective_sovereign_treasury_genesis_celestial_quantum_40x_parallel15.py` | 4 | - | benign |
| `kore_collective_sovereign_treasury_genesis_celestial_quantum_5x_parallel20.py` | 4 | - | benign |
| `kore_collective_sovereign_treasury_genesis_celestial_quantum_final.py` | 4 | - | benign |
| `post_settlement_monitoring_bofa_kairos_1b_usd_mx_t0.py` | 6 | - | benign |
| `post_settlement_monitoring_citibank_100m_tvrc_bofa.py` | 5 | - | benign |
| `post_settlement_monitoring_deutsche_wieglia_40m_eur_mx_t0.py` | 5 | - | benign |
| `reissue_barclays_498m_gbp_iom_leighton_garnet_koreid_ca5bcd38.py` | 2 | - | benign |
| `repair_r500m_marjorie_bingham_fund_verification.py` | 4 | - | benign |
| `retrieve_citibank_treasury_statement_openbanking.py` | 1 | - | benign |
| `retrieve_citibank_treasury_statement_with_auth.py` | 1 | - | benign |
| `retrieve_hsbc_treasury_accounts_comprehensive_confirmation.py` | 1 | - | benign |
| `retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign.py` | 1 | 1083 | FIXED |
| `send_hsbc_ncd_intrabank_manila.py` | 2 | - | benign |


## Receipts

`.w14tmp/w18_{scan,strong,buckets,keycheck,strong_evid,reach2,verdicts,final_rows}.json/.txt`, `.w14tmp/w18_table.txt`. Compile: `py_compile` clean on all W18-touched files (execute_global_omnivision_ledger_sync, execute_kore_collective_capitec_and_drawdowns, execute_koreledger_coreledger_merge, execute_global_apex_sovereign_and_account_orchestrator, execute_sa_treasury_transfer_300b, execute_20k_eur_zaheer_sheik_wise_sepa_barclays_treasury, execute_absa_treasury_1b_zar_rosina_mashaba_fnb_omnifinal_mx_t0, execute_pan_pacific_hsbc_hk_to_bofa_e2e_omega_settlement, execute_nature_env_treasury_account_registration, execute_master_transfers_2026_mx_t0_citibank_treasury, execute_investec_nostro_39_5t_eur_vault_registration, fix_outstanding_ledger_cascading, create_citibank_ny_treasury_accounts_nem_kore_maiden, deploy_uae_banks_vault_sync_production, global_vault_sync_replication, retrieve_metrobank_500m_chf_bank_docs_kip_resync_gfo36_sovereign).
