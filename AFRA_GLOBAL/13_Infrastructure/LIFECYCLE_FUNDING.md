# Lifecycle Funding

| Field | Value |
|---|---|
| Title | AFRA Global / KoreNation - Infrastructure Lifecycle Funding |
| Document ID | AFRA-13-LIFECYCLE-FUNDING |
| Version | 0.1.0 |
| Status | DRAFT - proposed affordability protocol awaiting adoption; not funding evidence |
| Prepared | 2026-09-08 |
| Owner | Infrastructure Director with Finance Director (roles; appointments UNSET here) |
| Assurance | Independent financial/technical review and Audit Branch; PENDING |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4, 6.4, 8 and 9.3 |
| Review trigger | Before adoption, build commitment, each reporting period and material cost/service change |

## PURPOSE

Prevent capital works from entering service with unfunded maintenance, renewal or closure duties. `INTERNAL`: HOUS-07 requires lifecycle cost funded at build; SUS-01 requires full-horizon funding and SUS-04 retesting against actuals. `ASSUMPTION`: the costing and challenge procedure below awaits adoption. No budget, reserve, asset life, return, cost ratio or available funds is asserted.

## SCOPE

### Obligations before affordability

The technical owner and receiving operator define the service horizon and obligations before finance judges affordability. Cover investigation, design, lawful acquisition, permits, ESIA mitigations, construction, commissioning, operation, routine/preventive maintenance, inspections, spares, major renewals, disruption/continuity, restoration and decommissioning. Identify obligations extending beyond the initial service commitment and who will bear them; do not omit them because they occur later.

For each component, record task, technical source, responsible operator, timing basis, quantity/unit, cost source/date, currency, tax basis, uncertainty and restriction. Maintenance intervals and useful lives require manufacturer, qualified technical and applicable legal evidence. Do not infer them from recall. Separate engineering renewal needs from accounting depreciation: depreciation is not a cash maintenance provision.

### Cost and resource classification

| Item | Evidence required | Permitted treatment |
|---|---|---|
| Initial works | Comparable quotations/contract scope, quantities, taxes and permission costs | Sourced estimate labelled ASSUMPTION until obligation/actual status is evidenced |
| Operation and maintenance | Operator plan, task source, labour/service quotations and utility tariff basis | Time-phased requirement with unknown components explicit |
| Renewal and closure | Component life/condition evidence, disposal/restoration duties and cost basis | Separate future obligation; no assumption of free disposal or residual sale value |
| Funding commitment | Executed agreement, conditions, horizon and responsible party | Commitment only; not confirmed cash |
| Received funding | Bank-issued receipt evidence, ownership and restrictions | Finance verifies availability for the exact eligible purpose |
| Distributable yield | Approved upstream policy, realised/available amount, restrictions and reconciliation | Keep separate from corpus and projected returns; no double allocation |
| Contingency/liquidity | Approved risk basis and actual eligible resource evidence | Values UNSET until adopted and funded; not a balancing plug |

Follow Charter funding and capital-preservation rules. Operating costs require the yield basis and adopted cap under SUS-02; incoming grants or earmarked resources do not silently override that doctrine. Where an agreement's terms cannot be reconciled to Charter use rules, hold the commitment and obtain an authorised resolution without amending the Charter here. Corpus cannot be assumed available as collateral or a maintenance backstop.

### Affordability workflow

1. Technical owner produces the component-level obligation schedule with source-linked timing and service implications. Operator reviews actual maintainability, skills and supply access.
2. Finance validates quantities, currencies, restrictions and timing. Identify overlaps between works, warranties, service contracts and maintenance tasks so the same obligation is neither omitted nor counted twice.
3. Build an undiscounted period cash requirement, separating committed obligations, proposed requirements and actual expenditure. Any present-value model belongs to the financial-model domain and needs approved named inputs; a favourable discounted value does not establish cash availability.
4. Match eligible resources to obligations by currency, purpose and due period. An expected later receipt cannot satisfy an earlier cash need. Foreign-currency coverage needs sourced FX and permitted liquidity arrangements; no assumed exchange rate or credit facility.
5. Independently challenge downside cases: cost increases, delayed receipts, operator loss, early component failure, funding restrictions and reduced yield. Magnitudes require approved sourced parameters; this draft specifies scenarios, not invented shocks.
6. Authorised reviewers decide funded within the exact horizon, redesign, defer or cannot determine. Construction commitment waits until full required coverage, including maintenance, is evidenced. Record unresolved tails and prohibit an unfunded handover.
7. Reconcile actual obligations and resources each reporting period; update forecasts without overwriting the original decision basis. Refresh approval before scope or horizon changes.

