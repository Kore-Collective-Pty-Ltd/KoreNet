# Asia Regional Financial Model

| Field | Value |
|---|---|
| Title | Asia Regional Financial Model |
| Document ID | AFRA-08-ASIA-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 5.2, 7 and 8 |

## PURPOSE

Define country-by-country financial aggregation and allocation for the Asia reporting bucket, without assuming common currencies, laws or investment conditions. This specification inherits the Charter.

## SCOPE

An adopted exclusive country set, not a territorial claim. `INTERNAL`: INV-01 is UNSET. No populated model, returns or outputs supplied. Mapping, costs and scenarios are `ASSUMPTION - PROPOSED DESIGN`, pending adoption. Claimed institutional jurisdiction in the Charter does not establish legal permission in any country.

## DEPENDENCIES

Mandatory common contracts: [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) and parent [GLOBAL_MODEL.md](GLOBAL_MODEL.md). Require approved country membership, CE-01..08 evidence, FUND-02 receipt provenance, POP-05 cohorts, INFL-01 country indices, CUR-03 FX and lawful liquidity access. Countries assigned primarily to Middle East are excluded from this additive view even if geographically tagged Asia.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): L1/L3/L4, S4/S5 and currency/eligibility doctrine. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): data and calculation assurance.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Finance Director | Country costs, FX and liquidity | PENDING |
| Audit Branch | Independent reconciliation and rebuild | PENDING |
| Programme Owner | Adopt partition and proposed parameters | PENDING |
| Legal reviewer | National restrictions and data basis | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Asia financial model design | Draft |

## CROSS REFERENCES

[GLOBAL_MODEL.md](GLOBAL_MODEL.md) consumes reconciled regional views. [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) defines available yield; a translated asset value is not accessible cash.

## APPENDICES

### A. Variable and Input Contract

| Symbol / ID | Definition / unit | Evidence |
|---|---|---|
| C_S / MD-ASIA-MAP | Primary country set by effective date | Adopted exclusive mapping |
| X(c,t), f(c,t) / MD-ATOMIC-FLOW, CUR-03 | Country local external amount and USD/local FX | Source row and dated rate |
| P_S,w_S / MD-ALLOCATION, MD-WEIGHT | Parent yield envelope and country shares | Restriction-compatible approval |
| L(c,t) / MD-LIQUIDITY | Yield cash accessible by due date | Bank/custody and lawful-channel evidence |
| a(c,t) / MD-ASIA-ACCESS | Accessible fraction of identified yield cash | Approved scenario or actual restriction evidence; range zero to one |
| q,u / MD-DEMAND, MD-UNIT-COST | Country service units and local unit costs | Licensed demand and scoped supplier evidence |

Extend the common schema with `primary_region, currency_convertibility_basis_ref, availability_date, local_price_series, data_residency_basis_ref`. No verified input entries supplied. A currency code does not prove convertibility or remittance permission.

### B. Equations and Hierarchy

`RegionalUSD=sum_unique_external_j X(j,t)*f(j,t)+OwnRegionalUSD`, after explicit internal eliminations. `A(c,t)=P_S(t)*w_S(c,t)`; `Retained=P_S-sum_c A(c,t)`. All child weights nonnegative and sum at most one. Parent cost uses retained capacity; countries carry their own costs only once.

For an approved accessibility scenario, `Laccess(c,t)=a(c,t)*L(c,t)` and `CashGap=max(0,Due(c,t)-Laccess(c,t))`, where Due is the sourced due-date obligation amount in the same currency. Accessibility is a restriction on cash, not a valuation haircut and not income. Maintain asset value separately. No allocation or reported surplus permits restricted cash to cross national boundaries.

### C. Checks and Reconciliation

Match approved country partition against every input row; reject overlap with another primary region. Confirm country inflation and FX vintages, eliminate paired internal transfers, and reconcile accessible plus inaccessible cash to the same opening cash inventory without duplication. Compare parent envelope to children and retained. Person counts require lawful deduplication; otherwise report separate country counts without a regional unique-person assertion.

### D. Sensitivity and Stress

Sensitivity varies approved accessibility fractions independently of FX, showing liquidity shortfall versus translated asset value. Joint stress combines delayed convertibility, local cost escalation and declining net yield. These are design questions, not assertions that such restrictions apply anywhere. Preserve original obligations and report first infeasible due date. All magnitudes, durations and return paths remain UNSET; no model runs until the common gate passes.

### E. Review Worksheet

Record mapping, country gate evidence, lawful-channel basis, local input series, cash availability proof, allocations, unrealised/cash separation, deduplication method, sensitivity IDs, unresolved discrepancies and independent sign-off. Review national-law questions with counsel; do not infer advice from this model. External reliance requires separate approval.