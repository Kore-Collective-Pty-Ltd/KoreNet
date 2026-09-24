# Issued Records Extension Playbook

Generated: 2026-04-27

Purpose: extend the issued-records reporting pattern to additional banks or record groups without generating live-looking instrument, grant, or vault-pack documentation.

## Safe Extension Rules

1. Start from source anchors, not from historical output packs.
2. Limit outputs to reporting artifacts such as inventories, checklists, indexes, wrappers, and integrity registries.
3. Redact operational identifiers unless they are already present in the approved reporting pattern.
4. Do not recreate term sheets, grant binders, certificates, vault packs, or payment instructions.
5. Recompute the hash registry after every report change.

## Minimal Artifact Set For A New Record Group

| Artifact | Required | Purpose |
| --- | --- | --- |
| Redacted inventory entry | Yes | Capture the existence and classification of the record group |
| Compliance checklist entry | Yes | Define custody and release checks |
| Bundle index update | Yes | Track bundle coverage |
| Hash registry refresh | Yes | Record integrity for sources and outputs |
| RTF wrapper refresh | Recommended | Keep the bundle handoff package aligned |

## Suggested Workflow

1. Confirm the new record group has a legitimate source anchor in the workspace.
2. Add only redacted, reporting-safe details to the inventory.
3. Add group-specific checklist items for custody, review, and release gating.
4. Update the bundle index and wrapper to reflect coverage.
5. Refresh the hash registry.
6. Run bundle verification and inspect drift output before handoff.
7. Validate markdown or JSON syntax before handoff.

## Automation Shortcuts

- Use `refresh-issued-records-bundle` for the fixed-date April 27 bundle.
- Use `refresh-issued-records-bundle-prompt` to enter a bundle date at runtime.
- Use `refresh-and-verify-issued-records-bundle` to refresh the fixed-date bundle and immediately confirm it.
- Use `refresh-and-verify-issued-records-bundle-prompt` to run the same sequence for a prompted date.
- Use `verify-issued-records-bundle` for a quick pass/fail check.
- Use `verify-issued-records-bundle-drift` to get mismatch counts plus a small surrounding context window for each generated file.
- Use `verify-issued-records-bundle-strict` to pre-flight all required bundle files before any operation; exits with a structured missing-file list if any are absent.
- Use `verify-issued-records-bundle-drift-output` to verify and automatically archive a JSON drift report to `docs/reports/issued_records_drift_report_{date}.json` when verification fails.
- Pass `-DriftOutputPath {path}` directly to the script to write the drift archive to a custom location.
- Use `whatif-issued-records-bundle` to dry-run the script: lists what files *would* be written and which source anchors exist/are missing, without writing anything. Exits 0 always.
- Use `lint-issued-records-bundle` to scan all non-scaffold bundle files for leftover scaffold placeholder strings and validate JSON files parse cleanly. Exits 0 when clean, 1 when issues found.
- Use `summary-issued-records-bundle` to emit a structured JSON status of all 10 bundle files (present/missing, size, last-modified) and all 7 source anchors (present/missing), with bundle date and coverage group count. No file writes. Exits 0.
- Use `validate-sources-issued-records-bundle` to check every source anchor file: JSON files are parsed for syntax errors, `.py` and `.cs` files are confirmed non-empty. Outputs per-file validity with error detail. Exits 0 when all valid, 1 when any fail.
- Use `preflight-issued-records-bundle` to run **Strict + ValidateSources + Lint** in a single pass. Returns a single JSON with `AllPassed`, plus nested `Strict`, `ValidateSources`, and `Lint` stage results. Exits 0 only when all three stages pass. Run this before any release or after any source-anchor edit.
- The combined refresh-and-verify tasks call the bundle script directly, so they avoid shell quoting issues from chained PowerShell commands.

## Operational Runbooks

### Adding a new record group

1. Copy `docs/reports/issued_record_group_scaffold_{date}.md` and fill in the group-specific fields.
2. Add a new row to the **Record Groups** table in `issued_records_redacted_inventory_{date}.md`.
3. Add a corresponding section to `issued_records_compliance_checklist_{date}.md`.
4. Update the group count and summary row in `issued_records_registry_summary_{date}.md`.
5. Update the coverage map in `issued_records_bundle_index_{date}.md` with a new row.
6. Run `preflight-issued-records-bundle` to confirm no placeholders remain and all sources are valid.
7. Run `refresh-issued-records-bundle` to regenerate the hash registry and bundle index with updated hashes.
8. Run `verify-issued-records-bundle` to confirm `Verified: true` and `Drift: []`.
9. Add a changelog entry in `issued_records_bundle_changelog_{date}.md` describing the new group.

### Rolling the bundle to a new date

1. Copy all `*_2026-04-27.*` files in `docs/reports/` to `*_{new-date}.*`.
2. Update the `Generated:` header in each copied markdown file.
3. Update `$BundleDate` default in `ops/generate_issued_records_bundle.ps1` to the new date.
4. Update the fixed-date tasks in `.vscode/tasks.json` from `2026-04-27` to `{new-date}`.
5. Run `preflight-issued-records-bundle` with the new date to confirm all files are present and clean.
6. Run `refresh-issued-records-bundle` to regenerate hashes for the new-date bundle.
7. Verify with `verify-issued-records-bundle`.

## Example Source Anchor Types

- vault inventory data
- routing or bank metadata
- workflow summary files
- domain models and workflow engines
- prior reporting-only outputs

## Non-Goals

- reconstructing issued instruments
- generating sovereign grant paperwork
- producing vault-pack artifacts
- embedding unrestricted source bodies in reporting outputs