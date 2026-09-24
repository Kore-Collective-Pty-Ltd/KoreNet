# Cartographic Standard

| Field | Value |
|---|---|
| Title | AFRA Global Map Composition and Review Standard |
| Document ID | AFRA-19-CARTOGRAPHIC-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed publication requirements |
| Purpose | Make map evidence readable without concealing uncertainty. |
| Scope | Static and interactive maps, legends, captions and accessible alternatives. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

A map is an argument about a particular source, period and geography. This draft
specifies how to expose that argument for inspection; it certifies no existing map.

## SCOPE

### Required composition

| Element | Content and acceptance test |
|---|---|
| Title | Name the variable and observation period, not a claim of programme success |
| Geography | Administrative level, selected boundary source and vintage |
| CRS | Declared CRS and projection; scale limitations visible |
| Legend | Units, class limits, interval inclusion rules and missingness categories |
| Evidence note | Publisher, series, vintage, retrieval record and transformation description |
| Rights note | Attribution and notices required for the exact layers used |
| Dispute note | Distinct representation and no-position wording |
| Accessible equivalent | Linked table and text explanation with the same exclusions |
| Edition | Product ID, version, preparation date and correction route |

Add scale and orientation indicators only when they remain valid for the displayed
projection and extent; explain variable scale rather than implying uniformity.
Inset frames must identify their own scale and relationship to the main view.

### Encoding decisions

Use counts for count questions and denominated rates for rate questions; do not
switch between them to make an area appear more prominent. Record the denominator
definition and period. For a choropleth, declare classification method and preserve
breaks across comparable panels unless a documented purpose requires otherwise.
Data-driven breaks are calculated from the approved extract, never selected from
memory. Diverging colour requires a meaningful, documented reference value.

Use the sourced KoreNation tokens in [../_tooling/brand.py](../_tooling/brand.py)
and [../../AFRA.Module/wwwroot/css/site.css](../../AFRA.Module/wwwroot/css/site.css).
This is an `INTERNAL` visual-source reference, not measured accessibility evidence.
Use patterns, line styles and labels as well as colour. Missing data uses the
tooling's missing fill and hatch, but distinguish not returned, withheld, not
applicable and unresolved where the source supports those categories. Zero is
shown only for a recorded zero.

### Labels and geometry

Keep source names in metadata and record translation or transliteration separately.
Label placement must not erase disputed edges or suggest which competing label is
legally preferred. Resolve collisions by moving labels with leaders or providing
an inset, not by deleting inconvenient entities. Generalisation must preserve
feature identity and topology relevant to the question; tiny areas may need an
inset or a table instead of misleading enlargement.

### Publication review and failures

Inspect final-size print proofs, grayscale and the accessible table together.
For interactive maps test keyboard operation, focus, zoom, tooltips and a failed
layer request. A tooltip cannot be the only place a limitation appears. Review
small screens for cropped attribution and missing legends. Do not claim WCAG
conformance from a palette name; retain measured checks for rendered states.

An illegible legend, mismatched denominator, lost dispute layer or clipped rights
notice blocks release. Record defect, product version and affected outputs;
repair the source composition, rerender and repeat evidence and visual review.
If already public, issue a versioned correction and notify downstream consumers.

## DEPENDENCIES

- [BOUNDARY_SOURCE_POLICY.md](BOUNDARY_SOURCE_POLICY.md): source and dispute decisions.
- [CRS_STANDARD.md](CRS_STANDARD.md): transformation and scale validity.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL and BR standards: `INTERNAL` control basis.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): attribution review inputs, not final clearance.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING cartographic review | Not recorded in this draft |
| Research Lead | PENDING evidence review | Not recorded in this draft |
| The Jurist / Lex | PENDING external publication review | Not recorded in this draft |
| Programme Owner | PENDING approval | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Encoding, composition, accessible alternatives and proof acceptance. |

## CROSS REFERENCES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): immutable product package.
- [../35_Dashboards/README.md](../35_Dashboards/README.md): interactive handoff.

## APPENDICES

### Appendix A - Map proof sheet

| Review field | Record |
|---|---|
| Analytical fidelity | Sample feature IDs traced to source values; units and denominator checked |
| Spatial fidelity | Boundary release, CRS and generalisation matched to manifest |
| Interpretation | Classification method, missingness and disputes understandable without colour |
| Rights | Visible source-specific notices match approved use |
| Accessibility | Final-size proof and table/keyboard results with defects |
| Disposition | Pass, revise or withdraw; reviewer, date and version |

### Appendix B - No-position notice

Proposed map wording: "Boundaries follow the source and edition identified here.
Disputed representations are identified in the legend. AFRA Global takes no
position on territorial disputes; this map does not establish programme jurisdiction."
The notice cannot compensate for geometry that silently removes disputes.# Cartographic Standard

| Field | Value |
|---|---|
| Title | Evidence-Led Map Design and Publication |
| Document ID | AFRA-19-CARTOGRAPHIC-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed production standard |
| Purpose | Make maps readable without hiding missingness, uncertainty or contested geography. |
| Scope | Static plates and interactive maps; excludes data acquisition and territorial determinations. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

A map is an argument about recorded geography and data. Its legend, title and
caption must support no stronger inference than its source and method. Rules in
this draft specify production behavior; they do not certify any existing plate.

## SCOPE

### Required map furniture

| Element | Content and check |
|---|---|
| Title | Indicator or geographic subject, unit and observation period; no outcome claim inferred from colour |
| Boundary note | Single declared administrative source, product, version and dispute treatment |
| Indicator note | Publisher, series, vintage, retrieval date and method of any derivation |
| CRS note | Source and display projection; analytical method if measuring area or distance |
| Legend | Exact class definitions, units, missingness, suppression and dispute symbols |
| Scale/orientation | Valid for the projection/extent; state limitation rather than display a misleading universal scale |
| Release strip | Product ID, version, draft/release state, preparation date and correction route |
| Accessible companion | Text account of the map and a source-linked table with the same values and exclusions |

### Visual grammar

Use the KoreNation tokens recorded in [brand.py](../_tooling/brand.py) and
[site.css](../../AFRA.Module/wwwroot/css/site.css). These are `INTERNAL` source
facts: forest `#163f34`, gold `#cda349`, copper `#b85c38`, muted `#66716b` and
forest-deep `#0c2c25` occur in the categorical sequence; missing fill is
paper-deep `#e9e4d8` with `///` hatch in the tooling. Do not treat that categorical
sequence as a perceptually ordered numeric scale. Use labelled classes and
non-colour cues, then test the actual rendering for readability.

Represent missing, suppressed, not applicable and measured zero separately.
Disputed-area hatch must be distinguishable from missing-data hatch by pattern and
legend label. Avoid colouring an entire area as participating when the evidence
describes a proposal or a single institution. A georeferenced point is not proof of
service reach.

### Statistical presentation

Choose class breaks before composing a favourable narrative. Record the method,
break values and inclusion rules; reuse breaks when comparing equivalent periods
or visibly disclose why they differ. Do not map counts as rates, average rates
without their denominators, or rank places from non-equivalent observation years.
If observations use different vintages, show their years in the companion table
and describe the map as mixed-vintage rather than a current-year snapshot.

Do not derive a provincial value by applying a national number to each polygon.
For small or sensitive populations, ask the disclosure reviewer to specify
suppression and residual-inference controls; cosmetic point displacement alone
does not establish anonymity. Retain suppressed values only in protected evidence,
not hidden public tooltips or downloadable layers.

### Proofing and failures

The cartographer checks actual output at intended print size and on narrow-screen
display, including labels, tiny units, multipart shapes, insets and disputed edges.
The independent reviewer compares selected feature values with the source-linked
table and checks the full exception report for omissions. Rights review covers
basemap, imagery, data, fonts and marks separately.

A clipped attribution, merged missing/zero class, inaccessible legend or lost
dispute symbol blocks publication. Record product/version, correlation ID,
evidence and responsible owner; correct the design or data, rerender and repeat
proofing. A correction after release must reach the same channels as the original,
with the old edition retained as superseded where retention and rights permit.

## DEPENDENCIES

- [BOUNDARY_SOURCE_POLICY.md](BOUNDARY_SOURCE_POLICY.md): approved source representation.
- [CRS_STANDARD.md](CRS_STANDARD.md): spatial measurement and display declarations.
- [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): attribution and use review.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL and BR rules: `INTERNAL` requirements.
- [brand.py](../_tooling/brand.py), HEX, SEQUENCE and MISSING constants: palette provenance.
- [site.css](../../AFRA.Module/wwwroot/css/site.css), root variables: web palette provenance.

## APPROVALS

| Role | Review | Status |
|---|---|---|
| Data Director | Cartographic implementation | PENDING |
| Research Lead | Independent values and geography proof | PENDING |
| The Jurist / Lex | Publication rights and context | PENDING |
| Programme Owner | Standard release | PENDING |

No completed review or sign-off is represented here.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Draft legend, comparability and proofing requirements. |

## CROSS REFERENCES

- [GEOSPATIAL_PIPELINE.md](GEOSPATIAL_PIPELINE.md): product generation and lineage.
- [../18_Atlas/README.md](../18_Atlas/README.md): Atlas delivery scope.

## APPENDICES

### Appendix A - Proof sheet

| Check | Evidence to attach | Disposition |
|---|---|---|
| Geography and disputes | Boundary release comparison and edge inspection | Pass/block with reason |
| Indicators | Source rows, joins, units, periods and missingness comparison | Pass/block with reason |
| Visual access | Print/screen proofs, legend and companion-table test | Pass/block with reason |
| Rights | Asset-specific permission and attribution proof | Pass/block with reason |
| Release | Candidate checksum, reviewer and publication decision | Approve/return/withdraw |