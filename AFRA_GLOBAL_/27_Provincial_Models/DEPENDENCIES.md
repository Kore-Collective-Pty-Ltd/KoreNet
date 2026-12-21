# Provincial Models — DEPENDENCIES

| Field | Value |
|---|---|
| **Title** | Provincial Models — DEPENDENCIES |
| **Document ID** | AFRA-27-DEPENDENCIES |
| **Version** | 1.0.0 |
| **Purpose** | Record what this directory needs and what needs it. |
| **Scope** | Directory `27_Provincial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 7.2, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Upstream — this directory depends on

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals

Work here cannot be completed or relied upon until these are satisfied. Starting
downstream work on an unsatisfied upstream dependency produces content that must
later be rebuilt.

## Downstream — these depend on this directory

- [`10_Healthcare`](../10_Healthcare/README.md) — Healthcare
- [`11_Education`](../11_Education/README.md) — Education
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`14_Housing`](../14_Housing/README.md) — Housing
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards

A change here propagates. Before changing anything load-bearing, check
`DEPENDENCY_GRAPH.md` and notify the downstream owners.

## Charter dependencies

Articles 3, 4.4, 7.2, 8.2 of the
[Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) bind this directory. A Charter
amendment to any of these triggers review of every document here (Charter A3).

## Data dependencies

| Dependency | Source of record | Status |
|---|---|---|
| Parameter registers (Article 4) | Charter | Largely `UNSET` — see Article 4 |
| Licensed datasets | `34_Data` source licensing register | Gap E6 open |
| Entity registrations | `31_Legal` entity register | Gaps E1–E3 open |

## External dependencies

| Dependency | Held by | Status |
|---|---|---|
| Regulatory permission | National regulators | Not yet obtained |
| Executed participation instruments | Competent national authorities | Not yet executed |
| Independent audit | Registered auditor | Not yet appointed (gap E5) |
| Data licences | Publishers | Not yet negotiated (gap E6) |

## Failure behaviour

Where a dependency's state is **unknown**, it is treated as **failed**
(Charter RISK-07, fail-closed). Work does not proceed on an assumption that an
unverified dependency is satisfied.
