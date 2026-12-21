# Risk Register

| Field | Value |
|---|---|
| **Title** | Risk Register — Programme Risks, Owners and Review |
| **Document ID** | AFRA-30-RISK-REGISTER |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Hold the single programme risk register, with a named owner and review date on every entry. |
| **Scope** | Programme-level risks. Domain risks are held in each domain's `ROADMAP.md` and escalate here when material. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.7, 8 |
| **Owner** | Company Secretary |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. SCORING SCALE

| Likelihood | Meaning | Impact | Meaning |
|---|---|---|---|
| 5 Almost certain | Expected in normal operation | 5 Severe | Programme-ending or serious harm to a person |
| 4 Likely | More likely than not | 4 Major | Material loss, regulatory action, participant harm |
| 3 Possible | Could occur | 3 Moderate | Contained loss or delay |
| 2 Unlikely | Not expected | 2 Minor | Absorbed within tolerance |
| 1 Rare | Exceptional | 1 Negligible | No material effect |

**Score = Likelihood × Impact.** Where a risk cannot be scored, it is recorded
`UNSCORED` and escalated. It is never defaulted to low (see [Risk Engine](../28_AI/RISK_ENGINE.md) §3.1).

| Band | Score | Response |
|---|---|---|
| Critical | 20–25 | Owner decision required; activity blocked pending treatment |
| High | 12–16 | Treatment plan with named owner and date |
| Medium | 6–10 | Managed and monitored |
| Low | 1–5 | Accepted, reviewed periodically |

---

## 2. REGISTER

Evidence scope: these are proposed risk scenarios and draft assessment values,
not measured likelihoods, verified incidents or proof of implemented treatments.
Scores are `ASSUMPTION` pending owner rationale and dated review; referenced
controls state required/design treatments, not live assurance. Role labels require
confirmed individual ownership. Charter evidence gaps are recorded source gaps,
not findings that entities, licences, funds or counterparties do not exist.

### 2.1 Critical

| ID | Risk | L | I | Score | Owner | Treatment | Review |
|---|---|---|---|---|---|---|---|
| R-01 | **Fabricated figures enter programme documents.** Repository has a documented history of fabricated financial artefacts. | 4 | 5 | 20 | Data Director | Charter Art. 3 entrenched; `brand.chart()` raises on unsourced charts; Appendix B blocked at fact-check | Each release |
| R-02 | **Distributions funded from corpus or new contributions**, presented as returns — the Ponzi mechanic. | 2 | 5 | 10→**Critical by nature** | Finance Director | UBI-01/02 and CAP-01..04 entrenched; hard block in Risk Engine §4 | Monthly |
| R-03 | **Programme asserts recognition, licensing or audit without verified evidence.** Charter E1–E5 identify evidence gaps, not proven absence. | 4 | 5 | 20 | The Jurist | Charter L1/L4, Appendix B; no external claim without counterparty artefact | Monthly |
| R-04 | **Operating without required licence in a jurisdiction.** | 3 | 5 | 15 | Chief Compliance Officer | CE-02 absolute; no entry on partial assessment | Per country |
| R-05 | **Sanctions exposure.** | 2 | 5 | 10→**Critical by nature** | Chief Compliance Officer | CE-03 absolute; continuous screening; direct referral route | Continuous |
| R-06 | **Safeguarding failure** in education, healthcare or housing delivery. | 3 | 5 | 15 | Education / Health Directors | EDU-04 before enrolment; JUDICIAL K7 immediate referral to authorities | Monthly |

> R-02 and R-05 are shown as Critical by nature, not by the numerical band.
> Some risks are unacceptable at any likelihood, and letting a low likelihood
> lower the response is how they eventually occur.

Section placement is not a verified residual-risk assessment. R-04 and R-06 are
listed for critical attention despite their numerical band; R-15's "treated" label
does not evidence reduced risk. Preserve the stricter controls pending a documented
human assessment; do not infer accepted or reduced exposure from layout.

### 2.2 High

| ID | Risk | L | I | Score | Owner | Treatment | Review |
|---|---|---|---|---|---|---|---|
| R-07 | **Judicial Panel construed as a court**, exposing members and depriving participants of real remedy. | 3 | 5 | 15 | The Jurist | JUDICIAL §1, §3.2 entrenched; external legal review required before it sits | Before operation |
| R-08 | **Unfunded commitment** to a cohort or country. | 4 | 4 | 16 | Finance Director | SUS-01, UBI-08; enrolment blocked until horizon funded | Per commitment |
| R-09 | **Atlas published with unsourced indicators.** Gap E6 open. | 4 | 4 | 16 | Data Director | ATL-02/07/08; tooling refuses unsourced charts | Each release |
| R-10 | **Financial model run on an invented return.** `INV-01` `UNSET`. | 4 | 4 | 16 | Finance Director | Art. 4.2 blocks modelling until IPS approved | Until IPS |
| R-11 | **Agent authority widened without gate**, or governance drift between repo and deployed manifest. | 3 | 5 | 15 | Chief Technology Officer | Permanent gate; agents fail closed if governance unresolvable | Each deploy |
| R-12 | **Third-party mark used without permission**, implying endorsement. | 3 | 4 | 12 | Brand Director | BR-04, BR-06 | Each asset |
| R-13 | **Assembly becomes decorative**, participants disengage. | 4 | 3 | 12 | Company Secretary | Powers A1–A8 binding and entrenched | Each term |
| R-14 | **Data residency or protection breach.** | 3 | 4 | 12 | Data Director | S4, P5; residency enforced; minimisation | Quarterly |

