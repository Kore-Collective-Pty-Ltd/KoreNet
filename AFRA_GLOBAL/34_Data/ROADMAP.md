# Data — ROADMAP

| Field | Value |
|---|---|
| **Title** | Data — ROADMAP |
| **Document ID** | AFRA-34-ROADMAP |
| **Version** | 1.0.0 |
| **Purpose** | Sequence delivery through horizons with explicit gates. |
| **Scope** | Directory `34_Data` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.3, 4.4, 4.5, 5.1, 9.1 |
| **Owner** | Data Director |
| **Assurance** | Chief Compliance Officer |
| **Generated** | 2026-09-08 |

---

## Horizons

Horizons are **gated, not dated**. A horizon completes when its gate criteria are
evidenced, not when a calendar date passes. Dates are added once funding and
eligibility are secured — committing to a date before then produces the
plan-versus-actual divergence Charter REP-07 forbids.

| Horizon | Milestone | Status | Evidence |
|---|---|---|---|
| H1 | Data governance, catalogue and licensing register established | Not started | — |
| H2 | Priority datasets licensed and ingested (closes gap E6) | Not started | — |
| H3 | Lineage operating end to end from source to published figure | Not started | — |
| H4 | Independent data protection audit passed | Not started | — |

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. Chief Compliance Officer has reviewed and recorded the outcome.

## Dependencies on other horizons

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance

## Known risks to this roadmap

| Risk | Description |
|---|---|
| **Unlicensed use** | Publishing from data the programme has no right to use |
| **Broken lineage** | Published figures that cannot be traced to source |
| **Residency breach** | Personal data crossing borders without lawful basis |

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
