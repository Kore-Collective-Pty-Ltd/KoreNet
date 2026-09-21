# Evidence Snapshot — Spartan Global Inc references in KoreNet code base

- **Captured (UTC):** 2026-09-13T08:24:06Z
- **Repository:** Kore-Collective-Pty-Ltd/KoreNet
- **Baseline commit (origin/main):** `b2910e2219b081089ce3f4502840a9df5f171558`
- **Purpose:** preserve the pre-change state of third-party entity references
  in application code prior to restoring `Kore Collective Pty Ltd`.
- **Scope:** application code only. Transaction artifacts are PARKED and UNMODIFIED.

## Code sites present at baseline

| File | Line | Content at baseline |
|---|---|---|
| `CardManagementPortal.Module/wwwroot/banking.html` | 378 | `accountHolder: 'Spartan Global Inc',` |
| `KoreNet.API/Controllers/VaultPairingInitializationController.cs` | 121 | `EntityName = request.EntityName ?? "Spartan Global Inc",` |
| `KoreNet.API/Services/LickFundDissolutionService.cs` | 74 | `BeneficiaryRef = "Spartan Global Inc",` |
| `KoreNet.API/Services/LickFundDissolutionService.cs` | 106 | `Field70 = $"LICK Dissolution\nRef: Spartan Global Inc\nTxn: {string.Join(", ", command.TransactionIds)}\nAuth: {command.AuthorizedBy}",` |
| `KoreNet.API/Services/LickFundDissolutionService.cs` | 218 | `beneficiaryRef = "Spartan Global Inc"` |

**Total code sites:** 5 across 3 files.

## File integrity (SHA-256 of baseline blob)

| File | SHA-256 of `origin/main` blob |
|---|---|
| `CardManagementPortal.Module/wwwroot/banking.html` | `76079491bef24111f2cbb048bc340de454ffec229d67aa7127f02faa9f057d1c` |
| `KoreNet.API/Controllers/VaultPairingInitializationController.cs` | `da17286995edd6bcd91c59c74a1f6cffd8bb3dc1a4fb49cafe27aa4aefe23cdd` |
| `KoreNet.API/Services/LickFundDissolutionService.cs` | `4c57e661edaf1d6ddb0638a9d32a0a7658e17b5dac7cc4566f3076adc63995ff` |

## Parked artifacts — inventory only, NOT modified

Recorded for the record. No file below was renamed, edited, moved or deleted.

