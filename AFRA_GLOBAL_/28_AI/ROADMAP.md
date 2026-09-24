# AI Operating System — ROADMAP

| Field | Value |
|---|---|
| **Title** | AI Operating System — ROADMAP |
| **Document ID** | AFRA-28-ROADMAP |
| **Version** | 1.0.0 |
| **Purpose** | Sequence delivery through horizons with explicit gates. |
| **Scope** | Directory `28_AI` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.4, 1.5, 1.6, 2.5, 3 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-08 |

---

## Horizons

Horizons are **gated, not dated**. A horizon completes when its gate criteria are
evidenced, not when a calendar date passes. Dates are added once funding and
eligibility are secured — committing to a date before then produces the
plan-versus-actual divergence Charter REP-07 forbids.

| Horizon | Milestone | Status | Evidence |
|---|---|---|---|
| H1 | Agent architecture documented against the live fleet manifests | Not started | — |
| H2 | Decision, workflow and compliance engines specified and traced | Not started | — |
| H3 | Engines operating in shadow mode with full audit | Not started | — |
| H4 | Independent AI governance review passed | Not started | — |

## Gate criteria

A horizon may not be declared complete unless **all** of the following hold:

1. Every milestone deliverable exists and carries an Article 3.3 classification.
2. No `UNSET` parameter is being relied upon as if it were set.
3. The quality criteria in `QUALITY_STANDARD.md` are met and evidenced.
4. Upstream dependencies in `DEPENDENCIES.md` are satisfied.
5. Programme Owner has reviewed and recorded the outcome.

## Dependencies on other horizons

- [`00_Programme_Governance`](../00_Programme_Governance/README.md) — Programme Governance
- [`34_Data`](../34_Data/README.md) — Data

## Known risks to this roadmap

| Risk | Description |
|---|---|
| **Governance drift** | Documentation diverging from the binding agent manifests |
| **Ungated automation** | Automation reaching an irreversible action without the gate |
| **Self-amendment** | An agent modifying its own authority (forbidden) |

## Blockers

Programme-wide evidence gaps E1–E6 (Charter Article 3.5) are open. Until they
close, no horizon in any directory may be presented as delivering a recognised,
funded, insured, audited or operational capability.
