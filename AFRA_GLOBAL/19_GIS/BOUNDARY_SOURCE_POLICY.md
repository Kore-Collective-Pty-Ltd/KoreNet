# Boundary Source Policy

| Field | Value |
|---|---|
| Title | AFRA Global Boundary Selection and Dispute Policy |
| Document ID | AFRA-19-BOUNDARY-SOURCE-POLICY |
| Version | 1.0.0 |
| Status | DRAFT - selection procedure, not territorial recognition |
| Purpose | Make boundary provenance and competing representations visible. |
| Scope | Administrative source selection, versioning, disputes and replacement. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.2 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

Implement ATL-03 and ATL-04 together: a map has one declared authoritative source
for its administrative boundaries, and disputed boundaries remain visibly disputed.
Here authoritative means selected for the product's reproducible geometry, not an
AFRA endorsement of a territorial position or a finding of legal authority.

## SCOPE

### Existing evidence and selection

`INTERNAL` source-record statement: [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md)
section 2 records geoBoundaries as preferred and Natural Earth as a cartographic
source, with publisher terms and caveats. That record does not select an exact
release for a new map, approve every constituent layer or establish current ingest.

| Candidate role | Evidence needed before selection | Not established by selection |
|---|---|---|
| geoBoundaries administrative geometry | Exact product/release, administrative level, metadata and dispute representation | Legal title, recognition or fitness for every scale |
| Natural Earth contextual cartography | Exact layer/scale/version and its metadata | Survey precision or sovereign boundary authority |
| National source required for a particular use | Supplied competent-source record, CRS, vintage, terms and reviewed purpose | Permission to erase conflicting representations |

No new external source is approved by this policy. A requested alternative enters
the Data source-review process before use. Do not combine convenient fragments
from different administrative sources into an apparently single-source boundary.

### Selection workflow

1. Define map purpose, extent, administrative level, scale and reference period.
2. Inventory supplied releases and distinguish self-representation from composites.
3. Verify metadata provenance, CRS, source lineage, licence scope and known limits.
4. Compare candidate boundaries and dispute flags; retain a discrepancy register.
5. Research Lead reviews the proposed source and treatment; counsel reviews any
   territorial wording for external release. Record a human selection decision.
6. Pin the chosen archive and metadata by version and checksum. Render its name
   and vintage on the map, not solely in a remote bibliography.

### Disputed and changing areas

Use visibly distinct lines or hatching with a plain-language legend. Preserve
supplier dispute categories and source labels; keep any neutral display alias in
a separate field. Do not infer that an unflagged area is undisputed. Where supplied
records conflict or dispute metadata is insufficient, label the representation
unresolved and withhold conclusions that depend on choosing a side.

Show competing representations separately when overlaying would obscure their
meaning. The caption must say the programme takes no position on territorial
disputes. Never infer programme jurisdiction from shading. Administrative changes
require effective-date crosswalks; splits and mergers are not one-to-one renames.
Historical indicators remain joined to compatible historical geography, or are
withheld with the mismatch explained.

### Challenge and correction

Receive boundary challenges through the publication's controlled contact route.
Log product ID, disputed feature, submitted evidence and requested correction;
restrict personal contact data. A challenge is not automatically accepted or
dismissed. Suspend affected analytical conclusions, ask the reviewer to compare
source versions, and issue an attributed correction or documented explanation.
Replacing a source requires rerunning joins, map review and rights checks.

## DEPENDENCIES

- [CRS_STANDARD.md](CRS_STANDARD.md): coordinate provenance.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): recorded terms and unresolved decisions.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL-03/04/09 and S2: `INTERNAL` control basis.
- [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md), section 4.5: historical boundary inventory only.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING source-selection procedure review | Not recorded in this draft |
| Research Lead | PENDING assurance | Not recorded in this draft |
| The Jurist / Lex | PENDING territorial wording and rights review | Not recorded in this draft |
| Programme Owner | PENDING publication approval | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Boundary selection, discrepancy handling and replacement controls. |

## CROSS REFERENCES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): pinned release manifest.
- [../18_Atlas/README.md](../18_Atlas/README.md): maps consuming the selected representation.

## APPENDICES

### Appendix A - Selection and discrepancy record

| Field | Required content |
|---|---|
| Map and use | Product/version, audience, scale and observation period |
| Boundary | Publisher, release, archive hash, feature IDs and CRS evidence |
| Disagreement | Each supplied representation and its provenance; no inferred settlement |
| Treatment | Separate view, dispute styling, withheld join or unresolved label |
| Rights | Terms snapshot and use-specific approval reference |
| Decision | Reviewer, rationale, date, conditions and re-review trigger |

### Appendix B - Caption rule

Compose the caption from actual manifest fields: boundary publisher, product,
release, CRS, dispute treatment, attribution and limitations. Never paste a source
name for a layer that was not actually used.# Boundary Source Policy

