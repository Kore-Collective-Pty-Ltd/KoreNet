# System Toggles Matrix — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Shadow mode: this matrix is **read-only**. Enabling any live-fire toggle requires a separate GO-LIVE quorum + confirmation phrase + healthy PNR gate. This runbook NEVER arms.

| Toggle | Meaning | Shadow default | Live-fire? | Gate to change |
|---|---|---|---|---|
| `shadowMode` | observational only | **true** | n/a | locked true in this runbook |
| `failClosed` | refuse on any error | **true** | safety | must remain true |
| `killSwitch` | global halt | `false` (not armed) | yes | GO-LIVE quorum only |
| `atomicSettlement` | DvP atomic settle | `false` | yes | GO-LIVE quorum |
| `autoFailover` | auto rail/bank failover | `false` | yes | GO-LIVE quorum |
| `selfHealing` | auto-remediation | `false` | yes | GO-LIVE quorum |
| `cardAuthorisation` | live card auth approvals | `false` | yes | GO-LIVE quorum |
| `tradingExecution` | live trade execution | `false` | yes | GO-LIVE quorum |
| `meshRouting` | live mesh route changes | `false` | yes | GO-LIVE quorum |

## Rules
- No toggle in the "yes" live-fire column may be enabled by `RB-MASTER-SOVEREIGN-FULL-STACK-V1`.
- `shadowMode=true` and `failClosed=true` are invariants for this runbook.
- Any change to a live-fire toggle is itself a state-changing, gated runbook operation.
