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
- The combined refresh-and-verify tasks call the bundle script directly, so they avoid shell quoting issues from chained PowerShell commands.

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