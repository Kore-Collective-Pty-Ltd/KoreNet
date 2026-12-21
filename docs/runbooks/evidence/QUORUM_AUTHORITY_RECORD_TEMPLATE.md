# Quorum Authority Record — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Template. Records the operator-quorum that authorised **registration** (not arming).

| Field | Value |
|---|---|
| runbookId | `RB-MASTER-SOVEREIGN-FULL-STACK-V1` |
| correlationId | `RB-MSF-V1-{uuid}` |
| authorityScope | `REGISTRATION_SHADOW_ONLY` |
| arming | `NOT AUTHORISED BY THIS RECORD` |

## Quorum members
| Role | AAD ID | LICK signature | Vote | Timestamp |
|---|---|---|---|---|
| Sovereign signer | | | APPROVE/REJECT | |
| GBCC chair | | | | |
| Sentinel witness | | | | |
| Scribe (record keeper) | | | | |

## Decision
- Quorum threshold met: `[ ] yes / [ ] no`
- Decision: `REGISTERED_READY_FOR_SHADOW`
- **Arming authority:** withheld — requires separate, explicit GO-LIVE quorum + `CONFIRM RUNBOOK EXECUTION` phrase + healthy PNR gate.

> This record authorises shadow registration only. It does **not** arm, and does **not** permit Phase 23.
