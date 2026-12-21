# Scale-Control Instructions

Owner directive (SCRIPTS remediation): no script may scale down, suspend,
decommission or reclaim running infrastructure on its own authority. Any
scale-down / suspend / delete path must cite an **authenticated human
instruction artifact** stored in this directory.

- Scale-up, recovery and restore-from-zero paths need no instruction — they
  increase capacity and remain un-gated beyond the runbook's normal gates.
- Scale-to-zero, idle suspension, cron-based suspension, and cost-schedule
  shutdowns are **removed** — they may not be re-introduced by script.
- Destructive cleanup of resources that are *provably* orphaned still requires
  an instruction artifact: "no consumer found" is a runtime check, not an
  authority.

## Instruction artifact

One JSON file per instruction: `<instructionId>.json` conforming to
`schema.json` in this directory. Required fields:

| Field | Rule |
|---|---|
| `schemaVersion` | `1` |
| `instructionId` | `SCALE-[A-Z0-9-]+`, must equal the filename stem |
| `issuedBy` | Object with the human issuer's identity (`upn`/`objectId`/`name`) |
| `issuedAtUtc` | ISO-8601 issue time |
| `expiresAtUtc` | ISO-8601 expiry; expired instructions fail closed |
| `action` | One of `suspend`, `scale-down`, `decommission`, `reclaim` |
| `targets` | Non-empty list of `{kind, namespace, name}` — `name: "*"` allowed only with `kind` + `namespace` scoped |
| `approval` | `{method, reference}` — the upstream authority (e.g. signed approval envelope id, change-request id, owner instruction reference) |

Scripts validate the artifact fail-closed via
`Scripts/scale_instruction_gate.py` (Python) or
`Scripts/lib/ScaleInstructionGate.ps1` (PowerShell). A missing file, schema
violation, expiry, action mismatch or target outside the instruction's scope
all refuse execution.

## Example

See `SCALE-EXAMPLE-001.json`. It is an inert example targeting a fictional
namespace; copy it as a template for real instructions.
