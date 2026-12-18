# Europe Regional Financial Model

| Field | Value |
|---|---|
| Title | Europe Regional Financial Model |
| Document ID | AFRA-08-EUROPE-MODEL |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - design only; run BLOCKED |
| Prepared | 2026-09-08 |
| Owner | Finance Director |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 5.2, 7 and 8 |

## PURPOSE

Specify a regional model that preserves national legal and price bases even where countries share a currency or service procurement arrangement. This model inherits the Charter and asserts no national or regional permissions.

## SCOPE

An adopted country partition and independently sourced country models. `INTERNAL`: INV-01 is UNSET; no financial runs or outputs supplied. `ASSUMPTION - PROPOSED DESIGN`: procurement allocation and scenario methods await adoption. No common regional inflation rate, tax treatment or licence is assumed.

## DEPENDENCIES

[MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) governs exact-decimal inputs and hierarchy; [GLOBAL_MODEL.md](GLOBAL_MODEL.md) supplies the parent envelope. Require country CE evidence, INFL/POP sources, CUR-03 rates, licensed datasets and independently documented shared-cost drivers. Identical currency codes do not merge legal entities or fund restrictions.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): INFL-01, ACC-05/06, S5, CE-02 and CAP-08. [QUALITY_STANDARD.md](QUALITY_STANDARD.md): independent validation requirements.

## APPROVALS

| Role | Responsibility | Status |
|---|---|---|
| Finance Director | Source and shared-cost treatment | PENDING |
| Audit Branch | Independent elimination/rebuild | PENDING |
| Programme Owner | Adopt mapping and assumptions | PENDING |
| Legal/accounting reviewer | Entity and tax basis | PENDING |

## REVISION HISTORY

| Version | Date | Change | Status |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Europe consolidation and shared-cost specification | Draft |

## CROSS REFERENCES

[GLOBAL_MODEL.md](GLOBAL_MODEL.md) takes the regional result once. [MODEL_GOVERNANCE.md](MODEL_GOVERNANCE.md) owns shared-invoice lineage; [BENJII_GLOBAL_ENDOWMENT.md](BENJII_GLOBAL_ENDOWMENT.md) supplies yield constraints.

## APPENDICES

### A. Dictionary and Schema

| Symbol / ID | Meaning and unit | Source |
|---|---|---|
| C_E / MD-EUROPE-MAP | Dated primary country set | Adopted mapping, including cross-region boundary decisions |
| X,f / MD-ATOMIC-FLOW, CUR-03 | Local external flow and USD/local FX | Unique source and rate records |
| P_E,w_E / MD-ALLOCATION, MD-WEIGHT | Parent yield pool and child weights | Approved restrictions and shares |
| V(h,t) / MD-EUROPE-INVOICE | Shared invoice amount by currency | Supplier invoice or labelled forecast contract price |
| d(h,c,t) / MD-EUROPE-DRIVER | Country allocation driver, units explicitly named | Auditable service usage or adopted budget basis |
| I(c,t) / INFL-01 | Country price index | Country-specific series even in shared currency |

Add `invoice_id, allocation_driver_unit, driver_source_ref, legal_cost_owner, tax_basis_ref, primary_region` to the common schema. No verified input entries supplied. Do not mix actual usage drivers with projected drivers without labelled scenarios.

### B. Formulas and Cost Ownership

`CountryEnvelope(c,t)=P_E(t)*w_E(c,t)`; `Retained=P_E-sum_c CountryEnvelope`. `RegionalUSD=sum_unique_external_j X(j,t)*f(j,t)+OwnRegionalUSD`, net of matched internal transfers only.

For a shared invoice, `Share(h,c,t)=V(h,t)*d(h,c,t)/sum_c d(h,c,t)`. A zero or unknown denominator blocks allocation. Adopted decimal precision applies; retain any disclosed residual at the invoice owner until approved allocation, never silently add it to a country. Either include V once at its owner or its reconciled shares, not both. Tax is a separately sourced cost/recoverability field; no invented recovery entitlement.

### C. Reconciliation and Checks

Reconcile invoice amount to country shares plus residual; regional envelope to child envelopes plus retained; each country currency/index to source; internal flows to paired IDs. Report asset and yield restriction balances separately even in one currency. Require complete primary region mapping and national eligibility, and check related-party disclosure on shared suppliers. Unknown controls block reliance.

### D. Sensitivity and Stress

Vary an adopted procurement price or usage-driver path and report changes in local cost, allocation and first funded-horizon failure. Joint stress tests cost increases with delayed reimbursement only where a reimbursement entitlement is independently evidenced. Otherwise reimbursement remains absent from the model inputs, not assumed zero or expected income. Shared currency is not a reason to suppress country inflation divergence. Scenario values remain UNSET.

### E. Independent Review Form

Fields: country partition, national legal bases, invoice/source IDs, driver definitions/vintages, zero-denominator check, rounding residual, related-party review, currency/index mapping, reconciled totals, blocked parameters, stress scope and approval references. Reviewer rebuilds from source invoices and country rows. INV-01 and other controlling inputs must be approved before any run.