| File | Occurrences |
|---|---|
| `Transfers/Nusantara_to_Spartan_Treasury_1_5B_EUR_20251010.md` | 50 |
| `Transfers/Spartan_to_FedFinancial_500M_20251010.md` | 45 |
| `output/spartan_vault_pairing_results_20251202_153915.json` | 30 |
| `execute_media_law_group_9m_spartan_jpmorgan_swift_send.py` | 24 |
| `generate_89m_swift_mx_comprehensive_pdf_pack.py` | 14 |
| `create_hamilton_reserve_spartan_vault_comprehensive.py` | 13 |
| `execute_hamilton_30b_payment_comprehensive.py` | 12 |
| `global_payments_data.json` | 12 |
| `global_payments_reexecution_20260220_111741/global_reexecution_summary_20260220_111741.json` | 12 |
| `server_side_register_spartan.sh` | 12 |
| `execute_50b_spartan_jpm_to_emirates_nbd_common_escrow.py` | 11 |
| `execute_spartan_global_jpm_fed_treasury_registration.py` | 11 |
| `AFRA.Module/wwwroot/data/directory.json` | 10 |
| `docs/kyc/spartan_global/barclays_registration_results.json` | 10 |
| `execute_all_requested_forced_credits.py` | 10 |
| `register_spartan_global_barclays_elite.py` | 10 |
| `retrieve_spartan_barclays_account.py` | 10 |
| `docs/vaults/global_inventory/spartan_global_barclays_vault_20251115.json` | 9 |
| `pair_and_initialize_spartan_barclays.py` | 9 |
| `spartan_jpmorgan_transfer_confirmation_1764771179.json` | 9 |
| `execute_bofa_rollback_settlement_220b.py` | 8 |
| `register_spartan_simple.py` | 8 |
| `register_spartan_with_pairing.py` | 8 |
| `Wells_Fargo_UBS_Spartan_Kilimanjaro_20251113_fc2ddcb8.json` | 7 |
| `Wells_Fargo_UBS_Spartan_Kilimanjaro_20251113_fc2ddcb8_APPROVED.json` | 7 |
| `execute_spartan_vault_pairing_initialization.py` | 7 |
| `execute_wells_fargo_to_ubs_spartan_kilimanjaro.py` | 7 |
| `_sp_migration_report.json` | 6 |
| `execute_spartan_jpmorgan_swift_mx_transfer.py` | 6 |
| `LICK_DISSOLUTION_COMPREHENSIVE_REPORT.md` | 5 |
| `direct_pair_and_init.py` | 5 |
| `execute_comprehensive_forced_credits_batch.py` | 5 |
| `generate_89768m_swift_mx_kip_pack.py` | 5 |
| `register_spartan_barclays_authenticated.py` | 5 |
| `register_spartan_barclays_grpc.py` | 5 |
| `update_spartan_barclays_sort_code.py` | 5 |
| `_extracted_crm_data.json` | 4 |
| `create_spartan_global_jpmorgan_vault.py` | 4 |
| `generate_spartan_confirmation_letter.py` | 4 |
| `media_law_group_9m_spartan_jpmorgan_results_20251126_143339.json` | 4 |
| `register_bank_account_api.py` | 4 |
| `apply_treasury_omnivision_enforcement_global.py` | 3 |
| `docs/overdraft_activations/all_overdrafts_activation_results_20251213_002257.json` | 3 |
| `generate_bofa_rollback_comprehensive_pdf.py` | 3 |
| `Confirmations/BofA_FedFinancial_Wire_Confirmation_220B_20251010.txt` | 2 |
| `Global_Visibility_Lift_Audit_1763028593.json` | 2 |
| `Receipts/FedFinancial_Account_Receipt_220B_20251010.md` | 2 |
| `Transfers/BofA_to_FedFinancial_Transfer_220B_20251010.md` | 2 |
| `assign_jpm_bank_officer_dean_fuentes.py` | 2 |
| `docs/comprehensive_package/README.md` | 2 |
| `docs/comprehensive_package/bank_account_complete_manifest.json` | 2 |
| `docs/reports/issued_records_redacted_inventory_2026-04-27.md` | 2 |
| `docs/reports/issued_records_redacted_inventory_2026-04-28.md` | 2 |
| `execute_fidelity_boa_forced_credits.py` | 2 |
| `execute_global_maximum_enhancement_deployment.py` | 2 |
| `execute_global_sync.py` | 2 |
| `generate_bank_confirmation_pdfs.py` | 2 |
| `global_visibility_reports/unified_dataset_20251129_201817.json` | 2 |
| `global_visibility_reports/unified_dataset_20251129_230115.json` | 2 |
| `global_visibility_reports/unified_dataset_20251130_024854.json` | 2 |
| `global_visibility_reports/unified_dataset_20251130_052243.json` | 2 |
| `global_visibility_reports/unified_dataset_20251130_092735.json` | 2 |
| `global_visibility_reports/unified_dataset_20251130_093433.json` | 2 |
| `hamilton_reserve_proof_of_funds_20260327_171053/hamilton_reserve_manifest_20260327_171053.json` | 2 |
| `omega_infinity_pp_full_output/unified_dataset_20251203_053738.json` | 2 |
| `production_audit_2025_10_17/KIP_COMPREHENSIVE_PACK_KORE-TXN-20251017-F01757C0.txt` | 2 |
| `Scripts/full_resync_force_post_gfo.py` | 1 |
| `bic_directory_raw.json` | 1 |
| `calculate_gb_iban.py` | 1 |
| `docs/cards/koreone_black_series_issuance_20251117_123639.json` | 1 |
| `docs/kyc/spartan_global/cis.json` | 1 |
| `docs/reports/issued_records_compliance_checklist_2026-04-27.md` | 1 |
| `docs/reports/issued_records_compliance_checklist_2026-04-28.md` | 1 |
| `execute_comprehensive_global_operations.py` | 1 |
| `execute_khadja_perfumes_emirates_islamic_force_credit.py` | 1 |
| `execute_omega_ultra_prime_infinity_plus_plus.py` | 1 |
| `generate_coreledger_transaction_history_30days.py` | 1 |
| `generate_hamilton_reserve_blackscreen_proof_of_funds.py` | 1 |
| `generate_jpmorgan_collateral_ledger.py` | 1 |
| `hamilton_reserve_proof_of_funds_20260328_015519/hamilton_reserve_manifest_20260328_015519.json` | 1 |
| `hamilton_reserve_proof_of_funds_20260328_015539/hamilton_reserve_manifest_20260328_015539.json` | 1 |
| `hamilton_reserve_proof_of_funds_20260328_015852/hamilton_reserve_manifest_20260328_015852.json` | 1 |
| `issue_cards_in_cluster.sh` | 1 |
| `issue_koreone_black_cards_production.py` | 1 |
| `kore_collective_kyc_comprehensive.json` | 1 |
| `pacs008_SPG-JPM-1764771179_1764771179.xml` | 1 |
| `scripts/full_resync_force_post_gfo.py` | 1 |
| `tests/hardcoded_credential_baseline.txt` | 1 |

**Total parked files:** 88, **total occurrences:** 517.
