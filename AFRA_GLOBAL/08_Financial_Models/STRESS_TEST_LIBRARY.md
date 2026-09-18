# Financial Stress Test Library

| Field | Value |
|---|---|
| Title | Financial Stress Test Library |
| Document ID | AFRA-08-STRESS-TEST-LIBRARY |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - scenario designs only; runs BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.7, 6.1 and 8 |

## PURPOSE

Define repeatable downside, control-failure and reverse-stress specifications with adverse outcomes given equal prominence to a reference case. This library inherits the Charter; it contains no calibrated shocks, probabilities, executed tests or investment predictions.

## SCOPE

Endowment and geographic model sensitivity/stress design. `INTERNAL`: INV-01 is UNSET; all populated model runs remain blocked. Every scenario is `ASSUMPTION - PROPOSED DESIGN`, pending adoption. Numerical shock inputs and reference paths are UNSET, not silently selected illustrative values.

## DEPENDENCIES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) controls schema, precision and gates. [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) supplies waterfall variables. [GLOBAL_MODEL.md](GLOBAL_MODEL.md) supplies consolidation and hierarchy. Require approved reference input snapshot, sourced scenario basis, timing, duration, limits and independent reviewer before use.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): RISK-04..08, SUS-04/05, UBI-02/08 and REP-06/07. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): downside and failure scenarios.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Scenario definitions and input ownership | PENDING |
| Audit Branch | Independent recomputation and failure coverage | PENDING |
| Programme Owner | Adopt new assumptions and limits | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Stress definitions, controls and acceptance worksheets | Draft |

## CROSS REFERENCES

[COUNTRY_MODEL_TEMPLATE.md](COUNTRY_MODEL_TEMPLATE.md) tests due-date funding. [MIDDLE_EAST_MODEL.md](MIDDLE_EAST_MODEL.md) tests mapping invariance and permission loss; these are reusable controls for every region, not assertions of regional risk.

## APPENDICES

### A. Scenario Input Dictionary

| ID / variable | Meaning / unit | Validation |
|---|---|---|
| MD-STRESS-ID | Immutable scenario identifier/version | Reference snapshot and affected node set mandatory |
| MD-STRESS-RETURN / delta_r | Change in approved net real return path | Decimal rate, IPS-consistent basis |
| MD-STRESS-INFLATION / delta_pi | Country-specific inflation shock | Decimal rate and sourced scenario rationale |
| MD-STRESS-FX / delta_f | Multiplicative local-to-USD FX shock | Decimal fraction; resulting FX positive |
| MD-STRESS-COST / delta_u | Multiplicative unit-cost shock | Decimal fraction; resulting costs nonnegative |
| MD-STRESS-DELAY / d | Availability delay | Nonnegative integer model periods |
| MD-STRESS-LIQUIDITY / h | Inaccessible share of identified yield cash | Decimal fraction between zero and one |
| MD-STRESS-GRID / G | Ordered tested reverse-stress candidates | Adopted bounded set and resolution |

Scenario record extends common inputs with `reference_run_id, shock_source_ref, event_order, start_period, duration, recovery_path, affected_restrictions, affected_countries, assumptions_changed, unchanged_inputs, acceptance_predicates`. No verified scenario/run entries supplied. No default recovery or scenario probability is implied.

### B. Test Specifications

| Scenario | Exact transformation | Required output and failure criterion |
|---|---|---|
| Return pressure | r'(c,t)=r(c,t)+delta_r(c,t); recompute approved cash/valuation decomposition | First preservation, operating or benefit gap; cannot infer cash yield from total return |
| Inflation divergence | pi'(c,t)=pi(c,t)+delta_pi(c,t) for identified country only | Real-floor shortfall and local need; no global index substitution |
| FX move | f'(c,t)=f(c,t)*(1+delta_f(c,t)) | USD translation difference; local cash unchanged unless an evidenced FX obligation changes |
| Cost pressure | u'(k,t)=u(k,t)*(1+delta_u(k,t)) | Funding gap and unmet service, preserving quantities |
| Cash delay | availability'(lot)=availability(lot)+d | Earliest due-date shortfall; original obligations unchanged |
| Liquidity restriction | L'(lot,t)=L(lot,t)*(1-h(lot,t)) | Cash coverage failure even when total assets remain positive |
| Counterparty concentration | Recompute exposure after approved loss/availability scenario by counterparty ID | Compare to adopted RISK-08 limit; no invented default probability |
| Shared-cost overlap | Duplicate original invoice and child allocation as invalid input | Reject before totals; not a financial loss simulation |
| Geography collision | Assign same country two effective primary parents as invalid input | Reject before regional aggregation |
| Evidence/control outage | Mark required source expired or gate UNKNOWN | BLOCKED_INPUT, never a passing financial result |

Joint stress applies approved return, country inflation, cost and cash-availability changes in recorded order to a cloned snapshot. Capital receipts remain corpus; no scenario finances spending with new participant contributions or borrowing. Do not apply both a full total-return loss and a separately counted cash/valuation loss for the same economic shock.

### C. Metrics and Reverse Stress

For each sourced run, report preservation gap, operating gap, benefit gap, minimum yield liquidity, unpaid obligations, unmet service and first failed country/node/period. `DeltaMetric=stressed-reference`. Relative change is undefined for zero reference; show the absolute change instead. Do not average away a failed local restriction.

For ordered adverse grid G and feasibility predicate F checking all country, preservation, liquidity and horizon conditions, `g_fail=min{g in G : F(g)=false}`. If none fail, report only no failure within the tested grid, not universal resilience. If the mildest case fails, report baseline fragility without extrapolating a threshold. Unknown F yields BLOCKED, not false evidence of resilience. Binary search is allowed only after monotonicity is established; otherwise inspect the full adopted grid.

### D. Reconciliation and Independent Review

Reference and stressed snapshots differ only in declared fields. Reconcile unchanged event IDs, opening stocks, external receipts, transfer eliminations and total allocation conservation. Mapping-only alternatives must leave global atomic totals invariant. The second reviewer rebuilds at least the binding failure from source records and checks shock attribution, precision, restrictions and any infeasible recovery assumption. All differences must be resolved or disclosed as DISPUTED before release.

### E. Stress Approval Form

Capture scenario/version, affected model versions, proposed shock IDs and basis, missing inputs, event order, reference completeness, binding constraints, independent recalculation, adverse findings, response options and adoption references. Response options are proposed intake pause, cost review or benefit review within Charter limits, never executable fund transfers. No financial scenario results are available while INV-01 remains UNSET.