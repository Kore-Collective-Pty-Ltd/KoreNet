# Programme Governance — DEPENDENCY GRAPH

| Field | Value |
|---|---|
| **Title** | Programme Governance — DEPENDENCY GRAPH |
| **Document ID** | AFRA-00-DEPENDENCY_GRAPH |
| **Version** | 1.0.0 |
| **Purpose** | Show this directory's position in the programme dependency graph. |
| **Scope** | Directory `00_Programme_Governance` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles All |
| **Owner** | Programme Owner |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Graph

```mermaid
flowchart LR
    C["Charter of Assumptions"]:::charter --> N00
    N00["00 Programme Governance"]
    classDef charter fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Upstream (must exist first)

_None._

## Downstream (affected by changes here)

All programme directories.

## Change propagation

A material change here requires:

1. Reviewing every downstream directory listed above.
2. Notifying each downstream owner.
3. Logging the change and its propagation in `GENERATION_LOG.md`.
4. Re-review of downstream documents that relied on the changed content.

## Cycle check

The programme dependency graph is **acyclic** by construction. The Charter has no
upstream dependency; every other directory reaches it. If a change would create a
cycle, the dependency is wrong — resolve it by extracting the shared definition
upstream rather than creating a mutual dependency.

## Fail-closed rule

Where an upstream dependency's state is unknown, it is treated as **unsatisfied**
(Charter RISK-07). Downstream work does not proceed on an assumed dependency.
