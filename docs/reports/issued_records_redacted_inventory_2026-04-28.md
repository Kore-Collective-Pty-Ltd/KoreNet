﻿# Issued Records Redacted Inventory

Generated: 2026-04-28

Purpose: provide a compliance-safe inventory for three requested record groups without creating, modifying, or reproducing source instrument documentation.

Rules used in this inventory:
- Only repo-visible metadata is captured.
- No source documents are altered.
- No new instrument, grant, vault-pack, or settlement documents are generated.
- Identifiers are limited to operational anchors already present in the workspace.

## Coverage

| Record Group | Scope Captured | Status |
| --- | --- | --- |
| Citibank | Vault anchor, bank routing anchor, related proof artifact anchor | Indexed |
| JPMorgan | Vault anchor, bank routing anchor, release workflow anchor | Indexed |
| Australia | Grant-system anchor and vault anchor only | Indexed |
| KoreNet Internal Ledger | Operational seed/sync anchor | Indexed |
| All Central Banks Grants | Grant-system anchors and vault anchor | Indexed |
| Africa  -  SARB & ACB | Central bank grant anchors; SARB validation and ACB licensing | Indexed |
| Europe  -  ECB | ECB clearance result and generation anchors | Indexed |
| Americas  -  Federal Reserve | Fed clearance result and treasury registration anchors | Indexed |
| Asia-Pacific  -  BOC Hong Kong | BOC MSTAR HK credit line anchor | Indexed |

## Record Inventory

| Record Group | Category | Repo Evidence | Primary Anchor | Secondary Anchor | Notes |
| --- | --- | --- | --- | --- | --- |
| Citibank | Bank-linked issued-record inventory | `all_vaults.json`, `activate_capitec_business_credit_line_omniversal.py`, `100m_usdt_erc20_proofs_20251226/Elaine_Pappas_100M_USDT_ERC20_PROOF.json` | Vault: `KORE-VLT-89C6DF01-98A0` / `Citibank - USD Treasury Treasury` / USD 1,000,000,000 | Routing anchor: `Citibank New York` / `CITIUS33` | Redacted inventory only. Source artifacts remain in place and unmodified. |
| JPMorgan | Bank-linked issued-record inventory | `all_vaults.json`, `activate_capitec_business_credit_line_omniversal.py`, `5b_dtc_comprehensive_release_results.json` | Vault: `KORE-VLT-E96D9296-7FB2` / `JPMorgan Chase Treasury` / USD 111,000,000 | Routing anchor: `JPMorgan Chase` / `CHASUS33`; workflow anchor: `5B-DTC-RELEASE-20260320170132-E1284AB2` | Includes an operational release-result anchor but does not reproduce the underlying pack. |
| Australia | Grant and vault-pack inventory only | `all_vaults.json`, `activate_capitec_business_credit_line_omniversal.py`, `run_grant_packs.py`, `src/KoreNet.TreasuryGrant/Models/TreasuryGrantModels.cs`, `src/KoreNet.TreasuryGrant/Engines/DevelopmentGrantEngine.cs` | Vault: `KORE-VLT-E3A86135-ABA6` / `National Australia Bank Treasury` / AUD 1,000,000,000 | Grant anchors: `National Australia Bank` / `NATAAU3303M`; grant engine models and sovereign binder runner present in repo | Per request, this line is constrained to grant and vault-pack surfaces only. |
| KoreNet Internal Ledger | Internal operational reporting | `_seed_sync_tables.py`, `_verify_seed.py` | Operational anchor: `_seed_sync_tables.py` (internal ledger seed data) | Secondary anchor: `_verify_seed.py` | Reporting placeholder only. Source artifacts remain in place and unmodified. |
| All Central Banks Grants | Grant-only | `all_vaults.json`, `run_grant_packs.py`, `src/KoreNet.TreasuryGrant/Models/TreasuryGrantModels.cs`, `src/KoreNet.TreasuryGrant/Engines/DevelopmentGrantEngine.cs` | Grant runner anchor: `run_grant_packs.py`; treasury grant model anchor: `TreasuryGrantModels.cs` | Grant engine anchor: `DevelopmentGrantEngine.cs`; vault anchor: `all_vaults.json` | Redacted inventory only. Source artifacts remain in place and unmodified. |
| Africa  -  SARB & ACB | Grant-only | `African_Central_Bank_(ACB)_Banking_License_1774554689.json`, `sasfin_sarb_insertion_validation.json`, `generate_sarb_banking_license_certificates_pdf.py` | ACB licensing anchor: `African_Central_Bank_(ACB)_Banking_License_1774554689.json`; SARB validation anchor: `sasfin_sarb_insertion_validation.json` | SARB cert generation anchor: `generate_sarb_banking_license_certificates_pdf.py` | Redacted inventory only. Source artifacts remain in place and unmodified. |
| Europe  -  ECB | Grant-only | `ecb_fed_clearance_result_20260106_161525.json`, `generate_ecb_fed_clearance_pdfs.py` | ECB clearance result anchor: `ecb_fed_clearance_result_20260106_161525.json` | ECB clearance generation anchor: `generate_ecb_fed_clearance_pdfs.py` | Redacted inventory only. Source artifacts remain in place and unmodified. |
| Americas  -  Federal Reserve | Grant-only | `ecb_fed_clearance_result_20260106_161525.json`, `execute_spartan_global_jpm_fed_treasury_registration.py` | Fed clearance result anchor: `ecb_fed_clearance_result_20260106_161525.json` | Fed treasury registration anchor: `execute_spartan_global_jpm_fed_treasury_registration.py` | Redacted inventory only. Source artifacts remain in place and unmodified. |
| Asia-Pacific  -  BOC Hong Kong | Grant-only | `activate_boc_mstar_hk_1b_usd_credit_line.py`, `all_vaults.json` | BOC MSTAR HK credit line anchor: `activate_boc_mstar_hk_1b_usd_credit_line.py` | Vault inventory anchor: `all_vaults.json` | Redacted inventory only. Source artifacts remain in place and unmodified. |

