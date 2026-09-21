# Country Financial Model Template

| Field | Value |
|---|---|
| Title | Country Financial Model Template |
| Document ID | AFRA-08-COUNTRY-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 6.1, 7 and 8 |

## PURPOSE

Define a country model that proves source completeness, lawful eligibility and period-by-period funding before a proposed cohort commitment can be relied upon. It inherits the Charter; a completed template is not accession or funding evidence.

## SCOPE

One identified country, its legal owners, provincial children and country-owned direct costs. `INTERNAL`: INV-01 is UNSET. Country, population, benefits and financial inputs are UNSET; no model outputs supplied. All methods are `ASSUMPTION - PROPOSED DESIGN`, pending adoption.

## DEPENDENCIES

Inherit [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) and the assigned regional envelope under [GLOBAL_MODEL.md](GLOBAL_MODEL.md). Require CE-01..08 separately evidenced, POP-01..05 licensed derivation, INFL-01 country series, CUR-03 dated FX, INV approvals and [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) yield provenance. Financial forecasts cannot close legal eligibility gaps.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): CE-01..08, PE-01, UBI-03/05/08, SUS-01/04/05 and CUR standards. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): model acceptance.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Country inputs and full horizon | PENDING |
| Audit Branch | Independent calculation and source review | PENDING |
| Programme Owner | Adopt country design assumptions | PENDING |
| Legal/compliance reviewer | National eligibility and restrictions | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Country model and eligibility/funding worksheet | Draft |

## CROSS REFERENCES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) defines the unique reporting parent and event owner. Country totals enter their primary regional model once, never as both original rows and a subtotal.

## APPENDICES

### A. Variables and Country Input Form

| Variable / ID | Unit / definition | Source requirement |
|---|---|---|
| c / MD-COUNTRY-ID | ISO 3166 country identifier | Sourced code/geography mapping |
| E(c,t) / MD-ELIGIBILITY | Eight dated CE decisions | Each original instrument and reviewer |
| N(c,t) / POP-05 | Distinct eligible individuals | Dated rules, POP lineage and lawful deduplication |
| b(p,t) / MD-BENEFIT | Local benefit amount/person/period | Approved schedule, not an invented universal rate |
| A(c,t),w(v,t) / MD-ALLOCATION, MD-WEIGHT | Country yield envelope and province shares | Parent budget plus approved weights |
| q,u,O / MD-DEMAND, MD-UNIT-COST, MD-OWN-COST | Own service units, unit costs and operating need | Unique sourced cost rows |
| I,f / INFL-01,CUR-03 | Country index and USD/local rate | Source, basis and vintage |

Extend common schema with `national_instrument_ref, CE_decisions, parent_region, province_mapping_version, cohort_rule_version, commitment_due_date, reservation_id`. No verified input entries supplied. Preserve unknown CE states as UNKNOWN; country eligibility requires all eight PASS without waiver.

### B. Exact Equations and Allocation

`OwnNeed(c,t)=sum_own_persons b(p,t)+sum_own_services q(k,t)*u(k,t)+O(c,t)`. `TotalNeed(c,t)=OwnNeed(c,t)+sum_disjoint_provinces Need(v,t)`; country-owned persons are excluded from province cohorts. `ProvinceEnvelope(v,t)=A(c,t)*w(v,t)` and `CountryRetained=A(c,t)-sum_v ProvinceEnvelope`.

`RealNeed(c,t)=NominalNeed(c,t)*I(c,base)/I(c,t)`. Where a future cost is contractually index-linked, `UnitCost(t)=UnitCost(base)*I(c,t)/I(c,base)` only with sourced indexation terms; it is not a universal cost forecast. USD is translated separately with f.

`CumulativeGap(t)=max(0,sum_due_through_t Obligations-sum_unique_yield_reservations_available_through_t)`. Test every due date and restriction bucket, not merely the final horizon total. Also test ownership and liquidity of each reservation. An assumed future return cannot certify a bank-confirmed funded horizon.

### C. Checks and Reconciliation

Reconcile population source and exclusions to POP-05 without inferred eligibility from age totals alone. Verify unique membership and distinct financial/beneficiary registers. Reconcile country envelope to province envelopes plus retained; avoid duplicate national shared costs; reconcile cash, accrual, unpaid liabilities and custody separately. Unknown inflation or FX blocks affected real/translated outputs, not silently the whole local source inventory.

### D. Sensitivity and Stress

Sensitivity varies sourced eligible-cohort design, local benefit schedule or country inflation independently. Joint stress applies reduced usable yield and increased service need while preserving due dates. Reverse stress finds the tested cohort size at which any period or restriction fails; candidate sizes require approved scenario inputs. Report a bounded design result, not permission to enrol. No populated run while INV-01 is UNSET.

### E. Country Acceptance Form

Record country ID, parent region, CE evidence and validity, POP derivation, cost/FX/index snapshots, legal owners, province partition, reserved-yield source and due-date matching, sensitivity IDs, independent differences and approvals. Missing inputs produce BLOCKED_INPUT with sourcing owner; a known funding shortfall pauses proposed intake and records unresolved existing commitments.