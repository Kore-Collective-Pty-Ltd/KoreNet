﻿# Issued Records Bundle Changelog

Generated: 2026-04-28

Purpose: provide a running audit log of additions and changes to the issued-records safe-reporting bundle. Each entry records the session date, a description of what changed, and which files were affected.

## Format

Each entry has the form:

```
### {date}  -  {brief description}

Files affected:
- {relative-path}

Details:
{one or two sentences describing the change}
```

---

## Entries

### 2026-04-28  -  Initial bundle creation

Files affected:
- `docs/reports/issued_records_redacted_inventory_2026-04-28.md`
- `docs/reports/issued_records_compliance_checklist_2026-04-28.md`
- `docs/reports/mock_pack_templates_2026-04-28.json`
- `docs/reports/issued_records_registry_summary_2026-04-28.md`
- `docs/reports/issued_records_hash_registry_2026-04-28.md`
- `docs/reports/issued_records_bundle_index_2026-04-28.md`
- `docs/reports/issued_records_bundle_wrapper_2026-04-28.rtf`
- `docs/reports/issued_records_extension_playbook_2026-04-28.md`
- `ops/generate_issued_records_bundle.ps1`

Details:
Safe reporting bundle created for three record groups (Citibank, JPMorgan, Australia grant/vault-only). Includes redacted inventory, compliance checklist, mock templates, registry summary, SHA-256 hash registry, bundle index, RTF wrapper, and extension playbook.

### 2026-04-28  -  Scaffold artifact and automation expansion

Files affected:
- `docs/reports/issued_record_group_scaffold_2026-04-28.md`
- `ops/generate_issued_records_bundle.ps1`
- `.vscode/tasks.json`
- `docs/reports/issued_records_extension_playbook_2026-04-28.md`

Details:
Added reusable record-group scaffold template. Extended bundle automation with `-ShowDrift` context window, `-RefreshThenVerify` combined mode, and additional VS Code tasks for prompt-based date entry and drift inspection.

### 2026-04-28  -  KoreNet Internal Ledger group, strict and drift-archive modes

Files affected:
- `docs/reports/issued_records_redacted_inventory_2026-04-28.md`
- `docs/reports/issued_records_compliance_checklist_2026-04-28.md`
- `docs/reports/issued_records_registry_summary_2026-04-28.md`
- `docs/reports/issued_records_bundle_index_2026-04-28.md`
- `ops/generate_issued_records_bundle.ps1`
- `.vscode/tasks.json`
- `docs/reports/issued_records_extension_playbook_2026-04-28.md`

Details:
Instantiated the scaffold for a new internal operational record group (KoreNet Internal Ledger) using `_seed_sync_tables.py` as source anchor. Added `-Strict` pre-flight mode (structured missing-file check before any operation), `-DriftOutputPath` parameter (auto-archives drift JSON when verification fails), and two new VS Code tasks (`verify-issued-records-bundle-strict`, `verify-issued-records-bundle-drift-output`). Source anchor count increased from 6 to 7.

### 2026-04-28  -  Changelog artifact, -WhatIf and -Lint modes

Files affected:
- `docs/reports/issued_records_bundle_changelog_2026-04-28.md`
- `ops/generate_issued_records_bundle.ps1`
- `.vscode/tasks.json`
- `docs/reports/issued_records_extension_playbook_2026-04-28.md`

Details:
Added this changelog as a hashed bundle artifact. Extended script with `-WhatIf` dry-run mode (lists what would be written without writing) and `-Lint` mode (scans non-scaffold bundle files for leftover scaffold placeholder strings). Added corresponding VS Code tasks.

### 2026-04-28  -  All Central Banks Grants record group added

Files affected:
- `docs/reports/issued_records_redacted_inventory_2026-04-28.md`
- `docs/reports/issued_records_compliance_checklist_2026-04-28.md`
- `docs/reports/issued_records_registry_summary_2026-04-28.md`
- `docs/reports/issued_records_bundle_index_2026-04-28.md`

Details:
Added All Central Banks Grants as a new grant-only record group using `run_grant_packs.py`, `TreasuryGrantModels.cs`, `DevelopmentGrantEngine.cs`, and `all_vaults.json` as source anchors. Record group count increased from 4 to 5.

### 2026-04-28  -  Regional central bank grant groups added (Africa, Europe, Americas, Asia-Pacific)

Files affected:
- `docs/reports/issued_records_redacted_inventory_2026-04-28.md`
- `docs/reports/issued_records_compliance_checklist_2026-04-28.md`
- `docs/reports/issued_records_registry_summary_2026-04-28.md`
- `docs/reports/issued_records_bundle_index_2026-04-28.md`

Details:
Added four regional grant-only record groups (Africa  -  SARB & ACB, Europe  -  ECB, Americas  -  Federal Reserve, Asia-Pacific  -  BOC Hong Kong), each anchored to existing workspace files. Record group count increased from 5 to 9; central bank grant-only group count increased from 1 to 5.

### 2026-04-28  -  Bundle rolled from 2026-04-27 to 2026-04-28 (Runbook 2)

Files affected:
- `docs/reports/issued_record_group_scaffold_2026-04-28.md`
- `docs/reports/issued_records_bundle_changelog_2026-04-28.md`
- `docs/reports/issued_records_bundle_index_2026-04-28.md`
- `docs/reports/issued_records_bundle_wrapper_2026-04-28.rtf`
- `docs/reports/issued_records_compliance_checklist_2026-04-28.md`
- `docs/reports/issued_records_extension_playbook_2026-04-28.md`
- `docs/reports/issued_records_hash_registry_2026-04-28.md`
- `docs/reports/issued_records_redacted_inventory_2026-04-28.md`
- `docs/reports/issued_records_registry_summary_2026-04-28.md`
- `docs/reports/mock_pack_templates_2026-04-28.json`
- `ops/generate_issued_records_bundle.ps1`
- `.vscode/tasks.json`

Details:
Executed Runbook 2 - all 10 bundle artifacts copied from 2026-04-27, Generated headers and internal date references updated, script BundleDate default advanced to 2026-04-28, tasks.json updated (13 references). PreFlight AllPassed=true; RefreshThenVerify Verified=true Drift=[].

## Constraints

- Only safe reporting artifacts are recorded here.
- No financial instrument bodies, grant packs, vault packs, or settlement documents are referenced beyond their source-anchor paths.
