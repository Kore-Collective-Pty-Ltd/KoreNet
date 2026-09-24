# Master Financial Map

| Field | Value |
|---|---|
| **Title** | Master Financial Map |
| **Document ID** | AFRA-00-MASTER-FINANCIAL-MAP |
| **Version** | 1.0.0 |
| **Status** | GENERATED — reflects the tree at generation time |
| **Purpose** | Where money is described, modelled and controlled. |
| **Scope** | All 36 programme directories |
| **Inherits** | [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md) |
| **Owner** | Finance Director |
| **Generated** | 2026-09-08 |
| **Generator** | `_tooling/generate_masters.py` |

> Generated from the domain table and the state of the tree on disk.
> Hand-edits are overwritten. To change it, change the source and re-run.

---

## Directories bound by financial articles

| Dir | Title | Articles | Owner |
|---|---|---|---|
| [`02`](../02_Strategy/README.md) | Strategy | 4 | Programme Director |
| [`03`](../03_WhitePaper/README.md) | White Paper | 4, 8 | Programme Director |
| [`07`](../07_Prospectus/README.md) | Prospectus | 4.1, 4.2, 8 | Finance Director |
| [`08`](../08_Financial_Models/README.md) | Financial Models | 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 | Finance Director |
| [`09`](../09_Governance/README.md) | Operational Governance | 8 | Company Secretary |
| [`10`](../10_Healthcare/README.md) | Healthcare | 8.2 | Health Director |
| [`11`](../11_Education/README.md) | Education | 8.2 | Education Director |
| [`12`](../12_Economic_Development/README.md) | Economic Development | 8.2 | Economic Development Director |
| [`13`](../13_Infrastructure/README.md) | Infrastructure | 8.2 | Infrastructure Director |
| [`15`](../15_Agriculture/README.md) | Agriculture and Food Security | 8.2 | Agriculture Director |
| [`17`](../17_Climate/README.md) | Climate and Environment | 4.8 | Sustainability Director |
| [`18`](../18_Atlas/README.md) | Atlas | 4.3, 4.4 | Data Director |
| [`24`](../24_Presentations/README.md) | Presentations | 4 | Communications Director |
| [`25`](../25_Investor_Relations/README.md) | Investor Relations | 4.1, 4.6, 4.8, 8 | Finance Director |
| [`26`](../26_Country_Proposals/README.md) | Country Proposals | 8.2 | Regional Directors |
| [`27`](../27_Provincial_Models/README.md) | Provincial Models | 4.4, 8.2 | Regional Directors |
| [`29`](../29_Operations/README.md) | Operations | 4.8 | Chief Operating Officer |
| [`30`](../30_Policies/README.md) | Policies | 4.7 | Company Secretary |
| [`33`](../33_Research/README.md) | Research | 4.8 | Research Lead |
| [`34`](../34_Data/README.md) | Data | 4.3, 4.4, 4.5 | Data Director |
| [`35`](../35_Dashboards/README.md) | Dashboards | 4.8 | Data Director |

## Parameter registers

All defined in Charter Article 4. Current state:

| Register | Prefix | Status |
|---|---|---|
| Funding | `FUND-*` | All `UNSET` |
| Investment | `INV-*` | All `UNSET` |
| Inflation | `INFL-*` | All `UNSET` |
| Population | `POP-*` | All `UNSET` |

**Consequence.** No financial model may be run. Charter Article 4.2 forbids
modelling on an invented return, and `INV-01` is `UNSET`.

## Entrenched financial rules

| Rule | Effect |
|---|---|
| `CAP-01` | Corpus is permanent and is not spent |
| `CAP-03` | Corpus may not be pledged, lent or rehypothecated |
| `CAP-04` | Corpus may not be borrowed against to fund distributions |
| `UBI-01` | Distributions paid only from yield |
| `UBI-02` | Insufficient yield reduces or pauses payment — never funded from capital |

`UBI-02` is the integrity clause. Funding distributions from capital or from later
contributions while presenting them as returns is the defining mechanic of a Ponzi
scheme, and the structure forbids it.

## Money movement

No document in any directory authorises money movement. Financial execution runs
through the gate under Charter Article 2.5 and `AGENTS.md`. No vote, ruling,
committee resolution or agent action substitutes for it.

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
