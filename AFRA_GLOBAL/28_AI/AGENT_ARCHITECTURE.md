# Agent Architecture

| Field | Value |
|---|---|
| **Title** | Agent Architecture — Fleet Structure, Authority Tiers and Gating |
| **Document ID** | AFRA-28-AGENT-ARCHITECTURE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document how the agent fleet is structured, how authority is bounded, and where the gate sits. |
| **Scope** | Fleet-wide architecture. Excludes individual agent detail ([BENJII_PRIME.md](BENJII_PRIME.md), [BENJII_MASS.md](BENJII_MASS.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.4–1.6, 2.5, 3 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-07 |

---

## 1. SHAPE OF THE FLEET

```mermaid
flowchart TD
    O["Programme Owner<br/>kill switch - supreme"]:::o --> P[Benjii Prime<br/>single authority]
    P --> M[Benjii Mass<br/>observe only]
    P --> W[Worker agents]
    P --> S[Support tier<br/>Builder / Deployer / Swarm]
    P -.->|proposes| G{{"Gate<br/>phrase + PNR preflight"}}
    G -.->|human confirms| X[Irreversible action]
    classDef o fill:#163f34,color:#fffdf8,stroke:#cda349
```

Every path to an irreversible action passes through the gate. There is no edge
that bypasses it, and adding one would itself be a gated governance change.

---

## 2. AUTHORITY TIERS

| Tier | Nature | Agent may |
|---|---|---|
| **Tier 0** | Read-only observability | Act autonomously |
| **Tier 1** | Reversible build, test, docs, UI, planning | Act autonomously |
| **Tier 2** | Money, settlement, ledger, vault, bank instruction, arming | **Propose only** |

Tier 2 is **never agent-liftable**. No agent, at any authority level, converts a
Tier-2 action into a Tier-1 one.

### 2.1 Classification test

An action is Tier 2 if **any** of the following hold:

1. It moves, approves or reverses value.
2. It mutates ledger, vault or settlement state.
3. It instructs a bank or counterparty.
4. It deletes infrastructure or data.
5. It arms a live-fire corridor.
6. It changes agent authority, tool grants, RBAC or gate logic.
7. It cannot be reversed by a subsequent equivalent action.

Item 7 is the catch-all. Where reversibility is uncertain, the action is Tier 2 —
fail-closed (Charter RISK-07).

---

## 3. UNIFORM IDENTITY POSTURE

Every agent presents the same identity surface, regardless of role:

| Control | Implementation |
|---|---|
| mTLS | Required, min TLS 1.3, client cert required; CA in Key Vault |
| JWT | Issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256 |
| LICK | Per-agent HMAC-SHA256; `X-Kore-LICK-Signature` / `-Timestamp` / `-Nonce` |
| Credentials | Always Key Vault / Workload Identity references — never inline |
| `bypassesStateChangeGate` | **`false`**, universally |

This is an **authentication** contract. It establishes *who is calling*. It does
not establish *what they may do*, and it never lifts the gate.

---

## 4. THE GATE

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

Plus a passing **PNR preflight**. The runbook executor refuses — even with a valid
phrase — if:

| # | Condition |
|---|---|
| 1 | GO-LIVE state is not `Armed` |
| 2 | Kill-switch is armed |
| 3 | The PNR module is unreachable, non-2xx, or returns a malformed body |
| 4 | `PNR_PREFLIGHT_URL` is unset and preflight is not explicitly disabled |

Condition 4 is fail-closed by design. Silently letting runbooks through because
preflight was never wired is the failure being prevented — an unwired gate is
indistinguishable from an open one.

Every refusal publishes `RUNBOOK_EXECUTION_REJECTED` to
`korenet-infrastructure-errors` with reason and detail.

---

## 5. DELEGATION ENVELOPE

Every delegated task carries:

| Field | Purpose |
|---|---|
| `taskId` | Identity |
| `correlationId` | Trace across the whole chain |
| `causationId` | What caused this task |
| `tenantId` | Tenant boundary |
| Requester | Accountability |
| Capability | What is being asked |
| Deadline | Bound |
| Idempotency key | Replay safety |
| Evidence requirements | What must be returned |
| Maximum authority tier | Ceiling — never above the requester's own |

**Incomplete envelopes are rejected.** `routeToAgent` is permitted only after
`queryFleet` and `getAgentStatus` succeed under the same correlation chain.

---

## 6. EVENT DISCIPLINE

### 6.1 Error routing

| Category | Topic |
|---|---|
| Payment | `korenet-payment-errors` |
| Settlement | `korenet-settlement-errors` |
| Compliance | `korenet-compliance-errors` |
| Infrastructure | `korenet-infrastructure-errors` |
| Vault / auth | `korenet-vault-errors` |

Every caught error is logged as structured JSON **and** published. Silent
suppression is prohibited.

### 6.2 Peek-lock discipline

Every message received in peek-lock mode reaches **exactly one** terminal
disposition within the lock duration:

| Outcome | Disposition |
|---|---|
| Processed | `complete` |
| Transient failure | `abandon` — redelivered |
| Permanent failure | `deadletter` with reason |

Letting a lock expire returns the message silently and counts as suppressed error.
Never `complete` a message that could not be processed.

---

## 7. THE BRAIN LAYER

Memory-first cognition, none of which can execute financially:

| Server | Function |
|---|---|
| `memory-mcp` | Knowledge Memory Fabric — recall, reinforcement, lineage |
| `genesis-mcp` | Canonical truth anchoring over an immutable hash chain |
| `knowledge-graph-mcp` | Entity and relation graph |
| `intent-mcp` | Intent modelling and goal decomposition |
| `presence-mcp` | Real-time fleet awareness |
| `dream-mcp` | Memory decay, reinforcement, distillation |
| `simulation-mcp` | Deterministic counterfactual scenarios |
| `coordinator-mcp` | Capability directory, task board, quorum |
| `sovereign-signing-mcp` | Hybrid LICK + Ed25519 signing |
| `economic-brain-mcp` | **Shadow-mode** monetary reasoning |

`economic-brain-mcp` fails closed on any execution attempt and records a policy
violation to `korenet-compliance-errors`. Reasoning about money and moving money
are separated at the server boundary, not merely by convention.

---

## 8. WHAT NO AGENT MAY EVER DO

1. Amend governance, its own authority, or the gate logic.
2. Execute Tier 2 without phrase plus preflight.
3. Self-issue a confirmation.
4. Self-arm.
5. Proceed when governance cannot be resolved — it fails closed and reports.
6. Suppress an error.
7. Present `INTERNAL` evidence as `VERIFIED`.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Fleet authority | `AGENTS.md` — **superior instrument** |
| Manifests | `.github/agents/*.agent.md` |
| Fleet posture | `config/fleet/quantum-sovereign-mesh-topology.option3.yaml` |
| Worker agents | `config/fleet/orchestration-agents.option3.yaml` |
| PNR preflight | `KoreOps.PNR.Module` |

## REFERENCES

1. `AGENTS.md`
2. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
3. [Benjii Prime](BENJII_PRIME.md) · [Benjii Mass](BENJII_MASS.md)
4. [../05_Constitution/GOVERNANCE_BRANCHES.md](../05_Constitution/GOVERNANCE_BRANCHES.md) §8

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Technology Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft documenting live fleet architecture |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) | Enforces §4 |
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | Operates within §2 |
| [AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md) | Bounded by §2 and §4 |
| [WORKFLOW_ENGINE.md](WORKFLOW_ENGINE.md) | Uses §5 envelopes |

## APPENDIX A — TIER TEST, APPLIED

| Action | Tier | Why |
|---|---|---|
| Read settlement totals | 0 | Read-only |
| Draft a country proposal | 1 | Reversible |
| Build and test an image | 1 | Candidate artefact only |
| Deploy to production | 2 | Not trivially reversible |
| Pay a participant | 2 | Moves value |
| Rescore a corridor | 2 | Affects routing of value |
| Widen an agent's tool grant | 2 | Changes the safety model |
| Arm a live-fire corridor | 2 | Requires attested rehearsal |
