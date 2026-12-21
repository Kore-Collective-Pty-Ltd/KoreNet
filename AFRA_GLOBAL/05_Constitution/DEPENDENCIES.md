# Global Constitution — DEPENDENCIES

| Field | Value |
|---|---|
| **Title** | Global Constitution — DEPENDENCIES |
| **Document ID** | AFRA-05-DEPENDENCIES |
| **Version** | 1.0.0 |
| **Purpose** | Record what this directory needs and what needs it. |
| **Scope** | Directory `05_Constitution` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 2.5, 5, 10 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Generated** | 2026-09-08 |

---

## Upstream — this directory depends on

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`01_Founding_Documents`](../01_Founding_Documents/README.md) — Founding Documents

Work here cannot be completed or relied upon until these are satisfied. Starting
downstream work on an unsatisfied upstream dependency produces content that must
later be rebuilt.

## Downstream — these depend on this directory

- [`06_Treaties`](../06_Treaties/README.md) — Treaties and Instruments
- [`09_Governance`](../09_Governance/README.md) — Operational Governance
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`30_Policies`](../30_Policies/README.md) — Policies
- [`31_Legal`](../31_Legal/README.md) — Legal

A change here propagates. Before changing anything load-bearing, check
`DEPENDENCY_GRAPH.md` and notify the downstream owners.

## Charter dependencies

Articles 2.4, 2.5, 5, 10 of the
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
