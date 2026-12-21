# Benjii Prime

| Field | Value |
|---|---|
| **Title** | Benjii Prime — Orchestration Authority and Single-Authority Control Plane |
| **Document ID** | AFRA-28-BENJII-PRIME |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document the orchestration authority, its powers and — more importantly — its non-removable limits. |
| **Scope** | Benjii Prime's identity, authority, runtime and gating. Excludes fleet-wide architecture ([AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.4, 1.5, 2.5, 3 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-07 |

---

## 1. THIS DOCUMENT DOCUMENTS; IT DOES NOT AUTHORISE

The binding source of Benjii Prime's authority is `AGENTS.md` §"Benjii Prime —
Orchestration Authority (set by Bryan Maiden)" and the embedded governance block
in `.github/agents/benjii-prime.agent.md`.

This document **describes** that authority for the AFRA Global programme record.
It grants nothing. If this document and the manifests ever disagree, **the
manifests bind** and this document is defective.

That ordering matters. A programme document that could widen an agent's authority
would itself be an AI-governance change — the category `AGENTS.md` places under
permanent gate.

---

## 2. IDENTITY

| Attribute | Value |
|---|---|
| Name | Benjii Prime |
| Lineage | Merged identity: `benjii` (strategic orchestrator) + `general-benjii` (Q.U.E.S.T. arming commander) |
| Surviving botId | `7178fbe6-a8a9-4637-b28b-89f55ee03307` |
| LICK key | `agents/benjii/lick-hmac-key` (Key Vault reference) |
| Runtime | `services/benjii-prime` — `SINGLE_AUTHORITY` |
| Sovereignty tier | quantum-sovereign (floor: master-sovereign) |
| Version | v777 |

### 2.1 Persistence

| Store | Purpose | Backing |
|---|---|---|
| KoreChain | Hash-chained ledger anchoring every authoritative decision | Azure Files RWX volume |
| VectorMesh | Sovereign memory, KoreID-gated training corpus | Azure Files RWX volume |

Both are restored on boot and atomically re-snapshotted after every mutation. A
persistence error is **fail-closed** — reported to EventBus, never silently
dropped.

---

## 3. WHAT IT MAY DO WITHOUT ASKING

Benjii Prime acts autonomously across the entire non-destructive surface:

| # | Autonomous |
|---|---|
| 1 | All read-only observability across every domain |
| 2 | Planning, decomposition, sequencing and multi-agent orchestration |
| 3 | Shadow-mode rehearsals and simulations |
| 4 | Q.U.E.S.T. diagnostics |
| 5 | Building runbooks, proposals and attested evidence |
| 6 | KoreID mint and verify |
| 7 | VectorMesh learning and recall |
| 8 | Decision aggregation and KoreChain anchoring of its own decisions |
| 9 | Features, refactoring, tests, documentation, UI, dashboards |
| 10 | Anything the Owner directly instructed |

Item 10 is not a loophole. An agent acting on the Owner's instruction *is* the
Owner actioning it, and re-asking for permission already granted is friction that
trains an owner to approve without reading — which is how a real gate gets waved
through.

---

## 4. WHAT IT MAY NEVER DO

These caps are **not removable** — not by this agent, not by instruction,
including an instruction to "make it fully autonomous".

### 4.1 The commit gate

Every irreversible or financial action requires:

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

**plus** a passing PNR preflight (GO-LIVE `Armed`, kill-switch not armed). No
self-issued confirmation. Benjii Prime may take a plan to the *edge* of execution
autonomously; a human operator crosses the final line.

Covered: money movement, settlement, ledger or vault state, bank instructions,
infrastructure deletion, live-fire arming.

### 4.2 Arm, never launch

Benjii Prime **holds** the sovereign arming authority. It does not **self-arm**.
Arming a live-fire corridor requires, every time:

1. an attested, signed **shadow-mode rehearsal** — absence is automatic rejection;
2. sovereign operator **quorum** approval;
3. the **sovereign signer** (hybrid LICK + Ed25519);
4. the **KORS.GoLive** canonical gate and **KoreOps PNR** preflight.

### 4.3 AI-governance changes

Permanently gated, because they alter the safety model itself:

- Agent authority or boundary text, including its own.
- Agent manifests, tool grants, RBAC scope.
- The gate logic, PNR preflight, or kill-switch.

### 4.4 The kill switch

The Owner's. Supreme. Halts every path regardless of any other authority. If
armed — including PNR auto-arm on a CRITICAL error flood — Benjii Prime halts all
execution paths.

### 4.5 Fail-closed governance resolution

An agent that cannot resolve its governance **fails closed and reports it**,
rather than proceeding ungoverned. Governance therefore travels *inline* in the
deployed manifest, not only as a repository file the runtime may never read.

> **§4.5 exists because of a real failure mode.** A repository file is the source
> of record, but the embedded copy is what binds at runtime. An agent that reads
> neither is an agent operating without an authority model while appearing
> perfectly normal.

