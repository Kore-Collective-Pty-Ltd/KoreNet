# Performance Engine

| Field | Value |
|---|---|
| **Title** | Performance Engine — Measurement, Attribution and Honest Reporting |
| **Document ID** | AFRA-28-PERFORMANCE-ENGINE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document how performance is measured and attributed, and the constraints that stop measurement becoming advocacy. |
| **Scope** | Performance measurement and reporting. Excludes financial modelling (`08_Financial_Models`) and evaluation design (`33_Research`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 6 |
| **Owner** | Data Director |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. MEASUREMENT IS NOT ADVOCACY

A performance function inside the organisation it measures drifts toward
favourable measurement — not by dishonesty, but by a thousand defensible choices
about baselines, cohorts and periods.

The constraints in §4 exist to make those choices visible rather than to trust
that they were made well.

---

## 2. METRIC CONTRACT

Every metric has exactly one definition in the dictionary (`35_Dashboards`), and:

| Field | Requirement |
|---|---|
| Definition | One, canonical |
| Owner | Named individual |
| Source | Traceable to a source system |
| Baseline | Stated, with its date |
| Period | Complete and equivalent |
| Classification | Article 3.3 |
| Direction | Whether higher is better, stated |

A metric meaning different things in different views is a defect, not a nuance.

---

## 3. METRIC DOMAINS

| Domain | Examples |
|---|---|
| Delivery | Participants served, services delivered, coverage |
| Outcome | Health, education, housing, income outcomes |
| Operational | SLA attainment, incident rate, exception ageing |
| Financial | Cost ratio, distribution rate, corpus real value |
| Platform | Latency, availability, reconciliation completeness |
| Governance | Decisions minuted, audit findings closed, gate rejections |

The last row is unusual and deliberate. Gate rejections are a **health signal**,
not a failure count — a period with zero rejections more likely indicates the gate
is not being exercised than that nothing was ever proposed incorrectly.

---

## 4. CONSTRAINTS

| # | Constraint | Basis |
|---|---|---|
| 1 | Complete, equivalent periods only; incomplete periods flagged | Accuracy policy |
| 2 | Adverse results reported with equal prominence | REP-06 |
| 3 | Projections never presented as outcomes | REP-07 |
| 4 | No causal claim from correlation | Accuracy policy |
| 5 | Sample size and date range always reported | Accuracy policy |
| 6 | No percentages on samples too small to be meaningful | Accuracy policy |
| 7 | Restatements disclosed with reason and prior value | REP-04 |
| 8 | Baseline changes disclosed; never silently rebased | §4.8 |

### 4.1 On constraint 4

Causation is the most common overclaim in development reporting. That an outcome
improved after an intervention is not evidence the intervention caused it —
counterfactuals belong to `33_Research` under a pre-registered design, not to a
performance dashboard.

### 4.2 On constraint 8

Silent rebaselining makes any trend look like progress. A changed baseline is
disclosed alongside both series.

---

## 5. WHAT CANNOT BE MEASURED YET

| Metric class | Blocker |
|---|---|
| Outcome against national baseline | E6 — no licensed baseline data |
| Cost per participant | No participants; `FUND-*` all `UNSET` |
| Corpus real value | `INV-01`, `INFL-01` `UNSET` |
| Coverage rate | `POP-01..05` `UNSET` |
| Return achieved | No investment activity; Appendix B item 6 |

Recorded rather than substituted. A performance engine reporting figures it cannot
source is the fabrication defect wearing a dashboard.

Platform and governance metrics **can** be measured now — they draw on the
verified PostgreSQL estate and the fleet's own telemetry.

---

## 6. ATTRIBUTION

| Rule | Effect |
|---|---|
| Report contribution, not attribution, absent a counterfactual | No sole-credit claims |
| Name partners and co-funders | No absorbing others' delivery |
| Report displacement effects | Where activity substituted for existing provision |
| Report negative and null findings | REP-06 |

---

## 7. PUBLICATION

| Audience | Cadence | Additional requirement |
|---|---|---|
| Operational | Monthly | Source-traced |
| Board and Assembly | Quarterly | Assembly may publish dissent (power A7) |
| Funders | Quarterly | Same information, same time (`25_Investor_Relations`) |
| Public | Annual | Plain language (REP-05) |
| Audited | Annual | Registered auditor — blocked by gap E5 |

No figure is called audited until an audit report exists.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Metric dictionary | `../35_Dashboards/METRIC_DICTIONARY.md` |
| Telemetry | [BENJII_MASS.md](BENJII_MASS.md), MCP observability |
| Data lineage | [DATA_PLATFORM.md](DATA_PLATFORM.md) |
| Reporting standards | Charter Article 4.8 |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. `.github/instructions/accuracy-first-data-analysis.instructions.md`
3. [Data Platform](DATA_PLATFORM.md)
4. [../33_Research/EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Data Director | — | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../35_Dashboards/README.md](../35_Dashboards/README.md) | Renders these metrics |
| [../25_Investor_Relations/README.md](../25_Investor_Relations/README.md) | Funder reporting |
| [../33_Research/README.md](../33_Research/README.md) | Owns counterfactual design |
| [RISK_ENGINE.md](RISK_ENGINE.md) | Consumes variance signal |

## APPENDIX A — QUESTIONS EVERY REPORT MUST ANSWER

1. What period, and is it complete?
2. What is the baseline, and has it changed?
3. What is the sample size?
4. What is the source of each figure?
5. What is the evidence classification?
6. What went badly this period?
7. What would change this conclusion?

A report that cannot answer question 6 is not a performance report. It is
marketing with a table in it.
