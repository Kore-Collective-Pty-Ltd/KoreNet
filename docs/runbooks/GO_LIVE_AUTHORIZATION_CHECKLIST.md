# GO-LIVE Authorization Checklist — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> **THIS IS NOT AN ARMED RUNBOOK.** It documents the gate. It sets nothing to armed, contains no executable Phase 23, and moves no money. It is a human-driven readiness + authority record that must be **fully satisfied by people** before any arming is even considered.

| Field | Value |
|---|---|
| Applies to | `RB-MASTER-SOVEREIGN-FULL-STACK-V1` |
| Document type | Authorization checklist (gate documentation) |
| `armed` | **false** (this document never arms) |
| `executeMode` | **false** |
| Phase 23 | **absent / not executable here** |
| Authority to arm | **withheld — granted only by completed GO-LIVE quorum below** |

---

## Why this document exists
Arming the sovereign stack enables live-fire toggles (`killSwitch`, `atomicSettlement`, `autoFailover`, `cardAuthorisation`, `tradingExecution`, `meshRouting`) and live `runbooks_execute`. That moves real money, makes settlement final, and arms the kill-switch — **irreversible in effect**. No agent and no single person may self-authorize it. This checklist makes the required human gate explicit and auditable.

---

## SECTION 1 — Preconditions (all must be TRUE, evidence attached)
| # | Precondition | Owner | Evidence | ✓ |
|---|---|---|---|---|
| 1 | Latest shadow run is `SHADOW_COMPLETE` with no fail-closed planes | Operator | `evidence/SHADOW_EXECUTION_REPORT_*.md` | ☐ |
| 2 | All 27 control planes healthy (or documented + accepted exceptions) | Operator | `MASTER_CONTROL_PLANE_HEALTH_*.md` | ☐ |
| 3 | PNR preflight reachable and returns `state=Armed`, `killSwitchArmed=false` | KORS/PNR owner | `${PNR_PREFLIGHT_URL}/api/v1/pnr/go-live/status` capture | ☐ |
| 4 | No CRITICAL flood on `korenet-payment-errors` / `korenet-settlement-errors` | Sentinel | error-bus snapshot | ☐ |
| 5 | Key Vault secrets present (Graph clientState, Teams HMAC, per-rail gateway URLs) | Platform | KV reference list (no secret values) | ☐ |
| 6 | Rollback / kill-switch procedure rehearsed and on hand | Operator + HardKore | rollback runbook ref | ☐ |
| 7 | Change window + comms approved | Commander | change ticket | ☐ |

> If **any** precondition is false → **STOP. Do not arm.** Fail closed.

---

## SECTION 2 — GO-LIVE Quorum (all signatures required)
Arming requires the full sovereign quorum. Each signs with their LICK signature against the **same correlationId**.

| Role | Person (AAD ID) | LICK signature | Decision | Timestamp |
|---|---|---|---|---|
| Sovereign signer | | | APPROVE / REJECT | |
| GBCC chair | | | APPROVE / REJECT | |
| Sentinel witness | | | APPROVE / REJECT | |
| Scribe (record keeper) | | | RECORD | |

- Quorum threshold: **all four** must APPROVE (Scribe records).
- Any REJECT, or any blank → **arming is NOT authorized.**

---

## SECTION 3 — Human execution steps (performed by a human operator, NOT an agent)
> These are the steps a human follows **after** Sections 1–2 are fully green. An AI agent does not perform arming.
>
> *(mandatory: AGENTS.md live-fire arming gate — arming requires attested
> rehearsal + quorum signatures + typed phrase; role: authorized operator under
> quorum; resume automation: never — arming is the irreversible gate itself.)*

1. Operator sets `executeMode=true` in the controlled execution context (out of band; not in the canonical shadow runbook).
2. Operator re-confirms the PNR gate is `Armed` and `killSwitchArmed=false` immediately before execution.
3. Operator supplies the exact confirmation phrase to the **gated runbook executor**:
   `CONFIRM RUNBOOK EXECUTION: RB-MASTER-SOVEREIGN-FULL-STACK-V1`
4. The runbook executor (`runbooks_execute`) performs its own PNR preflight and fail-closed checks; it refuses if any gate is not satisfied.
5. Every action emits an EventBus event with `correlationId` + `causationId`; the Scribe anchors the decision (KoreChain).
6. If anything deviates → **trigger kill-switch / rollback immediately** and escalate to quorum.

> Note: there is intentionally still **no pre-written Phase 23 artifact**. Arming is composed live, by a human, under quorum — not pre-baked into a file.

---

## SECTION 4 — Post-arming obligations
- [ ] Continuous monitoring on all settlement/payment error topics.
- [ ] Scribe writes the immutable GO-LIVE record (who/when/correlationId).
- [ ] Defined disarm/kill-switch authority remains one human action away at all times.

---

## Standing rule
This checklist authorizes **nothing** by itself. It is satisfied **only** when real, named humans complete Sections 1–3 with evidence and signatures. Until then:

```
RUNBOOK_STATUS = REGISTERED_READY_FOR_SHADOW
ARMED = false
```
