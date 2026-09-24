# City Financial Model Template

| Field | Value |
|---|---|
| Title | City Financial Model Template |
| Document ID | AFRA-08-CITY-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 6, 7 and 8 |

## PURPOSE

Specify city-level service-capacity and financial tests without confusing affordable demand with deliverable services. This model inherits the Charter and does not assert that a municipality participates or a facility exists.

## SCOPE

One sourced city reporting node, its districts and city-owned shared services. `INTERNAL`: INV-01 is UNSET. No actual model inputs or outputs supplied. Methods and facility costing are `ASSUMPTION - PROPOSED DESIGN`, pending adoption. Local population and provider capacity are UNSET.

## DEPENDENCIES

[PROVINCIAL_MODEL_TEMPLATE.md](PROVINCIAL_MODEL_TEMPLATE.md) provides the parent envelope and PE checks. [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) provides exact arithmetic, schemas and hierarchy. Require sourced city boundaries, country/PE eligibility, licensed service providers, approved demand/costs and full-horizon yield funding.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): HLTH-01/07, EDU-03/04/05, HOUS-05/07, UBI-08 and SUS-01. [QUALITY_STANDARD.md](QUALITY_STANDARD.md) governs assurance.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Costs and capacity assumptions | PENDING |
| Audit Branch | Independent source/finance rebuild | PENDING |
| Programme Owner | Adopt city design assumptions | PENDING |
| Delivery specialist | Facility licensing and service units | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | City shared-service and capacity specification | Draft |

## CROSS REFERENCES

[PROVINCIAL_MODEL_TEMPLATE.md](PROVINCIAL_MODEL_TEMPLATE.md) aggregates city views; [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) prevents double-counted shared invoices and populations.

## APPENDICES

### A. Variable Dictionary and Schema

| Symbol / ID | Meaning / unit | Source |
|---|---|---|
| A(s,t),w(d,t) / MD-ALLOCATION, MD-WEIGHT | City yield envelope and district shares | Adopted province allocation |
| Q(k,t) / MD-DEMAND | Required service units | Licensed demand and cohort rules |
| Cap(k,t) / MD-CITY-CAPACITY | Deliverable units, same unit as Q | Provider credential and capacity evidence |
| u(k,t),F(k,t) / MD-UNIT-COST, MD-CITY-FIXED | Variable cost/unit and fixed service cost | Contract or labelled design quote |
| b(p,t) / MD-BENEFIT | Cash benefit/person/period | Country schedule; city-owned cohort only |
| O(s,t) / MD-OWN-COST | City-only operating cost | Unique budget line |

Add `city_boundary_ref, facility_id, service_unit, capacity_period, credential_ref, fixed_cost_owner, district_owner`. No verified input entries supplied. A service contact is not an individual and cannot be added to membership totals.

### B. Equations and Ownership

`Deliverable(k,t)=min(Q(k,t),Cap(k,t))`; `Unmet(k,t)=max(0,Q(k,t)-Cap(k,t))`. Missing capacity blocks these outputs, not becomes zero. `DemandCost=sum_k(Q*u+F)+sum_own_persons b+O`. Also disclose `DeliverableCost=sum_k(Deliverable*u+F)+sum_own_persons b+O`; lower cost caused by unmet service is not an efficiency gain.

`DistrictEnvelope(d,t)=A(s,t)*w(d,t)`; `CityRetained=A-sum_d DistrictEnvelope`. City shared facilities and fixed charges post once. District shares of the same invoice are non-additive allocation views. `CityNeed=OwnNeed+sum_disjoint_d DistrictNeed`; own facility demand excludes district amounts already costing the same service.

### C. Checks and Reconciliation

Check facility licence/credential validity, demand and capacity unit equivalence, parent eligibility and safety gates. Reconcile district residents/benefit owners, shared-service referral ownership, invoices and allocation residuals. Compare cost capacity with sourced yield funding and due-date reservations separately from physical capacity. Neither test substitutes for the other.

### D. Sensitivity and Stress

Vary approved capacity and unit cost independently. Facility outage stress reduces capacity for a declared duration without erasing demand or assuming immediate replacement. Joint stress adds higher contracted fixed costs and yield shortfall; preserve unpaid commitments. A sourced alternative provider needs its own capacity and credential evidence. Report unmet units, cost gaps and first funded-horizon failure; scenario values and INV-01 remain UNSET.

### E. City Acceptance Form

Record boundary, parent, cohort partition, facilities and credential originals, service units, demand/capacity sources, fixed-cost ownership, invoice elimination, yield funding, scenarios, independent differences and sign-offs. Design cannot claim health, education or housing outcomes without separate evidence under Article 6.