### 2.3 Medium

| ID | Risk | L | I | Score | Owner | Treatment | Review |
|---|---|---|---|---|---|---|---|
| R-15 | Key-person dependency on the Programme Owner. | 4 | 4 | **16**→treated | Company Secretary | Succession under AMENDMENT_PROCESS §7 | Annual |
| R-16 | Delivery partner failure or lack of accountability. | 3 | 3 | 9 | Regional Directors | PE-04 partner standard | Quarterly |
| R-17 | MCP wrapper false negatives corrupt a catalogue. | 3 | 3 | 9 | Data Director | Direct queries; documented in DATA_CATALOGUE §2.4 | Each survey |
| R-18 | Automated remediation escalates privileges on repeated failure. | 2 | 4 | 8 | Chief Technology Officer | AUTOMATION_ENGINE §5 caps and escalates | Quarterly |
| R-19 | Metric divergence across dashboards. | 3 | 3 | 9 | Data Director | Single metric dictionary | Quarterly |
| R-20 | Climate or environmental overclaim (greenwashing). | 3 | 3 | 9 | Sustainability Director | No neutrality claim without verified retirement | Each release |

### 2.4 Unscored — escalated

| ID | Risk | Why unscored | Owner |
|---|---|---|---|
| R-21 | Legal standing of the UAK and Kingdom of the Philippine Islands | No verified constituting or recognition instrument supplied in this register (E1, E2) | The Jurist |
| R-22 | NOMFC entity capacity to contract | No verified registration certificate supplied in this register (E3) | The Jurist |
| R-23 | Counterparty and custody exposure | No verified banking or custody relationship evidence supplied in this register (E4) | Finance Director |
| R-24 | Financial position | No verified audited statements supplied in this register (E5) | Finance Director |

These are `UNSCORED` because the underlying facts are unknown, and Charter
RISK-07 requires an unknown control state to be treated as failed rather than as
low. That reliance rule does not establish the absence of the underlying facts.

---

## 3. REGISTER RULES

1. Every entry has a **named individual** owner — never a team.
2. Every entry has a review date, and the date is honoured.
3. Risks are escalated when unscoreable, never defaulted.
4. Acceptance is a human decision, recorded with the exposure accepted.
5. Closed risks remain in the register, marked closed with the reason.
6. Domain risks escalate here when they become material to the programme.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Risk standards | Charter Article 4.7 |
| Financial doctrine | Charter Article 8 |
| Evidence gaps E1–E6 | Charter Article 3.5 |
| Scoring automation | [../28_AI/RISK_ENGINE.md](../28_AI/RISK_ENGINE.md) |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [../28_AI/RISK_ENGINE.md](../28_AI/RISK_ENGINE.md)
3. [../28_AI/COMPLIANCE_ENGINE.md](../28_AI/COMPLIANCE_ENGINE.md)
4. [../05_Constitution/JUDICIAL_FRAMEWORK.md](../05_Constitution/JUDICIAL_FRAMEWORK.md)

Source scope: internal Charter, design controls and draft risk assessments only.
No external legal opinion or current implementation audit is supplied here.
Validate each treatment against its actual implementation and each legal question
with qualified counsel before claiming assurance; no authority is changed here.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Company Secretary | — | PENDING | — |
| Audit Branch | — | No verified constitution or approval supplied here | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial register; 24 entries, 4 unscored pending E1–E5 |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../28_AI/RISK_ENGINE.md](../28_AI/RISK_ENGINE.md) | Automated scoring feeds this register |
| [POLICY_REGISTER.md](POLICY_REGISTER.md) | Policy treatments |
| [../32_Compliance/README.md](../32_Compliance/README.md) | Regulatory risks |

## APPENDIX A — RISKS THAT CANNOT BE ACCEPTED

Some risks have no acceptance path at any score. Treatment is the only option.

| Risk | Why |
|---|---|
| Distribution from corpus | Entrenched (CAP-01, UBI-02) |
| Sanctions exposure | Absolute (CE-03) |
| Operating unlicensed | Absolute (CE-02, S6) |
| Safeguarding failure | Entrenched referral duty (JUDICIAL K7) |
| Fabricated figures | Entrenched (Charter Art. 3) |
| Agent self-amending authority | Permanently gated |

An "accepted" entry against any of these rows would itself be a governance defect.
