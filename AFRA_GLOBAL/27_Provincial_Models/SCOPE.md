# Provincial Models — SCOPE

| Field | Value |
|---|---|
| **Title** | Provincial Models — SCOPE |
| **Document ID** | AFRA-27-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `27_Provincial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.4, 7.2, 8.2 |
| **Owner** | Regional Directors |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Scope statement

Take the programme to province and district level with data and delivery capacity that actually reach there.

## Within scope

- Provincial eligibility assessment
- Provincial delivery models
- Sub-national partner contracting
- Local baseline data
- Provincial monitoring

## Explicitly out of scope

- Provinces in ineligible countries
- Provinces without sourced baseline data

Work matching an out-of-scope item belongs to another directory. Producing it
here creates duplicate, divergent sources of truth — which is the failure this
boundary exists to prevent.

## Boundary rules

1. Where scope overlaps another directory, the **upstream** directory owns the
   definition and this directory consumes it.
2. Scope changes require the Owner's agreement and a `GENERATION_LOG.md` entry.
3. Scope may not be widened to cover a gap in another directory. Fix the gap
   where it is.
4. Nothing in this scope authorises money movement. Financial execution is gated
   under Charter Article 2.5 and the runbook gate in `AGENTS.md`.

## Constraints inherited from the Charter

Articles 3, 4.4, 7.2, 8.2 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals

**Downstream (depend on this directory):**

- [`10_Healthcare`](../10_Healthcare/README.md) — Healthcare
- [`11_Education`](../11_Education/README.md) — Education
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`14_Housing`](../14_Housing/README.md) — Housing
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards
