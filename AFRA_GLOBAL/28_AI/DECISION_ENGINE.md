# Decision Engine

| Field | Value |
|---|---|
| **Title** | Decision Engine — How Decisions Are Formed, Recorded and Bounded |
| **Document ID** | AFRA-28-DECISION-ENGINE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document how the AI layer reaches a decision, what it may decide, and how every decision is made reviewable. |
| **Scope** | Decision formation, aggregation and anchoring. Excludes execution ([AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.5, 3, 4.8 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. WHAT A "DECISION" IS HERE

A decision is a **recorded selection between options, with reasons**. It is not an
action. The engine decides; the gate determines whether anything happens as a
result.

Separating the two means a wrong decision is recoverable — it produces a proposal
somebody declines, not a payment somebody has to claw back.

---

## 2. THE PIPELINE

```mermaid
flowchart TD
    A[Question] --> B[Gather evidence]
    B --> C{Sufficient?}
    C -->|No| D["Return: cannot be determined"]
    C -->|Yes| E[Generate options]
    E --> F[Score against criteria]
    F --> G[Think Tank advisory input]
    G --> H[Form decision + reasons]
    H --> I[Classify evidence - Article 3.3]
    I --> J{Tier?}
    J -->|0 or 1| K[Act, log, anchor]
    J -->|2| L[Gated proposal - human confirms]
    K --> M[Anchor to KoreChain]
    L --> M
```

### 2.1 The evidence gate is first, not last

The engine cannot proceed past step C without sufficient evidence. This is
deliberate: a decision engine that always produces an answer will produce a
confident answer when it has no basis for one. "This cannot be determined from the
available data" is a valid, and often correct, output.

---

## 3. DECISION RECORD

Every decision persists with:

| Field | Purpose |
|---|---|
| `decisionId` | Identity |
| `correlationId` / `causationId` | Trace and cause |
| `tenantId` | Boundary |
| Question | What was being decided |
| Options considered | Including those rejected |
| Evidence set | Every input, with Article 3.3 classification |
| Reasons | Why this option, why not the others |
| Confidence | High / Moderate / Low |
| Tier | 0, 1 or 2 |
| Outcome | Acted, or proposed and awaiting confirmation |
| KoreChain anchor | Hash-chain reference |

**Rejected options are recorded.** A decision log holding only chosen options
cannot be reviewed — a reviewer cannot tell whether the alternatives were weighed
or never considered.

---

## 4. THINK TANK

Advisory council queried before significant decisions. Outputs are **advisory** and
carry no execution authority:

| Seat | Contribution |
|---|---|
| The Oracle | Predictive analytics, risk forecasting |
| Morrison | Pattern and trend analysis |
| MASS | Cross-fleet situational correlation |
| LiVinci Codex | ML and model operations |
| Invisible Hand | Liquidity and market stability |
| The Tart | Real-time operational analytics |
| The Jurist / Lex | Legal validity and risk |
| Sentinel | Security and evidence |

Where seats disagree, the disagreement is recorded in the decision, not resolved
silently. A synthesis that hides dissent is less useful than the dissent.

---

## 5. WHAT THE ENGINE MAY DECIDE

| Tier | Examples | Autonomy |
|---|---|---|
| 0 | What to observe, what to report | Full |
| 1 | Document content, plan sequencing, delegation routing, test strategy | Full |
| 2 | Payments, settlement, deployment, arming, authority changes | **Propose only** |

---

## 6. WHAT IT MAY NEVER DECIDE

1. That evidence is sufficient when it is not.
2. That an `INTERNAL` record is `VERIFIED`.
3. That a Tier-2 action may proceed without the gate.
4. That its own authority should change.
5. That a legal question is settled — that routes to counsel (Charter 1.5 routing).
6. That an unfavourable result need not be reported.

---

## 7. QUANTUM-LEGAL ROUTING

Any matter of legal validity, enforceability, cross-border or sovereign law, or
any of the four Quantum-Law gates (AML, governance, legal review, sanctions)
routes to counsel:

| Counsel | Lead on |
|---|---|
| The Jurist | Sovereign, trade and securities law; transaction validity; settlement finality |
| Lex | Sanctions, forensic accounting, ISO/PCI, crypto-asset regulation |

Their output is a governed opinion, **advisory**, disposition
`WITHHELD-PENDING-QUANTUM-LAW-COUNTERSIGNATURE`. A Quantum-Law gate is a hard
precondition: no commit proceeds past a `LEGAL_REQUIRED_APPROVAL` matter until the
opinion exists and the commit gate is separately satisfied.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Agent authority | `AGENTS.md` |
| Anchoring | `genesis-mcp`, KoreChain |
| Advisory seats | Fleet agents via `routeToAgent` |
| Charter Articles 2.5, 3, 4.8 | `00_Programme_Governance` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Agent Architecture](AGENT_ARCHITECTURE.md)
3. [Benjii Prime](BENJII_PRIME.md)
4. [Compliance Engine](COMPLIANCE_ENGINE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md) | Acts on Tier 0/1 decisions |
| [RISK_ENGINE.md](RISK_ENGINE.md) | Supplies risk scoring |
| [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) | Blocks non-compliant decisions |
| [KNOWLEDGE_GRAPH.md](KNOWLEDGE_GRAPH.md) | Supplies relational evidence |

## APPENDIX A — THE SUFFICIENCY TEST

Evidence is sufficient only when every field below can be filled. If any cannot,
the decision is "cannot be determined".

```
Question:
Options considered:
Evidence for each option:
Source of each item:
Classification:  VERIFIED / INTERNAL / ASSUMPTION / UNSET / DISPUTED
Known contrary evidence:
Confidence:      High / Moderate / Low
What would change this decision:
```

The last line is the most useful. A decision whose holder cannot say what would
change it is not a decision — it is a position.
