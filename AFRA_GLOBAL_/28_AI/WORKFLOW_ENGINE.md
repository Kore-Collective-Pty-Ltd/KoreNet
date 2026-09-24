# Workflow Engine

| Field | Value |
|---|---|
| **Title** | Workflow Engine — Orchestration, State and Replay Safety |
| **Document ID** | AFRA-28-WORKFLOW-ENGINE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document how multi-step work is sequenced, made resumable, and prevented from partially completing an irreversible action. |
| **Scope** | Workflow definition, state and recovery. Excludes unattended triggers ([AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 3, 4.8 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. THE PROBLEM

Multi-step work fails halfway. The question is never whether, but what state it
leaves behind. A workflow engine that cannot answer "what actually completed?"
turns a transient failure into a reconciliation problem — and in a programme that
moves money to participants, into a real one for a real person.

---

## 2. WORKFLOW CONTRACT

Every workflow declares:

| Field | Purpose |
|---|---|
| `workflowId` / `runId` | Identity |
| `correlationId` / `causationId` | Trace and cause |
| `tenantId` | Boundary |
| Steps | Ordered, each individually identified |
| Idempotency key | Per step, not per workflow |
| Compensation | Per step, where reversible |
| Maximum authority tier | Ceiling for the whole run |
| Evidence requirements | What each step must return |
| Deadline | Bound |

**Idempotency is per step.** A workflow-level key lets a resumed run re-execute
completed steps, which is exactly the double-payment case.

---

## 3. STATE MODEL

```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Running
    Running --> AwaitingGate: Tier 2 step reached
    AwaitingGate --> Running: human confirms
    AwaitingGate --> Cancelled: declined or expired
    Running --> Completed
    Running --> Failed
    Failed --> Compensating
    Compensating --> Compensated
    Compensating --> Escalated: compensation failed
    Completed --> [*]
```

`AwaitingGate` is a **first-class state**, not an error. A workflow that reaches a
Tier-2 step stops and waits for a human. It does not time out into proceeding, and
it does not treat expiry as approval.

---

## 4. THE TIER-2 BOUNDARY

A workflow may contain Tier-2 steps. It may **not** execute them autonomously.

| Rule | Effect |
|---|---|
| Tier-2 step reached | Workflow pauses at `AwaitingGate` |
| Confirmation phrase | Supplied by a human, per step |
| PNR preflight | Evaluated at execution time, not at workflow start |
| Expiry | Cancels; never auto-approves |
| Batching | A single confirmation never covers multiple Tier-2 steps |

The last rule matters. Allowing one phrase to release a batch converts a specific
authorisation into a general one, and the operator loses sight of what they
approved.

Preflight is evaluated **at execution**, because a kill-switch armed after the
workflow started must still stop it.

---

## 5. FAILURE AND COMPENSATION

| Failure | Response |
|---|---|
| Transient (network, timeout) | Retry with exponential jitter, max 5 |
| Permanent | Stop, compensate completed reversible steps |
| Compensation fails | **Escalate** — never retry silently |
| Irreversible step already committed | Stop, escalate, do not attempt reversal |
| State unknown | Treat as failed, escalate (RISK-07) |

Retry exhaustion emits an EventBus error and a Teams CRITICAL notification.
Tier-2 recovery is **proposal-only**.

### 5.1 On not reversing irreversible steps

If an irreversible step committed and a later step failed, the engine stops. It
does not attempt an inverse transaction — an automated "undo" of a completed
payment is itself a payment, and would need the gate it is trying to route around.

---

## 6. DELIVERY GUARANTEES

| Property | Value |
|---|---|
| Delivery | At-least-once |
| Acknowledgement timeout | 30 seconds |
| Retries | 5, exponential with jitter |
| Deduplication window | 600 seconds |
| Terminal dispositions | `complete` \| `abandon` \| `deadletter` — exactly one |

At-least-once plus per-step idempotency gives effectively-once processing without
pretending exactly-once delivery is achievable.

---

## 7. OBSERVABILITY

Every run emits: start, per-step start and outcome, gate pauses, retries,
compensations, and terminal state — each with `correlationId`, LICK-signed and
auditable. A run whose steps cannot be enumerated afterwards is a defect.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Gate | [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) |
| Delegation envelopes | [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md) §5 |
| Task board | `coordinator-mcp` |
| Event bus | `eventbus-mcp` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Agent Architecture](AGENT_ARCHITECTURE.md)
3. [Automation Engine](AUTOMATION_ENGINE.md)
4. `AGENTS.md` §"Peek-Lock Receive Discipline"

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Technology Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md) | Triggers workflows |
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | Decides workflow branches |
| [../29_Operations/README.md](../29_Operations/README.md) | Operational consumer |

## APPENDIX A — WHY PER-STEP IDEMPOTENCY

A workflow paying 400 participants fails at participant 250. On resume:

| Keying | Result |
|---|---|
| Per workflow | Re-runs from the start — 250 people paid twice |
| Per step | Skips 1–250, resumes at 251 — correct |

The second column is not a performance optimisation. It is the difference
between a correct payment run and a reconciliation incident affecting 250 real
people.
