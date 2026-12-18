# Issued Records Registry Summary

Generated: 2026-04-28

This summary consolidates the safe outputs produced for the requested record groups:
- redacted inventory
- compliance checklist
- non-production mock templates
- source-anchor summary
- audit and handoff controls

## Summary Counts

| Item | Count |
| --- | ---: |
| Requested record groups covered | 9 |
| Bank-linked record groups | 2 |
| Australia grant/vault-only record groups | 1 |
| Internal operational ledger record groups | 1 |
| Central banks grant-only record groups | 5 |
| New safe report artifacts created | 8 |

## Source Anchors Used

| Source | Reason Used |
| --- | --- |
| `docs/reports/korenet_contract_inventory_2026-04-26.rtf` | Existing report style and reporting anchor |
| `all_vaults.json` | Vault ids, names, balances, and currencies for Citibank, JPMorgan, and Australia |
| `activate_capitec_business_credit_line_omniversal.py` | Existing bank routing anchors for Citibank, JPMorgan, and National Australia Bank |
| `5b_dtc_comprehensive_release_results.json` | JPMorgan-related operational workflow anchor |
| `run_grant_packs.py` | Existing sovereign grant runner anchor |
| `src/KoreNet.TreasuryGrant/Models/TreasuryGrantModels.cs` | Grant domain model anchor |
| `src/KoreNet.TreasuryGrant/Engines/DevelopmentGrantEngine.cs` | Grant workflow engine anchor |
| `_seed_sync_tables.py` | Internal operational ledger seed-sync anchor for KoreNet Internal Ledger group |

## Output Files

| File | Purpose |
| --- | --- |
| `docs/reports/issued_records_redacted_inventory_2026-04-28.md` | Redacted inventory of the requested record groups |
| `docs/reports/issued_records_compliance_checklist_2026-04-28.md` | Verification checklist for custody, presence, and release gating |
| `docs/reports/mock_pack_templates_2026-04-28.json` | Clearly marked test-only templates for pipeline validation |
| `docs/reports/issued_records_registry_summary_2026-04-28.md` | Summary of sources, scope, and generated safe outputs |
| `docs/reports/issued_records_hash_registry_2026-04-28.md` | SHA-256 registry for source anchors and generated reports |
| `docs/reports/issued_records_bundle_index_2026-04-28.md` | Top-level bundle index for the reporting set |
| `docs/reports/issued_records_bundle_wrapper_2026-04-28.rtf` | Consolidated RTF handoff wrapper for the safe-report set |
| `docs/reports/issued_records_extension_playbook_2026-04-28.md` | Safe procedure for extending the bundle to additional record groups |

## Supporting Automation

| File | Purpose |
| --- | --- |
| `ops/generate_issued_records_bundle.ps1` | Refreshes the hash registry and bundle index for the issued-records bundle |

## Constraints Applied

- No live-looking instrument, grant, or vault-pack documents were created.
- No source artifact bodies were copied into these outputs.
- The Australia line was intentionally limited to grant and vault-pack anchors only.
- The new outputs are reporting artifacts only.