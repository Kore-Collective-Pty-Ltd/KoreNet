# Issued Records Compliance Checklist

Generated: 2026-04-27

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

## Release Gate

- [ ] Inventory reviewed by operations owner.
- [ ] Redaction reviewed by compliance owner.
- [ ] Custody hashes recorded.
- [ ] External distribution package, if any, contains only approved redacted outputs.