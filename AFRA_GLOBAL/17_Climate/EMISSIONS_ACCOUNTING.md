# Emissions Accounting

| Field | Value |
|---|---|
| Title | AFRA Global / KoreNation - Emissions Accounting Protocol |
| Document ID | AFRA-17-EMISSIONS-ACCOUNTING |
| Version | 0.1.0 |
| Status | DRAFT - proposed accounting method awaiting adoption; no emissions inventory |
| Prepared | 2026-09-08 |
| Owner | Sustainability Director with emissions accounting lead (roles; appointments UNSET) |
| Assurance | Independent qualified inventory review and Audit Branch; PENDING |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.8 and 9.3 |
| Review trigger | Before adoption, baseline calculation, boundary/factor change and claims publication |

## PURPOSE

Prepare a reproducible inventory whose organisational boundary, activity data, factors, uncertainty and claim limitations can be independently checked. `INTERNAL`: domain quality requires a named recognised protocol and stated boundary. `ASSUMPTION - proposed protocol choice`: use the GHG Protocol Corporate Accounting and Reporting Standard as the candidate organisational inventory basis, with the applicable GHG Protocol Scope 2 Guidance and Corporate Value Chain (Scope 3) Standard where adopted after qualified review. Exact editions, current applicability, lawful access and adoption are UNSET. Their text has not been supplied or reproduced; this document does not assert compliance with them.

## SCOPE

### Boundary and method adoption

Before calculation, the accounting lead proposes the organisational consolidation approach, reporting entities, controlled/owned/leased operations, joint arrangements, asset population, reporting period and operational categories. Counsel/Finance verify actual organisational relationships; a programme name or funding contribution cannot establish control. Adopt the approach and rationale before selecting which activities to report, then apply it consistently.

Proposed inventory categories distinguish direct sources, purchased energy and relevant value-chain activities, subject to the adopted protocol and specialist review. Map construction, operations, transport, purchased inputs and other relevant sources without assuming each exists. Keep excluded categories and reasons explicit; unknown activity is not zero emissions. Baseline year, entities, assets, activity quantities, factors, global-warming-potential basis, targets and totals are UNSET here.

### Data and factor controls

| Record | Required evidence | Validation requirement |
|---|---|---|
| Activity | Meter/invoice/transport or other authorised source, unit, period, location and asset/category | Match boundary and distinguish purchases, stock changes and actual consumption |
| Factor | Authoritative publisher/dataset, version, geography, technology/fuel, unit basis, year and licence | Qualified applicability review; no recalled or convenient generic factor |
| Gas/conversion basis | Gas coverage and adopted conversion source/version where needed | Do not apply conversion twice to a factor already expressed in equivalent units |
| Supplier-specific figure | Supplier boundary, method, source period and assurance scope | A supplier statement is attributed evidence, not automatically independent verification |
| Purchased-energy attributes | Applicable instrument, geography/period, exclusivity and use evidence | Qualified method review; a renewable label or contract alone does not establish a zero factor |
| Exclusion/estimate | Specific gap, permitted method, source basis, uncertainty and approver | Label ASSUMPTION; no invented activity or silent zero filling |

`ASSUMPTION - proposed calculation design`: for each compatible activity/factor pair, calculate activity multiplied by factor, applying only documented unit and gas conversions not already embedded in that factor. Aggregate non-overlapping lines within their adopted categories. The exact method must be validated against the selected protocol before use. No factors or quantities are supplied, and no emissions result is calculated here.

### Inventory workflow

1. Approve boundary, protocol editions, source permissions, reporting period and responsibility map. Resolve entity/asset overlaps before collection.
2. Build a source register and data requests with units, frequency, evidence custody and lawful access. Keep actual, supplier-reported, estimated and missing statuses separate.
3. Reconcile completeness against the defined activity/asset population, including inactive or partially observed sites where applicable. Inspect meter resets, duplicate invoices, unit changes and stock movements.
4. Qualify factor selection independently, recording alternatives and reasons. Do not choose the factor that gives the lowest total. Missing applicable factors hold the affected result pending evidence or an explicitly authorised disclosed estimation method.
5. Calculate in versioned SQL/Python with retained source rows, transformations and rounding. Report gross categories separately from removals, offsets or avoided-emission scenarios.
6. Independently rebuild selected lines and material totals from original activity/factor sources. Check units, category overlaps, excluded populations and all material assumptions. A rerun of the preparer's unchanged extract is insufficient validation.
7. Obtain qualified inventory and claims review, then publish only the supported scope with coverage, uncertainty and unresolved exclusions. Failed validation means withhold the affected claim and record cannot determine.
8. Preserve original inventories and issue controlled restatements for errors or adopted boundary/method changes, with prior value, revised value, reason and approval. Base-year recalculation rules and materiality thresholds require adoption, not invented percentages.

