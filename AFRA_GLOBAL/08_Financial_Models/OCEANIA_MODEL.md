# Oceania Regional Financial Model

| Field | Value |
|---|---|
| Title | Oceania Regional Financial Model |
| Document ID | AFRA-08-OCEANIA-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 7 and 8 |

## PURPOSE

Specify a regional model capable of testing separately sourced service-access and logistics costs without assigning those conditions to every country. This specification inherits the Charter.

## SCOPE

An adopted country partition and delivery-route scenarios. `INTERNAL`: INV-01 is UNSET; no model run or output supplied. `ASSUMPTION - PROPOSED DESIGN`: route-based costing and outage scenarios await adoption. Country membership, distances, populations, transport conditions and costs are not inferred from the regional name.

## DEPENDENCIES

Use [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) and [GLOBAL_MODEL.md](GLOBAL_MODEL.md). Require country CE/PE gates, licensed POP/INFL inputs, CUR-03, sourced route/contract costs and approved yield-origin allocation. A route's existence and lawful use require evidence; a map alone cannot establish service availability.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): CE-04/06/08, SUS-01/03, UBI-08 and ATL-01/08. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): no estimated missing values.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Country inputs and route cost ownership | PENDING |
| Audit Branch | Independent source-level rebuild | PENDING |
| Programme Owner | Adopt mapping and proposed scenarios | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Oceania regional logistics-sensitive model | Draft |

## CROSS REFERENCES

[GLOBAL_MODEL.md](GLOBAL_MODEL.md) receives one regional subtotal. [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) limits all spending to available eligible yield.

## APPENDICES

### A. Dictionary and Input Schema

| Symbol / ID | Definition / unit | Evidence |
|---|---|---|
| C_O / MD-OCEANIA-MAP | Exclusive primary country set | Adopted geography mapping |
| P_O,w_O / MD-ALLOCATION, MD-WEIGHT | Regional yield envelope and country shares | Approved restriction-compatible basis |
| X,f / MD-ATOMIC-FLOW, CUR-03 | Local external flow and USD/local FX | Unique event and dated rate |
| n(h,t) / MD-OCEANIA-TRIPS | Required service-route trips per period | Sourced delivery schedule |
| v(h,t),k(h,t) / MD-OCEANIA-ROUTE-COST | Variable cost/trip and fixed route cost | Contract/quote scope and vintage |
| delay(h) / MD-OCEANIA-OUTAGE | Availability delay in periods | Approved stress design; UNSET |

Extend common schema with `route_id, service_type, legal_operator_ref, cost_owner, shared_invoice_id, availability_date, alternative_route_evidence`. No verified input entries supplied. Costs are retained in their actual currency and never converted using a remembered rate.

### B. Equations and Hierarchy

`RouteNeed(h,t)=n(h,t)*v(h,t)+k(h,t)`. Fixed costs are included once per contract/period, not multiplied by each community served. Allocate a shared route cost only with approved measured drivers under the common unique-invoice rule. `CountryBudget(c,t)=P_O(t)*w_O(c,t)`; `Retained=P_O-sum_c CountryBudget`.

`RegionalUSD=sum_unique_external_j X(j,t)*f(j,t)+OwnRegionalUSD`, after matched internal elimination. Regional route costs posted at the regional owner must not also be included as original country costs; country allocations are views of the same source expense. Count unique individuals separately from trips and service contacts.

### C. Reconciliation and Checks

Match trips to the schedule, fixed charges to the contract period, allocations to the originating invoice and regional envelope to children plus retained. Preserve availability dates and original benefit due dates. Block on missing route permission, stale cost quote, unknown country eligibility, source overlap or unresolved restrictions. Retain local-currency cost comparisons beside USD translation.

### D. Sensitivity and Stress

One-factor sensitivities vary approved trip demand, variable cost or fixed cost separately. An approved outage shifts service availability and may add a sourced alternative-route cost; no alternative route is invented. Joint stress combines delayed access, currency change and yield shortfall. Compare unmet service units, additional cost and first horizon failure, not just aggregate annual affordability. Scenario magnitudes remain UNSET and the INV-01 gate applies.

### E. Logistics and Finance Review Form

Record country map, route/operator evidence, schedules, invoice ownership, demand units, alternative-route evidence, currency rates, allocation residuals, CE safety/channel findings, stress IDs, independent reconstruction and adoption references. Design completeness is not evidence that transport, service delivery or funding is available.