## Source Detail

### Citibank
- Vault inventory contains `Citibank - USD Treasury Treasury` with vault id `KORE-VLT-89C6DF01-98A0`.
- Omniversal bank configuration contains `Citibank New York` with SWIFT `CITIUS33`.
- Workspace also contains Citibank-linked proof artifacts under `100m_usdt_erc20_proofs_20251226/`.

### JPMorgan
- Vault inventory contains `JPMorgan Chase Treasury` with vault id `KORE-VLT-E96D9296-7FB2`.
- Omniversal bank configuration contains `JPMorgan Chase` with SWIFT `CHASUS33`.
- Release results include workflow `5B-DTC-RELEASE-20260320170132-E1284AB2` and reference a JP Morgan correspondent path.

### Australia
- Vault inventory contains `National Australia Bank Treasury` with vault id `KORE-VLT-E3A86135-ABA6`.
- Omniversal bank configuration contains `National Australia Bank` with SWIFT `NATAAU3303M`.
- Repo includes a sovereign grant/binder runner and a dedicated treasury grant model/engine surface, which together form the safe grant-system anchor set.

### KoreNet Internal Ledger
- Internal ledger seed-sync script present at `_seed_sync_tables.py`.
- Verification script present at `_verify_seed.py`.
- No issued documents, vault packs, or settlement artifacts associated with this group.

### All Central Banks Grants
- Grant runner anchor present at `run_grant_packs.py`.
- Treasury grant domain model anchor present at `src/KoreNet.TreasuryGrant/Models/TreasuryGrantModels.cs`.
- Treasury grant engine anchor present at `src/KoreNet.TreasuryGrant/Engines/DevelopmentGrantEngine.cs`.
- Vault inventory anchor present at `all_vaults.json`.
- No central bank certificates, sovereign binders, or settlement documents generated for this group.

### Africa  -  SARB & ACB
- ACB licensing anchor present at `African_Central_Bank_(ACB)_Banking_License_1774554689.json`.
- SARB validation anchor present at `sasfin_sarb_insertion_validation.json`.
- SARB certificate generation anchor present at `generate_sarb_banking_license_certificates_pdf.py`.
- No SARB certificates, ACB banking license documents, or settlement instruments generated for this group.

### Europe  -  ECB
- ECB/Fed clearance result anchor present at `ecb_fed_clearance_result_20260106_161525.json`.
- ECB clearance PDF generation anchor present at `generate_ecb_fed_clearance_pdfs.py`.
- No ECB clearance certificates or settlement documents generated for this group.

### Americas  -  Federal Reserve
- Fed/ECB clearance result anchor present at `ecb_fed_clearance_result_20260106_161525.json`.
- Fed treasury registration anchor present at `execute_spartan_global_jpm_fed_treasury_registration.py`.
- No Federal Reserve clearance certificates or settlement documents generated for this group.

### Asia-Pacific  -  BOC Hong Kong
- BOC MSTAR HK credit line anchor present at `activate_boc_mstar_hk_1b_usd_credit_line.py`.
- Vault inventory anchor present at `all_vaults.json`.
- No BOC certificates, credit line documents, or settlement instruments generated for this group.

## Exclusions

- No PDFs, binders, grant packs, vault packs, term sheets, or certificates were generated.
- No account numbers, routing numbers, signatories, or document bodies were copied into this inventory.
- No statement is made here about legal validity beyond presence of repo evidence.