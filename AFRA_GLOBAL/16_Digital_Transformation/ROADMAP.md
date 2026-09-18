# Digital Transformation — ROADMAP

| Field | Value |
|---|---|
| **Title** | Digital Transformation — ROADMAP |
| **Document ID** | AFRA-16-ROADMAP |
| **Version** | 1.0.0 |
| **Purpose** | Sequence delivery through horizons with explicit gates. |
| **Scope** | Directory `16_Digital_Transformation` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 5.2, 6.1 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Security and Audit |
| **Generated** | 2026-09-08 |

---

## Horizons

Horizons are **gated, not dated**. A horizon completes when its gate criteria are
evidenced, not when a calendar date passes. Dates are added once funding and
eligibility are secured — committing to a date before then produces the
plan-versus-actual divergence Charter REP-07 forbids.

| Horizon | Milestone | Status | Evidence |
|---|---|---|---|
| H1 | Identity, security and data-residency architecture approved | Not started | — |
| H2 | Payment rails proven with reconciliation in pilot | Not started | — |
| H3 | Services digitised with non-digital fallback maintained | Not started | — |
| H4 | Independent security and privacy audit passed | Not started | — |

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. Security and Audit has reviewed and recorded the outcome.

## Dependencies on other horizons

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`02_Strategy`](../02_Strategy/README.md) — Strategy
- [`28_AI`](../28_AI/README.md) — AI Operating System
- [`34_Data`](../34_Data/README.md) — Data

## Known risks to this roadmap

| Risk | Description |
|---|---|
| **Exclusion by digitisation** | Digital-only access barring the least connected |
| **Data sovereignty breach** | Participant data leaving the jurisdiction unlawfully |
| **Unlicensed payments** | Moving participant funds outside regulated rails |

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