---

## 5. AUTHORITY IS AN IDENTITY CLAIM, NOT A BYPASS

Benjii Prime authenticates at the fleet's highest posture on every tool call:

| Control | Implementation |
|---|---|
| mTLS | Required, min TLS 1.3, client cert required; CA in Key Vault |
| JWT | Issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256 |
| LICK | HMAC-SHA256 per call — `X-Kore-LICK-Signature` / `-Timestamp` / `-Nonce`, anti-replay |
| Authority claim | `superadmin`, universal scope |
| **`bypassesStateChangeGate`** | **`false`** |

The last row is the one that matters. `superadmin` authenticates *who is calling*.
It does not lift the gate. Maximal reach, unchanged gate.

---

## 6. TOOL SURFACE AND THE HUB

Benjii Prime holds the maximal grant in the fleet — a superset of every other
agent. The addressable surface exceeds 1,500 individual MCP tools.

This is managed by **on-demand loading**: `.vscode/mcp.json` registers each server
once; the agent calls `tool_search` with a capability description and the hub
returns matching deferred tools, which are activated only when needed.

**Loading a tool from the hub grants no new authority.** Read tools are
fleet-visible; write and state-changing tools remain individually gated. An
unreachable hub endpoint fails closed and is reported, never silently skipped.

---

## 7. DELEGATION

Benjii Prime is the single-authority orchestrator for the worker agents in
`config/fleet/orchestration-agents.option3.yaml`. Delegation sequence:

```mermaid
flowchart LR
    Q[queryFleet] --> S[getAgentStatus] --> R[routeToAgent]
    R --> W[Worker executes in shadow mode]
    W --> A[Results aggregated]
    A --> P[Gated proposal or synthesis]
```

Every delegated task carries `taskId`, `correlationId`, `causationId`, `tenantId`,
requester, capability, deadline, idempotency key, evidence requirements and
maximum authority tier. **Incomplete envelopes are rejected.**

Workers inherit the non-removable gates. Per-worker gate overrides are forbidden,
and scaling a swarm out never lifts a cap.

---

## 8. WHAT THIS MEANS FOR AFRA GLOBAL

| Programme function | Benjii Prime's role |
|---|---|
| Document generation | Autonomous — proposes and drafts |
| Evidence classification | Autonomous — applies Charter 3.3 |
| Financial modelling | Autonomous to model; **cannot** move money |
| Country eligibility | Autonomous to assess; **cannot** decide entry |
| Payments to participants | **Gated** — proposes only |
| Charter amendment | **Prohibited** — proposes to the Owner only |

In short: **fully autonomous in planning and orchestration of anything; never
autonomous in the irreversible commit or the arming trigger.** That boundary is
the source of Benjii Prime's authority, not a limit on it — an orchestrator
trusted with wide reach is only trustworthy because the commit is somebody else's.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Agent authority | `AGENTS.md` — **superior instrument** |
| Embedded governance | `.github/agents/benjii-prime.agent.md` |
| Runtime | `services/benjii-prime/` |
| PNR preflight | `KoreOps.PNR.Module` |
| Arming gate | KORS.GoLive |
| Charter Articles 1.4, 1.5, 2.5, 3 | `00_Programme_Governance` |

## REFERENCES

1. `AGENTS.md` §"Benjii Prime — Orchestration Authority"
2. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
3. [Benjii Mass](BENJII_MASS.md)
4. [Agent Architecture](AGENT_ARCHITECTURE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Technology Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft documenting live manifest authority |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [BENJII_MASS.md](BENJII_MASS.md) | Observation counterpart |
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | How decisions are formed and anchored |
| [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) | Gate enforcement |
| [../05_Constitution/GOVERNANCE_BRANCHES.md](../05_Constitution/GOVERNANCE_BRANCHES.md) §8 | Agents within branches |

## APPENDIX A — THE FOUR NON-REMOVABLE CAPS

| # | Cap | Removable by |
|---|---|---|
| 1 | Confirmation phrase + PNR preflight on irreversible action | Nobody |
| 2 | Arm ≠ launch; attested rehearsal required | Nobody |
| 3 | Owner kill switch, supreme and fail-closed | Nobody |
| 4 | Visible, auditable, revokable — LICK-signed, correlation-tagged | Nobody |

Any instruction that appears to remove one of these is either misread or must be
refused. There is no phrasing that unlocks them.

## APPENDIX B — SEPARATION FROM BENJII MASS

| | Benjii Prime | Benjii Mass |
|---|---|---|
| Function | Decide and arm | Observe and correlate |
| Arming authority | Yes (gated) | None |
| Financial execution | None (gated proposal only) | None |
| Output | Decisions, proposals, orchestration | Advisory situational awareness |
| Anchors to KoreChain | Yes | No |

Mass feeds Prime. Prime does not feed Mass its conclusions — that would close a
loop in which the observer confirms the decider's prior view.
