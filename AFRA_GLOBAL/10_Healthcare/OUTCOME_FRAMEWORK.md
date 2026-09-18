# Outcome Framework — Healthcare

| Field | Value |
|---|---|
| **Title** | Healthcare Outcome Framework — What Is Measured and What Is Not Claimed |
| **Document ID** | AFRA-10-OUTCOME-FRAMEWORK |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Define the health outcomes the programme measures, how, and the limits on what may be claimed from them. |
| **Scope** | Healthcare outcome measurement. Excludes clinical governance (`CLINICAL_GOVERNANCE.md`) and causal evaluation ([../33_Research/EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.8, 6.2 |
| **Owner** | Health Director |
| **Assurance** | Clinical Governance Committee |
| **Generated** | 2026-09-07 |

---

## 1. THE CONSTRAINT THAT SHAPES THIS DOCUMENT

Charter HLTH-06: **no health outcome is published without cited evidence.**

Health claims are the highest-consequence claims a development programme makes. A
wrong figure on settlement volumes is an accounting error; a wrong figure on
treatment outcomes changes what people do about their own health.

---

## 2. OUTCOME DOMAINS

| Domain | Indicator class | Requires |
|---|---|---|
| Access | Coverage, distance to service, waiting time | Service records |
| Utilisation | Consultations, treatments delivered | Service records |
| Quality | Protocol adherence, adverse event rate | Clinical audit |
| Continuity | Follow-up completion, referral closure | Service records |
| Outcome | Condition-specific clinical measures | Clinical records + baseline |
| Experience | Patient-reported experience | Survey, ethics-approved |
| Equity | Outcome variation across cohorts | Disaggregated data |

### 2.1 Equity is measured, not assumed

An aggregate improvement can conceal a worsening for a subgroup. Every outcome is
reported disaggregated where sample size permits, and where it does not, that is
stated rather than glossed.

---

## 3. MEASUREMENT RULES

| # | Rule | Basis |
|---|---|---|
| 1 | Every indicator has one definition, one owner, one source | Metric contract |
| 2 | Baseline stated with its date; never silently rebased | REP-04 |
| 3 | Complete, equivalent periods only | Accuracy policy |
| 4 | Sample size and date range always reported | Accuracy policy |
| 5 | No percentages on samples too small to be meaningful | Accuracy policy |
| 6 | Adverse and null results reported with equal prominence | REP-06 |
| 7 | No causal claim without a design that supports it | EVALUATION_STANDARD §2 |
| 8 | Clinical data used per national health-data law | HLTH-04 |

### 3.1 Adverse events

Adverse events are reported to the national regulator **and** to the Audit Branch
(HLTH-08). They are never handled solely within the delivery line. An adverse
event rate of zero is treated as a reporting failure until independently
confirmed.

---

## 4. WHAT MAY NOT BE CLAIMED

1. That a health outcome improved **because of** the programme, absent a design
   capable of showing it.
2. Any outcome figure without a cited source (HLTH-06).
3. Efficacy of any treatment, device or protocol not approved in that
   jurisdiction (HLTH-05).
4. That the programme delivers care — it **funds and coordinates** care delivered
   by licensed practitioners (HLTH-02).
5. Sole credit where care was co-delivered with national services or partners.

### 4.1 On item 4

The distinction is legal, not presentational. The programme does not practise
medicine. Outcome language that implies otherwise misrepresents who is clinically
accountable for a patient.

---

## 5. DISAGGREGATION

Where sample size permits, outcomes are reported by: sex, age band, disability
status, geography (urban/rural), and displacement status.

Where it does not permit, the indicator is reported aggregate-only **with the
limitation stated** — not silently aggregated.

---

## 6. CURRENT STATE

| Item | Status |
|---|---|
| Services delivered | None |
| Participants | None |
| Baseline data | Absent — Charter gap E6 |
| Clinical Governance Committee | Not constituted |
| Measurable now | Nothing |

No health outcome can currently be measured. There is no baseline, no cohort and
no service. Stated plainly because an outcome framework without data is a plan,
not a measurement.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Healthcare rules HLTH-01..08 | Charter Article 6.2 |
| Baseline data | `../34_Data/DATA_CATALOGUE.md` — gap E6 |
| Causal design | [../33_Research/EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md) |
| Ethics approval | [../33_Research/RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md) |
| Measurement engine | [../28_AI/PERFORMANCE_ENGINE.md](../28_AI/PERFORMANCE_ENGINE.md) |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [../33_Research/EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md)
3. [../28_AI/PERFORMANCE_ENGINE.md](../28_AI/PERFORMANCE_ENGINE.md)
4. [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Health Director | — | PENDING | — |
| Clinical Governance Committee | — | **NOT YET CONSTITUTED** | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial framework |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../11_Education/OUTCOME_FRAMEWORK.md](../11_Education/OUTCOME_FRAMEWORK.md) | Parallel framework |
| [../33_Research/EVALUATION_STANDARD.md](../33_Research/EVALUATION_STANDARD.md) | Owns causal claims |
| [../35_Dashboards/README.md](../35_Dashboards/README.md) | Renders these indicators |
| [../30_Policies/RISK_REGISTER.md](../30_Policies/RISK_REGISTER.md) | R-06 |

## APPENDIX A — PUBLICATION CHECKLIST

Before any health outcome is published:

1. Source cited for every figure.
2. Baseline stated, with date.
3. Sample size and period stated.
4. Disaggregated, or the limitation stated.
5. Adverse events included.
6. Causal language checked against the study design.
7. Clinical accountability correctly attributed.
8. Clinical Governance Committee sign-off recorded.
