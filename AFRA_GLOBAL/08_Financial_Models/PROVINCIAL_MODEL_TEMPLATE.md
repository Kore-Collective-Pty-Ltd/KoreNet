# Provincial Financial Model Template

| Field | Value |
|---|---|
| Title | Provincial Financial Model Template |
| Document ID | AFRA-08-PROVINCIAL-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 7.2 and 8 |

## PURPOSE

Define a provincial model joining sourced sub-national demand, delivery capacity and committed-horizon funding. It inherits the Charter and does not establish provincial participation or finance.

## SCOPE

One evidenced province/state and its actual reporting children. `INTERNAL`: INV-01 is UNSET; no outputs supplied. Province, population, partner and funding facts are UNSET. All supplemental methods are `ASSUMPTION - PROPOSED DESIGN`, pending adoption; reporting hierarchy does not invent administrative units.

## DEPENDENCIES

[COUNTRY_MODEL_TEMPLATE.md](COUNTRY_MODEL_TEMPLATE.md) supplies national gates and parent envelope. [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) supplies schema, decimals and unique-event rules. Require PE-01..07, licensed POP-02, contracted partner evidence, payment/reconciliation reach and approved child allocation weights.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): PE-01..07, HOUS-07, SUS-01/03 and POP-02. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): independent rebuild.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Province inputs and capital/lifecycle separation | PENDING |
| Audit Branch | Independent PE and funding evidence review | PENDING |
| Programme Owner | Adopt provincial design | PENDING |
| Legal/delivery reviewer | Consent and partner capacity evidence | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Provincial model with lifecycle funding checks | Draft |

## CROSS REFERENCES

[COUNTRY_MODEL_TEMPLATE.md](COUNTRY_MODEL_TEMPLATE.md) consumes this province once. [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) remains the source of eligible yield, not provincial notional corpus.

## APPENDICES

### A. Dictionary and Schema

| Variable / ID | Meaning / unit | Evidence |
|---|---|---|
| v / MD-PROVINCE-ID | Sourced subdivision identifier | ISO 3166-2 and boundary vintage |
| PE(v,t) / MD-ELIGIBILITY | Seven individual gate states | Consent, partner, rails and funded-horizon records |
| A(v,t),w(i,t) / MD-ALLOCATION, MD-WEIGHT | Province yield envelope and child shares | Country approval |
| q,u / MD-DEMAND, MD-UNIT-COST | Own service quantities and cost | Sourced demand and provider cost |
| build(h,t) / MD-PROVINCE-BUILD | Project construction amount due, local currency | Approved proposal and dated cost evidence |
| maintain(h,t) / MD-PROVINCE-LIFECYCLE | Maintenance/replacement amount due | Lifecycle schedule with scope and price basis |
| own(v,t) / MD-OWN-COST | Province-only overhead | Unique cost-owner record |

Add `subdivision_source, lawful_consent_ref, partner_contract_ref, child_type, lifecycle_project_id, due_date, reserved_yield_lot`. No verified input entries supplied. If a district legally bypasses a city, use a typed direct edge to the province rather than inventing a city node.

### B. Exact Equations

`OwnNeed=sum_own q*u+sum_own_persons b+own+sum_own_projects(build+maintain)` with b inherited from the country cohort schedule. Project expenditure is programme use of eligible yield, not spending endowment corpus. No unspecified grant or new contribution is used to close its gap.

`ChildEnvelope(i,t)=A(v,t)*w(i,t)`; `Retained=A(v,t)-sum_i ChildEnvelope`; `ProvinceNeed=OwnNeed+sum_disjoint_children ChildNeed`. Direct-district and city-descendant rows must be disjoint. For each project, `LifecycleGap(t)=max(0,cumulative_project_due(t)-cumulative_unique_reserved_yield_available(t))`; test every due date and adopted horizon, including maintenance obligations rather than only construction.

### C. Reconciliation and Checks

Reconcile POP-02 boundary version with child population sets; do not allocate population by land area. Check PE-01 national pass and all other PE criteria independently. Reconcile child allocations plus retained, project invoice ownership, lifecycle commitments and cash/accrual bridges. A construction budget without lifecycle funding fails the relevant commitment design test. A surplus in one restricted project cannot offset another without lawful adopted authority.

### D. Sensitivity and Stress

Vary sourced provider costs, maintenance paths and delivery dates independently. Joint stress combines construction delay and continued maintenance/holding costs with lower yield. Preserve contracted due dates unless a documented scenario variation changes them. Report unmet service demand and first funding failure; never remove future maintenance to make a project appear affordable. Magnitudes remain UNSET and INV-01 blocks runs.

### E. Provincial Review Form

Fields: province/country IDs, PE decision originals and expiry, boundary/licence, child partition, partners, reconciliation reach, project/lifecycle schedules, yield reservations, scenario versions, independent rebuild differences and approvals. An unfilled evidence field produces BLOCKED_INPUT. A populated template cannot itself supply national consent or a contracted delivery partner.