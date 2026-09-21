# Dashboards — SCOPE

| Field | Value |
|---|---|
| **Title** | Dashboards — SCOPE |
| **Document ID** | AFRA-35-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `35_Dashboards` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 9.2 |
| **Owner** | Data Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Scope statement

Show the programme's real state to those accountable for it - including what is not working.

## Within scope

- Executive and board dashboards
- Domain operational dashboards
- Public transparency reporting
- Metric definitions
- Data freshness and quality signals

## Explicitly out of scope

- Vanity metrics
- Dashboards fed by manual spreadsheets
- Hiding adverse indicators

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

Articles 3, 4.8, 9.2 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`34_Data`](../34_Data/README.md) — Data
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards

**Downstream (depend on this directory):**

- [`09_Governance`](../09_Governance/README.md) — Operational Governance
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`29_Operations`](../29_Operations/README.md) — Operations
