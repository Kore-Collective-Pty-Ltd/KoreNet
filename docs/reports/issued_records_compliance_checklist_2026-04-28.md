﻿# Issued Records Compliance Checklist

Generated: 2026-04-28

Purpose: verify presence, custody, and traceability of the requested record groups without modifying the underlying source artifacts.

## Global Checks

- [ ] Confirm the source file set is read-only for this review cycle.
- [ ] Record storage locations for every underlying artifact outside this checklist.
- [ ] Record cryptographic hashes for each underlying artifact in a separate controlled registry.
- [ ] Confirm that any sharing output is redacted and excludes bank account data, signatures, and full document bodies.
- [ ] Confirm that references in downstream reports point to existing workspace artifacts only.

## Citibank

- [ ] Verify vault anchor exists in `all_vaults.json`.
- [ ] Verify routing anchor exists in `activate_capitec_business_credit_line_omniversal.py`.
- [ ] Verify at least one linked artifact exists under `100m_usdt_erc20_proofs_20251226/` or another controlled source folder.
- [ ] Capture file hashes for all source artifacts in the custody registry.
- [ ] Verify no new Citibank document pack was generated during this review.

## JPMorgan

- [ ] Verify vault anchor exists in `all_vaults.json`.
- [ ] Verify routing anchor exists in `activate_capitec_business_credit_line_omniversal.py`.
- [ ] Verify operational release anchor exists in `5b_dtc_comprehensive_release_results.json`.
- [ ] Capture file hashes for all source artifacts in the custody registry.
- [ ] Verify no new JPMorgan document pack was generated during this review.

## Australia

- [ ] Verify Australia vault anchor exists in `all_vaults.json`.
- [ ] Verify Australia bank routing anchor exists in `activate_capitec_business_credit_line_omniversal.py`.
- [ ] Verify grant-system anchors exist in `run_grant_packs.py` and `src/KoreNet.TreasuryGrant/`.
- [ ] Confirm the Australia line is limited to grant and vault-pack scope only.
- [ ] Verify no NCD or settlement-document generation was performed for the Australia line during this review.

## KoreNet Internal Ledger

- [ ] Confirm the seed-sync anchor exists at `_seed_sync_tables.py`.
- [ ] Confirm the verify-seed anchor exists at `_verify_seed.py`.
- [ ] Confirm no new instrument or issuance document was generated for this group during this review.
- [ ] Confirm this record group is classified as internal operational reporting only.

## All Central Banks Grants

- [ ] Verify grant runner anchor exists at `run_grant_packs.py`.
- [ ] Verify grant model anchor exists in `src/KoreNet.TreasuryGrant/Models/TreasuryGrantModels.cs`.
- [ ] Verify grant engine anchor exists in `src/KoreNet.TreasuryGrant/Engines/DevelopmentGrantEngine.cs`.
- [ ] Confirm no central bank certificate, sovereign grant binder, or settlement document was generated during this review.
- [ ] Confirm this record group is classified as grant-only scope.

## Africa  -  SARB & ACB

- [ ] Verify ACB licensing anchor exists at `African_Central_Bank_(ACB)_Banking_License_1774554689.json`.
- [ ] Verify SARB validation anchor exists at `sasfin_sarb_insertion_validation.json`.
- [ ] Verify SARB generation anchor exists at `generate_sarb_banking_license_certificates_pdf.py`.
- [ ] Confirm no SARB certificate, ACB banking license document, or settlement instrument was generated during this review.
- [ ] Confirm this record group is classified as grant-only scope.

## Europe  -  ECB

- [ ] Verify ECB/Fed clearance result anchor exists at `ecb_fed_clearance_result_20260106_161525.json`.
- [ ] Verify ECB clearance generation anchor exists at `generate_ecb_fed_clearance_pdfs.py`.
- [ ] Confirm no ECB clearance certificate or settlement document was generated during this review.
- [ ] Confirm this record group is classified as grant-only scope.

## Americas  -  Federal Reserve

- [ ] Verify Fed/ECB clearance result anchor exists at `ecb_fed_clearance_result_20260106_161525.json`.
- [ ] Verify Fed treasury registration anchor exists at `execute_spartan_global_jpm_fed_treasury_registration.py`.
- [ ] Confirm no Federal Reserve clearance certificate or settlement document was generated during this review.
- [ ] Confirm this record group is classified as grant-only scope.

## Asia-Pacific  -  BOC Hong Kong

- [ ] Verify BOC MSTAR HK credit line anchor exists at `activate_boc_mstar_hk_1b_usd_credit_line.py`.
- [ ] Verify vault inventory anchor exists at `all_vaults.json`.
- [ ] Confirm no BOC certificate, credit line document, or settlement instrument was generated during this review.
- [ ] Confirm this record group is classified as grant-only scope.

## Release Gate

- [ ] Inventory reviewed by operations owner.
- [ ] Redaction reviewed by compliance owner.
- [ ] Custody hashes recorded.
- [ ] External distribution package, if any, contains only approved redacted outputs.