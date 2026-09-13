# Community Financial Model Template

| Field | Value |
|---|---|
| Title | Community Financial Model Template |
| Document ID | AFRA-08-COMMUNITY-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 5.1, 6 and 8 |

## PURPOSE

Specify the leaf-level, privacy-preserving benefit and service costing model from which higher-level totals can be reconstructed. This template inherits the Charter and is not an enrolment invitation or a payment instruction.

## SCOPE

One community, one effective district parent and uniquely owned participant/service records. `INTERNAL`: INV-01 is UNSET. No participant list, financial run or outputs supplied. `ASSUMPTION - PROPOSED DESIGN`: leaf accounting methods await adoption; actual demand, eligibility and costs remain UNSET.

## DEPENDENCIES

[DISTRICT_MODEL_TEMPLATE.md](DISTRICT_MODEL_TEMPLATE.md) supplies the parent envelope; [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) supplies schema, decimals and hierarchy. Require informed consent, proportionate identity verification, CE/PE evidence, published eligibility, sourced local benefit schedule and yield-origin horizon reservations. Membership is free and confers no investment interest under the Charter.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): P1-P8, MEM-01..07, UBI-01..08, HLTH-07 and EDU-05. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): evidence and source requirements.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Benefit/service cost and funding design | PENDING |
| Audit Branch | Independent lineage and deduplication review | PENDING |
| Programme Owner | Adopt benefit design assumptions | PENDING |
| Privacy/delivery reviewer | Consent and data minimisation | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Community leaf model and benefit controls | Draft |

## CROSS REFERENCES

[DISTRICT_MODEL_TEMPLATE.md](DISTRICT_MODEL_TEMPLATE.md) reconciles community outputs; [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) defines eligible funding origin. Community allocations are not new contributions or new corpus.

## APPENDICES

### A. Variable Dictionary and Leaf Schema

| Symbol / ID | Definition / unit | Required evidence |
|---|---|---|
| P(m,t) / MD-COMMUNITY-COHORT | Distinct pseudonymous eligible-person set | Dated consent/rule evaluation and unique paying owner |
| b(p,t) / MD-BENEFIT | Local currency/person/period | Adopted published benefit schedule |
| q(k,t),u(k,t) / MD-DEMAND, MD-UNIT-COST | Service units and local cost/unit | Sourced demand and qualified provider cost |
| O(m,t) / MD-OWN-COST | Direct community operating cost | Single cost-owner source |
| A(m,t) / MD-ALLOCATION | District-approved yield budget | Unique allocation and restriction lineage |
| R(l,t) / MD-COMMUNITY-RESERVATION | Yield-lot cash reserved by due date | Bank/custody provenance and no other reservation |

Extend common schema with `pseudonymous_person_id, consent_ref, rule_version, effective_owner, service_episode_id, due_date, source_yield_lot, obligation_id, reservation_id, payment_reconciliation_ref`. No verified input entries supplied. Keep names, account numbers, clinical data and identity documents outside this model in controlled systems.

### B. Exact Benefit and Service Equations

`N=cardinality(P)`; `CashNeed=sum_p_in_P b(p,t)`; `ServiceNeed=sum_unique_k q(k,t)*u(k,t)`; `Need=CashNeed+ServiceNeed+O`. A uniform b may be factored as N*b only if the approved cohort schedule truly is uniform. Household size never multiplies an individual benefit again. Repeated visits are service units, not extra participants.

`BudgetGap=max(0,Need-A)` and `FundingGap(t)=max(0,cumulative_due(t)-cumulative_unique_available_R(t))`, separately per currency/restriction and each due date. Validate that reservations exist and remain liquid. A future projected yield schedule is not a secured reservation. No new cohort enrolment is certified by a budget alone.

### C. Checks and Reconciliation

Check consent language and withdrawal handling; one person/one membership and one benefit-paying owner per period; objective eligibility without political/religious/ethnic conditions; no entry fee or recruitment reward. Reconcile leaf obligations to parent budget and distinct yield lots. Separate authorised obligations, bank-confirmed settlements, unmatched payments and unpaid amounts. A reconciliation reference is evidence to inspect, not automatic proof of settlement.

### D. Sensitivity and Stress

Vary approved cohort size, local service costs or benefit schedule in labelled design alternatives. Withdrawal/migration stress removes only future eligibility from its evidenced effective date; preserve past obligations and avoid duplicate payment ownership. Yield shortfall stress shows intake pause and required benefit reduction/pause review under UBI-02, never substitution from corpus or participants. All magnitudes are UNSET and INV-01 blocks model runs.

### E. Community Funding Review Form

Fields: community/parent IDs, boundary and rule versions, consent controls, pseudonymous counts and deduplication exceptions, sourced benefits/costs, due dates, unique yield reservations, budget and cash gaps, independent reviewer differences, grievance route evidence and approval references. A missing source yields BLOCKED_INPUT. No verified participants or financial entries supplied; this does not imply none exist.