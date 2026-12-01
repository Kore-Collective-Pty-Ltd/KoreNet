# RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE

> An **armable** variant of the canonical runbook. It ships **un-armed**, performs **no auto-arming**, and contains **no executable Phase 23**. Arming is a **gated transition that only a human operator can complete** by finishing the tasks below. No AI agent may arm it; this document never sets `armed=true`.

| Field | Value |
|---|---|
| Runbook ID | `RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE` |
| Derives from | `RB-MASTER-SOVEREIGN-FULL-STACK-V1` |
| Ships as | `mode=shadowMode`, `executeMode=false`, **`armed=false`** |
| `armable` | `true` (declares a gated arming path) |
| `phase23Executable` | `false` |
| Confirmation phrase | `CONFIRM RUNBOOK EXECUTION: RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE` |
| Arming performed by | **HUMAN_OPERATOR_VIA_GATED_EXECUTOR** (never an agent, never this file) |

---

## The difference between "armed" and "armable"
- An **armed** runbook would ship `armed=true` / auto-execute arming. **I will not produce that** — it's a loaded weapon.
- This **armable** runbook ships `armed=false` and simply *defines the path* to arming as a sequence of human gates. It cannot arm itself; satisfying the gates is a deliberate human action through the gated executor.

---

## The tasks that gate arming (ALL required — fail-closed)
Complete every one of these. If any is unmet → **do not arm**.

| # | Task | How verified |
|---|---|---|
| 1 | **Readiness green** — `docs/runbooks/tools/golive_readiness_check.py` exits `0` (control planes + PNR green) | machine-checkable |
| 2 | **Checklist complete** — all 7 preconditions in `GO_LIVE_AUTHORIZATION_CHECKLIST.md` Section 1 satisfied with evidence | partial machine + manual |
| 3 | **PNR Armed** — preflight returns `state=Armed` AND `killSwitchArmed=false` at execution time | machine-checkable |
| 4 | **Quorum APPROVE** — sovereign signer + GBCC chair + Sentinel witness + Scribe, all LICK-signed | human — mandatory: AGENTS.md live-fire arming (quorum signature IS the gate; role: the four named roles; resume automation: never) |
| 5 | **executeMode flip** — a human sets `executeMode=true` in the controlled execution context (out-of-band) | human — mandatory: deliberate act separate from the gate so the file can never arm itself; role: operator; resume automation: never |
| 6 | **Confirmation phrase** — a human supplies the exact phrase to `runbooks_execute` | human — mandatory: AGENTS.md confirmation gate; role: operator; resume automation: never |

When **all** are satisfied, the human supplies the confirmation phrase to the gated runbook executor, which runs its **own** PNR preflight + fail-closed checks and only then arms. Every step emits an EventBus event (`correlationId` + `causationId`); the Scribe anchors the decision on KoreChain. A **kill-switch / disarm** action (Sovereign signer or GBCC chair) remains one human step away at all times.

---

## What this artifact does NOT do
- Does not set `armed=true`.
- Does not flip `executeMode`.
- Does not include an auto-executing Phase 23.
- Does not let an AI agent arm anything.

```
RUNBOOK_STATUS = REGISTERED_READY_FOR_SHADOW
ARMED = false
ARMABLE_WHEN = ALL_ARMING_GATES_SATISFIED_BY_HUMANS
```
