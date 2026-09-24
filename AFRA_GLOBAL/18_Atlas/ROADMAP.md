# Atlas — ROADMAP

| Field | Value |
|---|---|
| **Title** | Atlas — ROADMAP |
| **Document ID** | AFRA-18-ROADMAP |
| **Version** | 1.0.0 |
| **Purpose** | Sequence delivery through horizons with explicit gates. |
| **Scope** | Directory `18_Atlas` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Research Lead |
| **Generated** | 2026-09-08 |

---

## Horizons

Horizons are **gated, not dated**. A horizon completes when its gate criteria are
evidenced, not when a calendar date passes. Dates are added once funding and
eligibility are secured — committing to a date before then produces the
plan-versus-actual divergence Charter REP-07 forbids.

| Horizon | Milestone | Status | Evidence |
|---|---|---|---|
| H1 | Data standard approved; source licences negotiated (closes gap E6) | Not started | — |
| H2 | Africa and Asia atlases built from licensed sources | Not started | — |
| H3 | All seven atlases complete with coverage gaps declared | Not started | — |
| H4 | Refresh cycle operating on publisher vintages | Not started | — |

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. Research Lead has reviewed and recorded the outcome.

## Dependencies on other horizons

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`19_GIS`](../19_GIS/README.md) — Geographic Information Systems
- [`34_Data`](../34_Data/README.md) — Data

## Known risks to this roadmap

| Risk | Description |
|---|---|
| **Fabricated indicators** | Populating atlases from recall rather than licensed data |
| **Boundary claim** | Silently resolving a disputed border |
| **Licence breach** | Publishing data beyond the terms it was licensed under |

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
