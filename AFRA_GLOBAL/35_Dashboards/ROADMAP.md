# Dashboards — ROADMAP

| Field | Value |
|---|---|
| **Title** | Dashboards — ROADMAP |
| **Document ID** | AFRA-35-ROADMAP |
| **Version** | 1.0.0 |
| **Purpose** | Sequence delivery through horizons with explicit gates. |
| **Scope** | Directory `35_Dashboards` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 9.2 |
| **Owner** | Data Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-08 |

---

## Horizons

Horizons are **gated, not dated**. A horizon completes when its gate criteria are
evidenced, not when a calendar date passes. Dates are added once funding and
eligibility are secured — committing to a date before then produces the
plan-versus-actual divergence Charter REP-07 forbids.

| Horizon | Milestone | Status | Evidence |
|---|---|---|---|
| H1 | Metric dictionary and dashboard architecture approved | Not started | — |
| H2 | Executive dashboard live against source systems | Not started | — |
| H3 | Domain dashboards operating with freshness signals | Not started | — |
| H4 | Public transparency reporting published | Not started | — |

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. Audit Branch has reviewed and recorded the outcome.

## Dependencies on other horizons

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`34_Data`](../34_Data/README.md) — Data
- [`35_Dashboards`](../35_Dashboards/README.md) — Dashboards

## Known risks to this roadmap

| Risk | Description |
|---|---|
| **Metric divergence** | The same metric meaning different things in different views |
| **Stale confidence** | Dashboards presenting old data as current |
| **Selective display** | Adverse indicators quietly removed from executive views |

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
