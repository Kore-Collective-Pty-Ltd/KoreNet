# Data — SCOPE

| Field | Value |
|---|---|
| **Title** | Data — SCOPE |
| **Document ID** | AFRA-34-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `34_Data` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-08 |

---

## Scope statement

Govern the programme's data - its sources, licences, quality, protection and lineage.

## Within scope

- Data governance and ownership
- Source licensing
- Data quality and lineage
- Data protection and residency
- Master data and reference standards

## Explicitly out of scope

- Unlicensed data use
- Personal data beyond minimum necessary
- Cross-border transfer without lawful basis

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

Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance

**Downstream (depend on this directory):**

- [`08_Financial_Models`](../08_Financial_Models/README.md) — Financial Models
- [`16_Digital_Transformation`](../16_Digital_Transformation/README.md) — Digital Transformation
- [`18_Atlas`](../18_Atlas/README.md) — Atlas
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`28_AI`](../28_AI/README.md) — AI Operating System
- [`33_Research`](../33_Research/README.md) — Research
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards
