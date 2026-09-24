# Master Governance Map

| Field | Value |
|---|---|
| **Title** | Master Governance Map |
| **Document ID** | AFRA-00-MASTER-GOVERNANCE-MAP |
| **Version** | 1.0.0 |
| **Status** | GENERATED — reflects the tree at generation time |
| **Purpose** | Who owns and assures what, across the whole programme. |
| **Scope** | All 36 programme directories |
| **Inherits** | [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) |
| **Owner** | Programme Owner |
| **Generated** | 2026-09-08 |
| **Generator** | `_tooling/generate_masters.py` |

> Generated from the domain table and the state of the tree on disk.
> Hand-edits are overwritten. To change it, change the source and re-run.

---

## Structure

```mermaid
flowchart TD
    O["Programme Owner<br/>kill switch"]:::owner --> E[Executive]
    O --> D[Development]
    O --> A[Audit]
    O --> J[Judicial]
    A -.->|cannot be directed by| E
    A -.->|cannot be directed by| D
    classDef owner fill:#163f34,color:#fffdf8,stroke:#cda349
```

## Ownership

| Owner | Directories |
|---|---|
| Agriculture Director | `15` |
| Brand Director | `20` |
| Chief Compliance Officer | `32` |
| Chief Operating Officer | `29` |
| Chief Technology Officer | `16`, `28` |
| Communications Director | `21`, `23`, `24` |
| Company Secretary | `09`, `30` |
| Data Director | `18`, `19`, `34`, `35` |
| Economic Development Director | `12` |
| Editorial Director | `04` |
| Education Director | `11` |
| Finance Director | `07`, `08`, `25` |
| Health Director | `10` |
| Housing Director | `14` |
| Infrastructure Director | `13` |
| Programme Director | `02`, `03`, `22` |
| Programme Owner | `00`, `01`, `05` |
| Regional Directors | `26`, `27` |
| Research Lead | `33` |
| Sustainability Director | `17` |
| The Jurist | `06`, `31` |

## Assurance

| Assurance | Directories |
|---|---|
| Audit Branch | `00`, `02`, `08`, `09`, `12`, `13`, `14`, `15`, `17`, `25`, `27`, `29`, `30`, `32`, `35` |
| Chief Compliance Officer | `34` |
| Clinical Governance Committee | `10` |
| Finance Director | `24` |
| Independent Ethics Committee | `33` |
| Programme Owner | `04`, `06`, `20`, `22`, `28`, `31` |
| Research Lead | `03`, `18`, `19` |
| Safeguarding Committee | `11` |
| Security and Audit | `16` |
| The Jurist | `01`, `05`, `07`, `21`, `23`, `26` |

## Separation check

Charter Article 2.5 requires that proposer, approver and executor are distinct.
Any directory whose owner and assurance are the same role is a **defect**:

- None. Every directory has distinct owner and assurance.

## Gate

No directory, owner or agent may execute an irreversible or financial action
without the exact phrase `CONFIRM RUNBOOK EXECUTION: <runbookId>` **and** a
passing PNR preflight. The Owner's kill switch is supreme and fail-closed.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime (generated) | Regenerated from tree state |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) | Superior instrument |
| [MASTER_INDEX.md](MASTER_INDEX.md) | Directory index |
| [MASTER_DOCUMENT_REGISTER.md](MASTER_DOCUMENT_REGISTER.md) | Document-level register |
