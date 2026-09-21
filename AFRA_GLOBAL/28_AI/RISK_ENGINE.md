# Risk Engine

| Field | Value |
|---|---|
| **Title** | Risk Engine — Scoring, Thresholds and Escalation |
| **Document ID** | AFRA-28-RISK-ENGINE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document how risk is scored, where thresholds bind, and what the engine does when it cannot score. |
| **Scope** | Automated risk assessment and escalation. Excludes the programme risk register (`30_Policies`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.7, 8 |
| **Owner** | Chief Compliance Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. SCOPE OF AUTOMATED RISK

The engine **scores and escalates**. It does not accept risk — acceptance is a
human decision recorded against a named owner (Charter RISK-03).

An engine that could accept risk on the programme's behalf would be an engine that
could authorise its own exposure.

---

## 2. CATEGORIES

### 2.1 Financial (Charter RISK-04)

| Category | Signal source |
|---|---|
| Market | `koreoracle_getMarketData`, price feeds |
| Credit | Counterparty exposure |
| Liquidity | `liq_*` intelligence, `tos_getLiquidityCoverage` |
| Currency | FX cross-rates, `CUR-03` |
| Concentration | Exposure by counterparty against `RISK-08` limits |
| Counterparty | `cpty_concentration` |
| Operational | Incident and exception rates |
| Model | Model governance, backtest variance |

### 2.2 Non-financial (Charter RISK-05)

Legal/regulatory, sanctions, fraud, safeguarding, political, climate,
reputational, key-person.

---

## 3. SCORING

Likelihood × impact on a documented scale (Charter RISK-02). Every scored risk
carries:

| Field | Requirement |
|---|---|
| Likelihood | Scored against the published scale |
| Impact | Scored against the published scale |
| Owner | Named individual — never a team |
| Review date | Honoured, not aspirational |
| Evidence | Article 3.3 classification |
| Confidence | High / Moderate / Low |

### 3.1 Unscoreable risk

Where the engine cannot score — missing data, unknown control state — it returns
**`UNSCORED`** and escalates. It does not assign a default, and it never assigns
"low" to mean "unknown".

A risk register full of confident low scores derived from absent data is more
dangerous than an empty one, because it looks like assurance.

---

## 4. THRESHOLDS AND HARD LIMITS

| Limit | Rule | Breach behaviour |
|---|---|---|
| Concentration | Set **before** capital is deployed (RISK-08) | Block, escalate |
| Corpus encroachment | Prohibited (CAP-01..04) | Block, escalate to Owner |
| Distribution from capital | Prohibited (UBI-02) | Block, immediate escalation |
| Sanctions exposure | Absolute (CE-03) | Block, refer to authorities |
| Unlicensed activity | Absolute (CE-02, S6) | Block, escalate |
| Committed horizon unfunded | Prohibited (SUS-01, UBI-08) | Block enrolment |

These are **blocks**, not warnings. A threshold that only warns is a threshold the
system will cross under pressure.

---

## 5. STRESS TESTING

Every stress test states its scenario, method and assumptions, and is labelled
`ASSUMPTION` (Charter RISK-06).

**Currently not runnable.** `INV-01` (target real return) is `UNSET`, and Charter
Article 4.2 forbids modelling on an invented return. Stress scenarios can be
*defined* now; they cannot be *run* until an approved Investment Policy Statement
sets the parameter.

Recorded here rather than worked around, because a stress test on a fabricated
return produces reassurance with no basis.

---

## 6. ESCALATION

Immediate, without waiting for a cycle:

1. Suspected breach of Charter Article 3 or Appendix B.
2. Safeguarding concern.
3. Suspected sanctions or AML breach.
4. Distribution funded from corpus or new contributions.
5. Externally published figure that cannot be traced to source.
6. Any control whose state is unknown (fail-closed, RISK-07).

Routes to `korenet-compliance-errors` and to Audit directly, **not** via the
Executive.

---

## 7. INPUTS FROM MASS

MASS supplies anomaly correlation and situational signal. These are `INTERNAL`
and advisory — they raise a risk for scoring; they do not constitute a score.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Risk standards | Charter Article 4.7 |
| Financial doctrine | Charter Article 8 |
| Anomaly signal | [BENJII_MASS.md](BENJII_MASS.md) |
| Risk register | `../30_Policies/RISK_REGISTER.md` |
| Parameters | Charter Article 4 — largely `UNSET` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Compliance Engine](COMPLIANCE_ENGINE.md)
3. [Decision Engine](DECISION_ENGINE.md)
4. [../00_Programme_Governance/MASTER_FINANCIAL_MAP.md](../00_Programme_Governance/MASTER_FINANCIAL_MAP.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Compliance Officer | — | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [COMPLIANCE_ENGINE.md](COMPLIANCE_ENGINE.md) | Enforces §4 blocks |
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | Consumes risk scores |
| [../08_Financial_Models/README.md](../08_Financial_Models/README.md) | Stress test consumer |
| [../30_Policies/RISK_REGISTER.md](../30_Policies/RISK_REGISTER.md) | Register of record |

## APPENDIX A — UNKNOWN IS NOT LOW

| Situation | Correct score | Wrong score |
|---|---|---|
| Control state unverifiable | `UNSCORED`, escalate | Low |
| No historical data | `UNSCORED`, escalate | Low |
| Counterparty unassessed | `UNSCORED`, block onboarding | Medium |
| Licence status unconfirmed | Blocked, unlicensed assumed | Low |
| Return assumption absent | Cannot model | Use a "reasonable" figure |

The right-hand column is how risk functions fail — not by mis-scoring, but by
scoring at all when they should have refused.
