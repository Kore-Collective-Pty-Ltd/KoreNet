# Financial Models — ROADMAP

| Field | Value |
|---|---|
| **Title** | Financial Models — ROADMAP |
| **Document ID** | AFRA-08-ROADMAP |
| **Version** | 1.0.0 |
| **Purpose** | Sequence delivery through horizons with explicit gates. |
| **Scope** | Directory `08_Financial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 |
| **Owner** | Finance Director |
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
| H1 | Model governance and parameter registers populated with sourced inputs | Not started | — |
| H2 | Global and regional models built and independently rebuilt | Not started | — |
| H3 | Stress and sensitivity library complete; break-points identified | Not started | — |
| H4 | Models reconciled to actuals each period | Not started | — |

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. Audit Branch has reviewed and recorded the outcome.

## Dependencies on other horizons

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`34_Data`](../34_Data/README.md) — Data

## Known risks to this roadmap

| Risk | Description |
|---|---|
| **Invented inputs** | Modelling on assumed returns or population before sourcing (E6) |
| **Corpus encroachment** | Models that quietly fund distributions from capital |
| **Single-scenario bias** | Presenting only the case in which the programme succeeds |

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