| Field | Value |
|---|---|
| Title | Boundary Selection, Provenance and Dispute Treatment |
| Document ID | AFRA-19-BOUNDARY-SOURCE-POLICY |
| Version | 1.0.0 |
| Status | DRAFT - no boundary release selected by this document |
| Purpose | Specify how a map's administrative geometry is selected and defended. |
| Scope | Source assessment, versioning, boundary disputes and corrections; excludes sovereignty or land-title decisions. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.2 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

A map must identify the source whose representation it uses. In this policy,
"authoritative" means the declared reference for that map edition, not programme
endorsement of a publisher's territorial position. ATL-04 requires disputes to
remain visible and ATL-09 forbids implying programme jurisdiction.

## SCOPE

### Candidate evidence, not clearance

| Existing record | What it supports here | What remains release-specific |
|---|---|---|
| SOURCE_LICENSING section 2.3 | Records geoBoundaries terms and a preference for its dispute-aware products | Exact product, administrative level, release, actual dispute fields and use approval |
| SOURCE_LICENSING section 2.2 | Records Natural Earth terms and a cartographic-use caveat | Scale suitability, selected layer/version and boundary interpretation |
| DATA_CATALOGUE section 4.5 | Historical record saying boundaries were not yet ingested | Current archive and ingestion evidence; this draft makes no estate-wide absence claim |

These are `INTERNAL` references to existing programme records, not a fresh
publisher verification. Their licence metadata does not approve a particular map.

### Selection workflow

1. Define map extent, purpose, date of representation, administrative level and
   intended publication scale. Do not infer the source choice from a continent label.
2. Obtain the approved candidate's release metadata, feature definitions, CRS,
   provenance, terms and documented treatment of disputed areas. Record which
   claimed/de facto representation the publisher describes without relabelling it.
3. Compare coverage, temporal match, topology, identifiers and dispute handling
   against the use case. Record reasons for rejecting alternatives, not just the
   winning supplier's name.
4. The Data Director proposes a single administrative boundary reference; the
   Research Lead independently reviews evidence. Counsel reviews sensitive
   publication language and rights; the Owner approves the edition's release.
5. Pin source version and checksum. Preserve original names and identifiers beside
   any display translation. Never overwrite evidence with preferred terminology.

### Disputed and changing areas

| Condition | Required treatment |
|---|---|
| Publisher identifies a dispute | Retain dispute attributes, distinct line or hatch, explicit legend and source note |
| Approved sources conflict | Record both assertions and locators; classify `DISPUTED`; do not vote between them |
| Dispute information is insufficient | Block the affected map or publish a deliberately limited non-boundary product with its limitation visible |
| Administrative units split or merge | Version the crosswalk; preserve historical unit membership and valid dates |
| Statistical and geometry vintages differ | Show mismatch; decline the join unless an evidenced comparability method is reviewed |

Do not repair gaps or overlaps automatically across disputed edges. A geometry
repair must preserve provenance and territorial meaning. Insets or separate views
can show alternative source representations, each attributed; never combine them
into a fictitious agreed border. Public notes must state that boundaries do not
establish programme participation, legal jurisdiction or land rights.

### Complaint and correction

Accept a challenge with map ID, feature/source locator, description and supporting
record. Preserve the published edition and log the complaint with a correlation
ID. The Research Lead distinguishes rendering defects from publisher disagreement;
counsel reviews wording without deciding territorial title. Withdraw a materially
misleading map while unresolved. Republish only after tests and human approval,
with a visible correction and links between versions. Do not silently replace
geometry under an unchanged map identifier.

## DEPENDENCIES

- [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): existing terms and obligations.
- [CRS_STANDARD.md](CRS_STANDARD.md): coordinate provenance and transformation.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL-03, ATL-04, ATL-05, ATL-09 and S2: `INTERNAL` drafting constraints.
- [DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md), section 4.5: dated boundary inventory statement, not current verification.

## APPROVALS

| Role | Decision for this policy | Status |
|---|---|---|
| Data Director | Source-selection procedure | PENDING |
| Research Lead | Independent dispute/provenance review | PENDING |
| The Jurist / Lex | Rights and territorial-language review | PENDING |
| Programme Owner | Publication approval | PENDING |

Approval evidence and dates must be recorded separately before release.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Draft source selection and dispute-preserving procedure. |

## CROSS REFERENCES

- [CARTOGRAPHIC_STANDARD.md](CARTOGRAPHIC_STANDARD.md): legend and attribution rendering.
- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): source archive and release contracts.

## APPENDICES

### Appendix A - Boundary decision form

Record: map ID; purpose; area; level; publisher; product; release/vintage;
retrieval record; checksum; source CRS; dispute metadata locator; names/codes
crosswalk; statistical compatibility; rejected alternatives and rationale; licence
snapshot; intended-use permission; reviewer; decision and date. An unanswered
required field means BLOCKED, not implied consent.

### Appendix B - Map note pattern

Compose the note from the completed decision record: "Administrative boundaries:
[publisher, product and release]. [Describe the actual dispute symbology]. Boundary
representation does not express an AFRA Global position on territorial disputes
or establish programme jurisdiction." Do not say disputes are shown until the
rendered map has been checked against the source's dispute features.