### Decision rights and shortage response

Infrastructure proposes service obligations; the operator accepts tasks; Finance verifies funding basis; independent reviewers rebuild the coverage assessment; an unconflicted authorised approver decides commitment. Proposer, approver and payment executor remain distinct. This protocol only hands evidence to established human RBAC/maker-checker finance procedures; AI/automation remains separately governed. It issues no transfer instruction.

If coverage becomes uncertain, pause new intake before cutting existing commitments under SUS-05. Protect essential safety maintenance and seek a competent continuity review of lawful existing obligations. Consider scope deferral, safe non-use or alternative provision through separately approved decisions; do not declare a service sustainable by hiding deferred maintenance. Notify affected users in accessible language without promising replacement capacity not evidenced.

An unconfirmed grant, disputed invoice, expired warranty or unexpected renewal enters a variance record. Disputed money retains its original value and currency; correction needs source evidence, reason and review. A warranty claim is not a funded repair until enforceability, scope and delivery are established. No reserve release follows an internal asset-status change alone.

### Measures and independent validation

Proposed measures are due obligations with eligible funding evidence, uncovered obligations by currency/period, overdue safety-related maintenance, actual versus approved scope-cost variance and unaccepted operator liabilities. Coverage is tested period by period; a whole-life surplus cannot conceal an earlier shortfall. Numeric coverage ratios require an adopted denominator and valid comparable resources. Unknown cost components prevent a full-affordability finding, not merely lower confidence in a favourable total.

Run actual calculations in versioned SQL/Python using exact decimal monetary arithmetic. Preserve source precision and disclose approved rounding, FX source/rate type/time and exclusions. An independent reviewer reconstructs obligations from contracts and maintenance sources and resources from permitted financial evidence, rather than rerunning the preparer's spreadsheet. Withhold a funding conclusion if either reconstruction fails. Baselines, thresholds and model inputs remain UNSET here.

## DEPENDENCIES

[ASSET_REGISTER_STANDARD.md](ASSET_REGISTER_STANDARD.md) defines asset/component identity. [PROJECT_STANDARD.md](PROJECT_STANDARD.md) supplies accepted service scope. [Financial models](../08_Financial_Models/README.md) own approved quantitative inputs and scenarios. [PROCUREMENT_POLICY.md](PROCUREMENT_POLICY.md) supplies actual contract and acceptance references.

## REFERENCES

- [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): INTERNAL FUND, INV, CUR, ACC, CAP, SUS and HOUS-07; not evidence that any funding gate is satisfied.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): INTERNAL lifecycle funding at build requirement.
- [Local procurement policy](../12_Economic_Development/LOCAL_PROCUREMENT_POLICY.md): INTERNAL separation of invoice, accepted liability and received payment evidence.

## APPROVALS

Infrastructure Director, receiving operator, Finance Director and independent technical/financial reviewers must review before Audit Branch assurance and Programme Owner adoption. All are PENDING; names, decisions, authority and dates are UNSET. Adoption of the method is not confirmation of money or a project commitment.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1.0 | 2026-09-08 | GitHub Copilot | Proposed obligation-first lifecycle affordability and shortage protocol |

## CROSS REFERENCES

[ESIA_STANDARD.md](ESIA_STANDARD.md) supplies mitigation/restoration liabilities. [Housing strategy](../14_Housing/HOUSING_STRATEGY.md) must account for resident continuity. [Climate risk assessment](../17_Climate/CLIMATE_RISK_ASSESSMENT.md) informs sourced resilience and early-renewal scenarios.

## APPENDIX A - FUNDING COVERAGE PACK

Include project/asset IDs; service horizon and residual obligations; cost/task source register; restricted-resource references; period/currency matching; approved model input IDs; original and revised schedules; scenario definitions; unresolved inputs; independent reconstruction; decision/reasons; operator acceptance; participant continuity plan; next review. Keep banking records restricted and publish only reviewed summaries.

## APPENDIX B - HYPOTHETICAL CHALLENGES

Test a paid build with no maintenance source, cash arriving after a repair is due, restricted funds assigned to the wrong purpose and warranty coverage assumed without terms. Expected outcome in each is a scoped hold or cannot-determine decision until evidence resolves the issue. Record actual rehearsal results separately; none is asserted here.