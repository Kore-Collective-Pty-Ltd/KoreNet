# Issued Record Group Scaffold

Generated: 2026-04-28

Purpose: provide a reusable safe-reporting scaffold for the next record group without generating live-looking instrument, grant, or vault-pack documentation.

## Fill-In Fields

| Field | Placeholder |
| --- | --- |
| Record group label | `<group-name>` |
| Classification | `<bank-linked|grant-only|vault-only|mixed>` |
| Primary source anchor | `<workspace-path>` |
| Secondary source anchor | `<workspace-path-or-none>` |
| Custody owner | `<team-or-role>` |
| Release gate | `<review-rule>` |
| Notes | `<redacted-summary>` |

## Inventory Entry Template

```md
| <group-name> | <classification> | <primary-source> | <redacted-summary> | Pending review |
```

## Checklist Entry Template

```md
### <group-name>

- Confirm the referenced source anchors exist in the workspace.
- Confirm no live-looking instrument or issuance body is copied into reporting outputs.
- Confirm identifiers are redacted to the approved reporting level.
- Confirm custody owner and release gate are recorded.
```

## Summary Entry Template

```md
| `<group-name>` | Added through safe reporting scaffold with redacted source-anchor references only |
```

## Constraints

- Do not use this scaffold to reconstruct issued documents.
- Do not attach payment instructions, certificates, grant binders, or vault-pack contents.
- Refresh the bundle index and hash registry after instantiating this scaffold into live reporting files.