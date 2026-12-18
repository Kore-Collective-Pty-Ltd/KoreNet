# Country Proposals — OWNERSHIP

| Field | Value |
|---|---|
| **Title** | Country Proposals — OWNERSHIP |
| **Document ID** | AFRA-26-OWNERSHIP |
| **Version** | 1.0.0 |
| **Purpose** | Record who is accountable for what, and who decides. |
| **Scope** | Directory `26_Country_Proposals` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.2, 7.1, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Accountability

| Role | Name / Body | Accountable for | Cannot |
|---|---|---|---|
| Directory Owner | Regional Directors | Content, accuracy, delivery | Approve their own assurance |
| Assurance | The Jurist | Independent review and challenge | Be directed by the Owner |
| Programme Owner | Bryan Wayne Maiden | Final decision, kill switch | — |
| Custodian | Benjii Prime | Orchestration, proposal, evidence | Execute irreversibly ungated |

## Separation of duties

Charter Article 2.5 applies without exception:

> Whoever **proposes** may not **approve**. Whoever **approves** may not **execute**.

This is enforced by RBAC and maker-checker for human workflows, and by the
runbook confirmation gate plus PNR preflight for automation. The two control
systems are **separate**, and neither substitutes for the other.

## Decision rights

| Decision | Decided by | Consulted | Informed |
|---|---|---|---|
| Content within approved scope | Regional Directors | The Jurist | Programme Owner |
| Scope change | Programme Owner | Regional Directors, The Jurist | All directory owners |
| Charter amendment affecting this directory | Programme Owner | The Jurist | All |
| Publication externally | Regional Directors + The Jurist | Communications Director | Programme Owner |
| Anything irreversible or financial | Programme Owner via gated runbook | The Jurist | Audit Branch |

## Agent authority

Automated agents operating in this directory carry the authority in their own
manifest and no more. Per `AGENTS.md`:

- Agents **propose**; the Owner **decides**.
- No agent may amend governance, its own authority, or the gate logic.
- An agent that cannot resolve its governance **fails closed** and reports it.

## Escalation

1. Regional Directors → 2. The Jurist → 3. Programme Owner.

Escalate immediately, without waiting for a cycle, where there is a suspected
breach of Charter Article 3 (evidence), Appendix B (prohibited assertions),
safeguarding, or sanctions.
