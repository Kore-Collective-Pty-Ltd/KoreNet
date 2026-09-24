# Evaluation Standard

| Field | Value |
|---|---|
| **Title** | Evaluation Standard — Design, Ethics and Publication |
| **Document ID** | AFRA-33-EVALUATION-STANDARD |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Set the standard for evaluating whether programme interventions actually work, including when they do not. |
| **Scope** | Evaluation design, ethics and publication. Excludes routine performance reporting ([../28_AI/PERFORMANCE_ENGINE.md](../28_AI/PERFORMANCE_ENGINE.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 6 |
| **Owner** | Research Lead |
| **Assurance** | Independent Ethics Committee |
| **Generated** | 2026-09-07 |

---

## 1. THE DISTINCTION THAT MATTERS

| | Performance reporting | Evaluation |
|---|---|---|
| Question | What happened? | Did we cause it? |
| Method | Measurement | Counterfactual |
| Owner | Data Director | Research Lead |
| Can claim causation | **No** | Yes, if the design supports it |

Only evaluation can support a causal claim, and only where the design was capable
of detecting a null result. A study that could not have failed has not tested
anything.

---

## 2. DESIGN HIERARCHY

| Tier | Design | Causal strength |
|---|---|---|
| 1 | Randomised controlled trial | Strongest, where ethical and feasible |
| 2 | Quasi-experimental with a credible comparison group | Strong |
| 3 | Interrupted time series with a long pre-period | Moderate |
| 4 | Pre-post with a matched comparison | Weak |
| 5 | Pre-post without comparison | **No causal claim permitted** |

Tier 5 is permitted as description. It is never reported as impact.

### 2.1 On randomisation

Randomising who receives a benefit raises real ethical questions. It is
appropriate only where the programme genuinely cannot serve everyone at once —
which is usually true, and makes staged rollout an ethical randomisation
opportunity rather than a manufactured one.

Where randomisation is not ethical, the correct response is a weaker design
honestly labelled, not a strong claim from a weak design.

---

## 3. PRE-REGISTRATION

Every evaluation pre-registers, before data collection:

| Field | Purpose |
|---|---|
| Primary outcome | Exactly one, named in advance |
| Secondary outcomes | Listed, capped |
| Analysis method | Specified |
| Subgroups | Declared in advance |
| Sample size and power | Calculated |
| Stopping rules | Defined |

**Pre-registration is what makes a null result publishable rather than
embarrassing.** Without it, an unfavourable primary outcome can be quietly
replaced by a favourable secondary one, and nobody outside can tell.

Deviations are disclosed and explained.

---

## 4. ETHICS

| Requirement | Rule |
|---|---|
| Approval | Independent Ethics Committee, before any data collection |
| Consent | Informed, in the participant's language, freely given |
| Withdrawal | Available at any time, without losing any benefit |
| Benefit not conditional on participation | Absolute |
| Children | Additional safeguards; safeguarding policy applies |
| Data | Minimised, pseudonymised, protected (Charter P5) |
| Harm | Monitored; study stopped if harm emerges |

### 4.1 The non-conditionality rule

No participant's benefit may depend on taking part in research. A participant who
declines is served identically. Anything else makes consent coerced, whatever the
consent form says.

---

## 5. ANALYSIS CONSTRAINTS

Inherited from the accuracy-first policy and Charter Article 3:

1. Analyse only collected data; never impute a result from general knowledge.
2. Report sample size, date range and attrition.
3. Distinguish verified fact, calculated result, observed pattern and inference.
4. State the calculation for every reported figure.
5. Compare complete, equivalent periods.
6. No causal claim from correlation, timing or proximity.
7. Present alternative explanations where a pattern admits more than one.
8. Report conflicts between sources rather than choosing between them.
9. Where evidence is insufficient: *"This cannot be determined from the available
   data."*

---

## 6. PUBLICATION

| Rule | Basis |
|---|---|
| All completed evaluations published, whatever the result | Charter REP-06, EDU-07 |
| Null and negative findings published with equal prominence | REP-06 |
| Reviewers independent of programme funding | §6.1 |
| Data published where consent and privacy permit | Open by default |
| No suppression for reputational reasons | Entrenched |

### 6.1 Reviewer independence

A reviewer paid by the programme to review the programme is not independent,
regardless of integrity. Independence means no financial relationship, no
reporting line, and no expectation of future engagement contingent on the finding.

---

## 7. CURRENT STATE

| Item | Status |
|---|---|
| Ethics Committee | **Not yet constituted** — no evaluation may begin |
| Baseline data | Absent (Charter gap E6) |
| Participants | None enrolled |
| Evaluations underway | None |

No evaluation can begin until the Ethics Committee is constituted and baseline
data is licensed. Recorded rather than worked around: an evaluation without a
baseline cannot measure change, and one without ethics approval should not
collect data at all.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Accuracy policy | `.github/instructions/accuracy-first-data-analysis.instructions.md` |
| Baseline data | `34_Data` — gap E6 open |
| Safeguarding | `30_Policies` |
| Outcome frameworks | `10_Healthcare`, `11_Education`, `12_Economic_Development` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [../28_AI/PERFORMANCE_ENGINE.md](../28_AI/PERFORMANCE_ENGINE.md)
3. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)
4. [RESEARCH_ETHICS.md](RESEARCH_ETHICS.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Research Lead | — | PENDING | — |
| Independent Ethics Committee | — | **NOT YET CONSTITUTED** | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial standard |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../28_AI/PERFORMANCE_ENGINE.md](../28_AI/PERFORMANCE_ENGINE.md) | Owns measurement; defers causation here |
| [../10_Healthcare/OUTCOME_FRAMEWORK.md](../10_Healthcare/OUTCOME_FRAMEWORK.md) | Health outcomes |
| [../11_Education/OUTCOME_FRAMEWORK.md](../11_Education/OUTCOME_FRAMEWORK.md) | Education outcomes |
| [../30_Policies/RISK_REGISTER.md](../30_Policies/RISK_REGISTER.md) | R-01, R-09 |

## APPENDIX A — WHY NULL RESULTS ARE PUBLISHED

A programme that publishes only what worked produces an evidence base that cannot
be used — by itself or by anyone else — because nobody knows what was tried and
abandoned.

Publishing null results costs reputation in the short term and buys the only thing
that makes the evidence base worth having: the ability to distinguish an
intervention that works from one that has simply never been reported failing.
