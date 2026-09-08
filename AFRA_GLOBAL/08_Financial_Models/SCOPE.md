# Financial Models — SCOPE

| Field | Value |
|---|---|
| **Title** | Financial Models — SCOPE |
| **Document ID** | AFRA-08-SCOPE |
| **Version** | 1.0.0 |
| **Purpose** | Define precisely what this directory covers and what it excludes. |
| **Scope** | Directory `08_Financial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 |
| **Owner** | Finance Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Scope statement

Model the programme's economics honestly - including the scenarios in which it does not work.

## Within scope

- Global and regional models
- Country, provincial, city, district, community templates
- Endowment model and stress tests
- Scenario and sensitivity analysis
- Model governance and version control

## Explicitly out of scope

- Accounting records
- Actual reporting (see 29)
- Investment execution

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

Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 bind all work in this directory.

## Related directories

**Upstream (this directory depends on):**

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`34_Data`](../34_Data/README.md) — Data

**Downstream (depend on this directory):**

- [`07_Prospectus`](../07_Prospectus/README.md) — Prospectus
- [`12_Economic_Development`](../12_Economic_Development/README.md) — Economic Development
- [`25_Investor_Relations`](../25_Investor_Relations/README.md) — Investor Relations
- [`26_Country_Proposals`](../26_Country_Proposals/README.md) — Country Proposals
- [`27_Provincial_Models`](../27_Provincial_Models/README.md) — Provincial Models
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards
