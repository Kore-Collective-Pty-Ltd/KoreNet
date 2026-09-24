# Issued Records Bundle Index

Generated: 2026-04-27

This index lists the safe reporting bundle produced for the requested record groups.

## Bundle Contents

| File | Role |
| --- | --- |
| `docs/reports/issued_records_redacted_inventory_2026-04-27.md` | Redacted operational inventory |
| `docs/reports/issued_records_compliance_checklist_2026-04-27.md` | Review and release checklist |
| `docs/reports/mock_pack_templates_2026-04-27.json` | Non-production validation templates |
| `docs/reports/issued_records_registry_summary_2026-04-27.md` | Scope and source summary |
| `docs/reports/issued_records_hash_registry_2026-04-27.md` | SHA-256 integrity registry |
| `docs/reports/issued_records_bundle_index_2026-04-27.md` | Bundle index and coverage map |
| `docs/reports/issued_records_bundle_wrapper_2026-04-27.rtf` | RTF handoff wrapper |
| `docs/reports/issued_records_extension_playbook_2026-04-27.md` | Safe extension procedure |
| `docs/reports/issued_record_group_scaffold_2026-04-27.md` | Reusable record-group scaffold |
| `docs/reports/issued_records_bundle_changelog_2026-04-27.md` | Running audit log of bundle changes |

## Coverage Map

| Record Group | Included In Inventory | Included In Checklist | Included In Summary | Included In Hash Registry |
| --- | --- | --- | --- | --- |
| Citibank | Yes | Yes | Yes | Yes |
| JPMorgan | Yes | Yes | Yes | Yes |
| Australia grant/vault-only | Yes | Yes | Yes | Yes |
| KoreNet Internal Ledger | Yes | Yes | Yes | Yes |
| All Central Banks Grants | Yes | Yes | Yes | Yes |
| Africa - SARB & ACB | Yes | Yes | Yes | Yes |
| Europe - ECB | Yes | Yes | Yes | Yes |
| Americas - Federal Reserve | Yes | Yes | Yes | Yes |
| Asia-Pacific - BOC Hong Kong | Yes | Yes | Yes | Yes |

## Handling Notes

- Treat this bundle as reporting-only output.
- Use the hash registry to detect post-generation drift.
- Keep any underlying source artifacts under separate controlled custody.
- Refresh the registry files after any bundle edit.
