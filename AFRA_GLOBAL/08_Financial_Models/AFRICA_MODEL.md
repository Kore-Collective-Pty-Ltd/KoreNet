# Africa Regional Financial Model

| Field | Value |
|---|---|
| Title | Africa Regional Financial Model |
| Document ID | AFRA-08-AFRICA-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 2.4, 3, 4, 7 and 8 |

## PURPOSE

Specify an Africa reporting view that preserves country-specific economics and separates the programme's development function from AFRA's recorded regulatory mandate. This document inherits the Charter and makes no territorial, regulatory or operating claim.

## SCOPE

Only countries assigned to this primary reporting bucket in an adopted mapping. Membership and eligibility are UNSET. `INTERNAL`: INV-01 is UNSET; no run or results supplied. All aggregation and sensitivity design is `ASSUMPTION - PROPOSED DESIGN`, pending adoption. No population or continental funding estimate is inserted.

## DEPENDENCIES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) provides mandatory input, decimal and hierarchy contracts. [GLOBAL_MODEL.md](GLOBAL_MODEL.md) provides the parent envelope and perimeter. Require CE-01..08 by country, POP-01..05, country INFL-01 and CUR-03, sourced costs and approved restriction-compatible yield allocations. AFRA's name or recorded charter cannot satisfy a national eligibility gate.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): L1-L5 mandate limits, CE gates, CAP/SUS and ATL-04 disputed boundaries. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): independent rebuild and no invented inputs.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Country inputs and regional allocation | PENDING |
| Audit Branch | Deduplication, evidence and independent rebuild | PENDING |
| Programme Owner | Adopt mapping and supplementary assumptions | PENDING |
| Legal reviewer | National authority and mandate separation | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Africa regional specification | Draft |

## CROSS REFERENCES

[GLOBAL_MODEL.md](GLOBAL_MODEL.md) consumes this view once. [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) controls yield origin; a regional envelope is not endowment ownership.

## APPENDICES

### A. Dictionary and Schema

| Symbol / ID | Definition / unit | Source condition |
|---|---|---|
| C_A / MD-AFRICA-MAP | Dated exclusive country set | Adopted mapping resolving Middle East overlap |
| X(c,t) / MD-ATOMIC-FLOW | Unique country external flow, local currency | Common source schema and restriction |
| f(c,t) / CUR-03 | USD per local unit | Source, type and timestamp |
| P_A(t) / MD-ALLOCATION | Parent-approved compatible yield budget | Unique allocation and yield-lot references |
| w_A(c,t) / MD-WEIGHT | Country share | Adopted basis; not population guessed from geography |
| O_A(t) / MD-OWN-COST | Regional direct coordination cost | Unique budget row and cost owner |
| d(c,t) / MD-AFRICA-RAIL-DELAY | Cash availability delay in model periods | Adopted stress input, numerically UNSET |

Add `mandate_function, national_authority_ref, primary_region, boundary_source, rail_availability_ref` to the common schema. `mandate_function` distinguishes delivery from regulator records. No verified input entries supplied.

### B. Formulas and Allocation

`RegionalUSD(t)=sum_unique_j_in_C_A X(j,t)*f(j,t)+OwnRegionalUSD(t)` after internal perimeter eliminations. Do not sum country totals and the underlying flows together. `CountryBudget(c,t)=P_A(t)*w_A(c,t)`; `Retained=P_A-sum_c CountryBudget`. Regional direct cost must fit retained capacity and the published cost cap, not be charged again inside each country.

Eligible-person total is the cardinality of the union of lawfully deduplicated country cohorts; where lawful cross-border deduplication is unavailable, label country counts non-additive. Country inflation adjusts only that country's needs and floor; there is no Africa-wide default. Blocked country shares remain reserved/unassigned, not automatically reweighted.

### C. Checks and Reconciliation

Verify every primary country appears once across regional mappings; secondary Africa tags in another regional view are not additive. Reconcile parent allocation to children plus retained; pair internal transfers; compare regional expense allocations with originating invoice IDs. Reconcile custody/cash at legal owners, not the regional label. Any CE failure excludes commitment authority and is explicitly reported; unknown evidence is BLOCKED, not a waiver.

### D. Sensitivity and Stress

Proposed regional design questions, not claims of local conditions: what happens if lawful payment availability is delayed, country inflation rises independently, or cross-border coordination costs increase? Delay only the cash-availability schedule by approved d; retain the original due dates so arrears are visible. Test first infeasible period and country; do not improve feasibility by postponing obligations without authority. Shock values and results remain UNSET.

### E. Regional Review Form

Capture mapping/version, national authority evidence, mandate separation, country gate states, source vintages, FX translation, child allocations, regional cost ownership, delayed-cash stress design, discrepancies, reviewer and adoption references. Release requires independent reconstruction and approved INV-01 plus all controlling inputs. Unknown funding is not evidence that no funds exist.