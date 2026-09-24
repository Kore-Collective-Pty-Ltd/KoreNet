# Atlas — SCOPE

| Field | Value |
|---|---|
| **Title** | Atlas — SCOPE |
| **Document ID** | AFRA-18-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `18_Atlas` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Scope statement

Hold the programme's geographic and statistical picture of the world - sourced, licensed, and honest about what is missing.

## Within scope

- Global and continental atlases
- Country, region and province structures
- Population, economic and development indicators
- Map and data standards
- Source licensing register

## Explicitly out of scope

- Unlicensed datasets
- Interpolated or back-filled indicators
- Any implication of programme jurisdiction over territory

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

Articles 3, 4.3, 4.4, 9.1 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`34_Data`](../34_Data/README.md) — Data

**Downstream (depend on this directory):**

- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`24_Presentations`](../24_Presentations/README.md) — Presentations
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards
