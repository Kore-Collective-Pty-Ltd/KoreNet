# Country Risk Standard

| Field | Value |
|---|---|
| Title | AFRA Global - Country Risk Assessment Standard |
| Document ID | AFRA-26-COUNTRY-RISK-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed method; no country ranking or risk verdict |
| Prepared | 2026-09-08 |
| Purpose | Record activity-specific country exposures, uncertainty, treatments and review triggers. |
| Scope | Risk assessment interface to the single programme register; excludes new scoring scales, CE waivers and unsupported country characterisations. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.7, 5.2, 7.1 and 8 |
| Accountable role | Regional Director; each populated risk needs a named individual owner |
| Assurance | The Jurist, independent Audit and qualified domain reviewers |
| Classification | INTERNAL risk rules; ASSUMPTION proposed review method |
| Review | Before adoption/presentation, monthly operational review and material exposure change |

## DEPENDENCIES

| Input | Required evidence | Unknown response |
|---|---|---|
| Assessed activity | Parties, country, sector, funds/data flows and period | No generic national label substituted |
| Source evidence | Applicable official/partner records and approved use permissions | UNSET or DISPUTED, not low risk |
| Risk method | Applicable adopted programme scale and treatment rules | UNSCORED until interpretation/adoption resolved |
| Treatment authority | Named human, competence, resources and independent challenge | No claim of effective mitigation |

## REFERENCES

- [Risk register](../30_Policies/RISK_REGISTER.md): single programme register, scoring table and unscored escalation.
- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): RISK-01..08 and mandatory CE criteria.
- [Prioritisation framework](../02_Strategy/PRIORITISATION_FRAMEWORK.md): comparable evidence and explicit trade-offs.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): no sanctions/transmission waiver or unfunded commitment.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Country assessment method | Regional Director and The Jurist | PENDING | Source/scale applicability review |
| Independent assurance | Audit Branch | PENDING | Findings and treatment challenge |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Risk acceptance | Applicable human authority | Not recorded here | Scoped exposure and evidence; no mandatory-rule waiver |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed evidence-based country risk workflow and treatment form |

## CROSS REFERENCES

- [COUNTRY_ELIGIBILITY_ASSESSMENT.md](COUNTRY_ELIGIBILITY_ASSESSMENT.md): non-waivable release criteria.
- [GOVERNMENT_ENGAGEMENT_PROTOCOL.md](GOVERNMENT_ENGAGEMENT_PROTOCOL.md): claims and contact integrity.
- [COUNTRY_PIPELINE.md](COUNTRY_PIPELINE.md): evidence-driven holds.
- [COUNTRY_PROPOSAL_TEMPLATE.md](COUNTRY_PROPOSAL_TEMPLATE.md): balanced disclosure and alternatives.

## APPENDICES

### A. Evidence and Method Boundary

No country is scored or characterised here. Assess a proposed activity in a defined scope, not a population's character or political merit. A source describing national conditions does not establish an individual partner's conduct or a province's safety.

The cited risk register is a draft. Its section 1 scoring table and some narrative/category descriptions conflict, including the narrative description of score 10. Record any reliance conflict for its owner; this document does not repair the register, invent a new scale or silently choose a more convenient band. Confirm the adopted scale and critical-by-nature rules before scoring; otherwise UNSCORED. Charter prohibitions bind regardless of score.

All review procedures are proposed ASSUMPTION, based on RISK-01..08 and reviewed before adoption. Any actual arithmetic must be reproduced in SQL/Python and independently checked against the approved scale; no calculated result is supplied here.

### B. Exposure Checklist

| Exposure | Required questions and sources | Decision interface |
|---|---|---|
| Mandate/legal capacity | Which competent parties can undertake the precise activity, under which instruments? | Counsel and CE-01/02; no recognition claim from internal doctrine |
| Sanctions and lawful transmission | Which applicable restrictions and regulated channel terms cover parties, activity and currency? | CE-03/04; no waiver through mitigation score |
| Data sovereignty/privacy | Where do records, backups and subprocessors operate; what is the lawful basis? | CE-05; hold unlawful/unknown transfer |
| Delivery and supplier concentration | What scoped capacity, accountability, substitute and exit evidence exists? | CE-06 and Operations; no assumption of local absence |
| Auditability | Can independent reviewers lawfully inspect underlying records and delivery? | CE-07; no self-certification |
| Safety and safeguarding | Which contextual threats, safe referral routes and protective controls are evidenced? | CE-08 and sector protection leads |
| Financial sustainability | What horizon, restrictions, liquidity, currency basis and counterparty concentration are evidenced? | Finance; no corpus/new-contribution-funded UBI |
| Operational resilience | What dependencies, incident routes and tested recovery cover the proposed geography? | Operations acceptance |
| Model and evidence risk | Are baselines complete, comparable and licensed; are assumptions distinguishable? | Data and evaluation review |
| Representation and integrity | Could marks, meetings or projected benefits imply unsupported endorsement or guarantees? | Legal/content release review |

### C. Risk and Treatment Form

| Field | Contract |
|---|---|
| risk_ref, programme_register_ref | Stable case reference linked to single programme register; no competing master register |
| scope_and_statement | Cause, event and consequence as a hypothesis; activities, geography and period |
| evidence_and_classification | Issuer, record/field, date, source scope, confidence, limitations, conflicting records |
| inherent_assessment | Likelihood and impact under adopted scale, rationale and calculation reference, or UNSCORED |
| control | Existing control claim with test evidence, or proposed treatment clearly distinguished |
| treatment_plan | Action, named human owner, authority/resources, due date and acceptance test |
| residual_assessment | Reassessed only after evidence of treatment effectiveness; never automatic numerical reduction |
| mandatory_gate_links | CE/PE or Charter prohibition affected; independent of risk score |
| decision_and_review | ACCEPT / TREAT / AVOID / HOLD / ESCALATE within authority, rationale, reviewer, expiry and trigger |
| audit | correlationId, causationId, timestampUtc, eventType, version and history |

### D. Workflow, Exceptions and Verification

1. Register exposure before presenting the proposal; gather approved records and competing explanations.
2. Assign a named owner and qualified independent reviewer; document conflicts and replace conflicted assessors.
3. Apply the adopted method only to supported inputs. Missing likelihood or impact remains UNSCORED, not zero. Do not average incomparable countries into a league table.
4. Identify mandatory entry holds separately. Propose treatment with resources, test and review date. Route material risks to the existing programme register owner.
5. Verify completed treatment and reassess residual exposure. An action labelled done is not proof the risk reduced.
6. Record human acceptance within delegation or hold/escalate; notify dependent country/province cases when evidence changes. Human financial operations retain RBAC/maker-checker, and AI governance remains unchanged.

For conflicting evidence preserve both and obtain competent review. For urgent threats use verified safety/incident routes while suspending affected reliance; do not wait for the next scoring meeting. Withdrawn source permissions prevent reuse. Changed parties, currency or service invalidate a stale assessment's applicability.

Verification form: risk/method version; source set; reviewer independence; expected/observed scoring or UNSCORED disposition; calculation/rebuild references if populated; mandatory gate result; treatment test; defects; retest; human decision. Test unknown inputs, conflicting scale narrative, favourable score with CE-03 failure, untested mitigation and expired channel evidence. Each must preserve the appropriate hold and uncertainty rather than report low risk.