### Claims and financial boundary

Gross emissions, inventory reductions, removals, avoided-emission scenarios and purchased credits are distinct records. Never subtract a hypothetical avoided project from actual inventory. Biomass or renewable-labelled activity is not automatically zero; obtain the adopted method's required treatment and evidence. No double claiming of one instrument across entities or periods.

No credit issuance/trading occurs without required accreditation and authority, and none is proposed here. Offset claims require independently verified retirement tied to exact instrument, registry, owner/beneficiary, vintage, quantity, period and claimed boundary. Net-zero/carbon-neutral wording also requires the applicable claim methodology, complete boundary and qualified independent assurance; retirement alone is not sufficient. Logos, self-issued certificates and intended purchases do not establish any of these conditions.

### Exceptions, measures and validation

A missing bill holds completeness, not zero consumption. An expired licence stops affected source use pending lawful review. A factor revision triggers documented comparative assessment/restatement, not silent replacement. If assurance covers only part of an inventory, do not describe the whole as verified. Misstated public claims require prompt controlled correction with the original version retained.

Monitor source coverage by required activity, independently qualified factors, unresolved duplicate/missing records, reproduced calculations and claim-review status. Targets and actual coverage values are UNSET. Rehearse an incompatible factor unit, a supplier estimate called verified, duplicated energy record and unretired offset. Each must hold or correct the affected calculation/claim. These are hypothetical controls, not an assurance engagement or inventory certification.

## DEPENDENCIES

[ASSET_REGISTER_STANDARD.md](../13_Infrastructure/ASSET_REGISTER_STANDARD.md) supplies evidence-based assets and relationships; Finance supplies organisational/accounting boundary records; [ENVIRONMENTAL_COMPLIANCE.md](ENVIRONMENTAL_COMPLIANCE.md) supplies actual reporting duties. Protocol editions and factor datasets require separate qualified acquisition/review before use.

## REFERENCES

[Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 3 and REP-01..07; [SCOPE.md](SCOPE.md), [QUALITY_STANDARD.md](QUALITY_STANDARD.md): INTERNAL named-protocol and truthful-claims requirements. [Value-chain analysis](../12_Economic_Development/VALUE_CHAIN_ANALYSIS.md): INTERNAL source lineage, non-overlapping flows and independent validation. External protocol names above are proposed selections only; no external text, factor, adoption or accreditation is asserted as verified.

## APPROVALS

Qualified emissions accountant and independent reviewer, Sustainability Director, Finance/counsel, source-licensing reviewer and Audit Branch reviews are PENDING. Programme Owner method adoption is PENDING; names, editions, authority and dates are UNSET. No baseline, target, credit or environmental claim is approved.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 0.1.0 | 2026-09-08 | GitHub Copilot | Proposed named-protocol inventory, factor lineage and claims controls |

## CROSS REFERENCES

[CLIMATE_STRATEGY.md](CLIMATE_STRATEGY.md) consumes separately approved inventory findings; [MARKET_ACCESS.md](../15_Agriculture/MARKET_ACCESS.md) provides traceable logistics observations, not automatic factors; [Dashboards](../35_Dashboards/README.md) receives coverage and gross categories with limitations.

## APPENDIX A - INVENTORY LINE AND CLAIM FILE

Line fields: entity/asset/category; boundary version; activity source/row/unit/period; factor publisher/version/licence/applicability; conversion source; calculation version; evidence class; missingness; reviewer; restatement lineage. Claim fields: exact wording; supporting inventory; period/boundary; instrument and independently verified retirement where relevant; assurance scope; exclusions; qualified legal/technical decision; approved publication/version. Blank evidence means no claim release.