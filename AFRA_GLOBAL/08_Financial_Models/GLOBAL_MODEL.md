# Global Financial Consolidation Model

| Field | Value |
|---|---|
| Title | Global Financial Consolidation Model |
| Document ID | AFRA-08-GLOBAL-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 7 and 8 |

## PURPOSE

Consolidate lawful programme funding, corpus, yield, needs and shortfalls without treating allocations as new assets. This model inherits the Charter and defines a reporting design, not a global financial position.

## SCOPE

Six regional reporting buckets and separately owned global costs. Country assignments, legal consolidation perimeter and inputs are UNSET. `INTERNAL`: INV-01 remains UNSET; no model run or result is supplied. `ASSUMPTION - PROPOSED DESIGN`: all allocation/consolidation conventions await adoption. No country or entity is declared eligible, funded or operational.

## DEPENDENCIES

Consume [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) for schemas, decimal arithmetic, gate semantics and hierarchy. Consume [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) for approved fund-level yield capacity. Require FUND-01..05, INV-01..06, INFL-01..03, POP-01..05, CUR-03, adopted country membership and source evidence for each legal owner. Missing any required regional coverage prevents an unqualified global total.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): CUR-02 USD with local values, ACC-04/05 segregation, REP-07 and UBI-08. [QUALITY_STANDARD.md](QUALITY_STANDARD.md) requires an independent rebuild.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Consolidation and allocation | PENDING |
| Audit Branch | Independent source-level reconstruction | PENDING |
| Programme Owner | Adopt perimeter and new assumptions | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Global aggregation, allocation and review specification | Draft |

## CROSS REFERENCES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) owns event uniqueness; [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) owns asset preservation. Global capacity cannot override a local restriction or failed gate.

## APPENDICES

### A. Variables and Input Extension

| Variable / ID | Unit and definition | Input validation |
|---|---|---|
| E / MD-GLOBAL-PERIMETER | Set of legal owners consolidated | Evidence of control/accounting treatment; no inferred consolidation |
| R / MD-REGION-MAP | Regional partition of country nodes | One primary parent per country and effective period |
| z(j,t) / MD-ATOMIC-FLOW | Signed external flow by unique event ID, local currency | Source, restriction and stock/flow class |
| f(j,t) / CUR-03 | USD per local unit | Matched flow or closing-rate basis |
| Q(r,t) / MD-REGION-CAPACITY | Approved yield envelope available to region | Endowment lot lineage, not a notional asset share |
| G(t) / MD-GLOBAL-COST | Global direct cost, USD plus source currency | Unique cost owner and invoice/budget ID |
| w(r,t) / MD-WEIGHT | Regional allocation share | Adopted non-negative weights, sum at most one |

Extend common schema with `consolidation_perimeter, region_mapping_version, elimination_group, global_cost_owner, completeness_state`. No verified input entries supplied. A non-consolidated entity may be disclosed as an exposure with evidence, never silently included as a subsidiary.

### B. Exact Aggregation and Allocation

For a single measure and basis, `GlobalUSD(t)=sum_unique_external_j z(j,t)*f(j,t)`. Reconcile independently to `sum_r RegionUSD(r,t)+GlobalOwnUSD(t)-CrossRegionInternalUSD(t)` using gross regional views; if regional views already exclude those flows, do not eliminate them again. Each elimination carries paired event IDs and a perimeter flag.

`Pool(t)=sum_fund approved_usable_yield_USD(fund,t)` only for legally compatible restrictions. Keep incompatible purpose/currency buckets separate; a headline sum is descriptive, not fungible. `RegionalEnvelope(r,t)=PoolCompatible(t)*w(r,t)`. Global own costs and residual liquidity use only the retained envelope after child allocations.

Country preservation floors are tested in their own inflation baskets before translation. Global surplus cannot net away a country preservation failure. Regional shortfall is summed as shortfall, not offset by an unapproved surplus elsewhere. Pledges, commitments, called amounts and received amounts remain separate columns and are never added together.

### C. Checks and Reconciliation

Require complete exclusive mapping; acyclic hierarchy; one posting per external event; matched cross-region transfer pairs; no asset share duplicated across countries; current FX; separate unrealised changes; complete restriction tags. Reconcile each regional child to unique source rows and the bank/custody and corpus/yield bridges. A mismatch blocks the affected total; publish the missing-region list rather than a misleading zero.

### D. Sensitivity and Stress

Sensitivity varies approved regional weights while holding total compatible yield constant; check every allocation plus retained amount conserves the pool. Country-specific inflation/FX changes are applied only to affected rows. Joint stress combines approved endowment yield loss, delayed liquidity and local cost increases. Reverse stress identifies the first region/period losing funded-horizon coverage; no hypothetical probabilities or shock magnitudes are supplied.

### E. Consolidation Sign-Off Form

Record run/snapshot IDs, perimeter and mapping versions, excluded owners with reasons, all region completeness states, FX policies, transfer eliminations, restriction pools, yield-lot reservations, independent rebuild differences, adverse findings and approval references. Result classifications remain ASSUMPTION for forecasts and require explicit unaudited labelling for unaudited actuals. No global result is releasable while INV-01 or controlling evidence remains UNSET.