# Coordinate Reference System Standard

| Field | Value |
|---|---|
| Title | AFRA Global CRS and Transformation Standard |
| Document ID | AFRA-19-CRS-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed technical standard |
| Purpose | Prevent plausible-looking maps produced with incorrectly interpreted coordinates. |
| Scope | CRS identification, axis order, transformation and measurement; no boundary adjudication. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

ATL-06 specifies WGS 84 (EPSG:4326), unless a required national grid is declared.
This is an `INTERNAL` programme standard, not evidence that an incoming file uses
that CRS. Never assign it merely because coordinates resemble longitude and latitude.

## SCOPE

### Identification before transformation

Preserve the original CRS definition, supplier metadata and source bytes. The
intake record must identify authority/code, full definition, datum, units,
coordinate order, dimensionality and any supplied epoch. A missing or contradictory
definition quarantines the layer. A visual fit to another map does not resolve it.

| Decision | Required evidence | Failure disposition |
|---|---|---|
| Source CRS known | Metadata tied to the exact geometry release | Request supplier clarification; do not guess |
| Exchange coordinates | Format contract states longitude/latitude or latitude/longitude | Reject ambiguous interface contract |
| National-grid exception | Applicable requirement and reviewer-approved purpose | Retain original; no undeclared exception |
| Transformation available | Named operation, area of use, grid files and tool version | Block if required resources or accuracy evidence are missing |
| Height or time required | Vertical datum and epoch supported by the source | Do not fabricate altitude or epoch |

Store the canonical exchange layer in the Charter CRS, with order explicit in its
format contract. CRS identifier and serialisation order are separate fields. A
consumer must not assume that a library's default axis handling matches its API.
If a national grid is necessary, label it on the product and retain the documented
path back to source. A display projection is a presentation choice, not a change
to the source's meaning.

### Measurement and test procedure

1. Validate geometry types, coordinate units and extent against publisher metadata.
2. Select the transformation using the documented area and intended measurement;
   never use an arbitrary national grid inferred from a country name.
3. Record operation definition, grid versions, software versions and axis handling.
4. Compare transformed control features with independent, source-backed control
   coordinates. Record expected accuracy and acceptance tolerance before testing.
5. Check round-trip results as a numerical diagnostic; a round trip alone cannot
   prove that the source CRS was correct.
6. Inspect antimeridian crossings and projection discontinuities where present in
   the supplied geometry. Preserve multipart features and publish split rules.

Do not calculate area or distance by treating angular coordinates as linear units.
Specify the geodesic or projected measurement method, units and precision suited
to the source. Record generalisation separately; it must not silently change a
reported analytical area. No numerical tolerance is invented by this document:
the responsible analyst derives and records it from source accuracy and use.

### Review and error handling

A reviewer signs the transformation record only after seeing the independent
control comparison and the output manifest. Axis swaps, missing grids, unknown
units and out-of-area operations are release blockers. Preserve failed outputs
privately with diagnostic categories, not as public previews. Correction creates
a new candidate and invalidates dependent map approvals until replay succeeds.

## DEPENDENCIES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): storage and release separation.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): rights for geometry and transformation resources must be checked for intended use.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL-06 and REP-03: `INTERNAL` drafting authority.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): declared GIS acceptance tests.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING technical acceptance | Not recorded in this draft |
| Research Lead | PENDING independent review | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication approval | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Source-first CRS identification, transformation tests and exception record. |

## CROSS REFERENCES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): interface contract and replay.
- [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md): recorded source discovery, not CRS certification.

## APPENDICES

### Appendix A - Transformation certificate form

| Field | Entry requirement |
|---|---|
| Source | Dataset/release, geometry hash, CRS metadata reference |
| Coordinates | Units, dimensions, axis order, datum and epoch where relevant |
| Destination | CRS definition and reason; national-grid exception evidence |
| Operation | Versioned operation and grid hashes; software version |
| Accuracy | Source accuracy, intended use, predeclared tolerance and test results |
| Reviewer | Identity, independence, decision, date and affected products |

### Appendix B - Deliberate rejection tests

Test an omitted CRS, swapped axes, unavailable transformation grid and a candidate
outside its declared area of use. Each must stop release or demand explicit
evidence-backed resolution. Successful rendering is not the acceptance test.# CRS Standard

| Field | Value |
|---|---|
| Title | Coordinate Reference and Transformation Standard |
| Document ID | AFRA-19-CRS-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed technical standard |
| Purpose | Prevent spatial misalignment and invalid measurements through explicit CRS handling. |
| Scope | Source, canonical, analytical and display coordinates; not a national survey certification. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

Make coordinate meaning traceable before transforming or measuring geometry.
Charter ATL-06 specifies WGS 84 (EPSG:4326) unless a national grid is required and
declared. That is an `INTERNAL` programme rule, not evidence that an incoming file
already uses that reference system.

## SCOPE

### Coordinate lifecycle

| Stage | Required declaration | Stop condition |
|---|---|---|
| Acquisition | Publisher CRS identifier, full definition, units, axis order, datum and metadata locator | Missing or contradictory reference metadata |
| Canonical exchange | EPSG:4326; explicit serialization order and dimensionality | Coordinates relabelled without transformation |
| National-grid exception | Source authority, purpose, definition and reviewer decision | Grid guessed from country name or apparent coordinate magnitude |
| Analysis | Measurement CRS or geodesic method, units, area of use and distortion rationale | Degree coordinates treated as metric area or distance |
| Display | Map projection, extent, scale treatment and caveats | Unlabelled reprojection or misleading comparative area |

Preserve source bytes and original CRS metadata. Assigning a CRS states what
coordinates mean; transforming changes coordinate values. A missing CRS cannot be
repaired by selecting EPSG:4326 because the points appear near an expected country.
Ask the steward for publisher evidence and quarantine the file meanwhile.

### Transformation procedure

1. Match the source definition to the publisher release. Record coordinate order
   in the file format separately from the CRS authority's axis definitions.
2. Select a transformation whose documented area of use covers the actual dataset
   extent. Record operation identifier, software/library versions and any grid
   files with checksum and licence evidence. Record coordinate epoch where supplied
   or required; an unknown required epoch blocks precision-dependent use.
3. Define the permitted positional error from the intended product's requirements
   before execution. Record its unit and who accepted it; this standard supplies
   no universal precision claim.
4. Transform into a new version. Preserve vertical coordinates only when their
   datum and units are documented; do not silently mix height and horizontal units.
5. Test independent known control coordinates from the approved source, axis-order
   behavior, valid ranges and before/after feature identities. A round-trip check
   supplements but does not replace controls: the wrong operation can reverse
   consistently.
6. Compare errors with the declared tolerance and inspect extents and edge cases.
   Record reviewer disposition before downstream joins or publication.

### Global-map edge cases

Antimeridian crossings, polar coverage and multipart features require explicit
render tests against source geometry. Do not clip an island or split a disputed
area merely to make a plate fit. Preserve the unmodified geometry, document any
display-only split and verify feature identity across the split. Scale bars must
be valid for the declared projection and extent; omit a misleading global scale
bar and explain the projection instead.

### Error handling

Unknown datum, unavailable transformation grids, ambiguous axis order or failed
control comparisons produce a blocked candidate, not an approximate substitute.
The incident record carries run and correlation IDs, source checksum, operation,
error category and steward. Correction must cite the new evidence or corrected
configuration and rerun the same tests. Review any already-published dependent
maps through their lineage before declaring recovery.

## DEPENDENCIES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): immutable source and product manifest.
- [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): rights review for boundary inputs; transformation resources need their own recorded terms.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL-06 and Article 3: `INTERNAL` requirements.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): CRS declaration acceptance criterion.

## APPROVALS

| Role | Required decision | Status |
|---|---|---|
| Data Director | Technical method and tolerance | PENDING |
| Research Lead | Independent spatial validation | PENDING |
| The Jurist / Lex | External-use review | PENDING |
| Programme Owner | Standard publication | PENDING |

No approval record or approval date is asserted by this draft.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed CRS lifecycle, transformation tests and exception record. |

## CROSS REFERENCES

- [BOUNDARY_SOURCE_POLICY.md](BOUNDARY_SOURCE_POLICY.md): geography provenance.
- [GEOSPATIAL_PIPELINE.md](GEOSPATIAL_PIPELINE.md): execution stages.

## APPENDICES

### Appendix A - Transformation record form

| Field | Completion instruction |
|---|---|
| Input | Dataset/release, checksum and publisher metadata locator |
| Definitions | Source and target CRS, axis order, units, datum, epoch and vertical treatment |
| Operation | Identifier, software versions, grid checksums, area-of-use evidence |
| Purpose | Display or measurement; tolerance, unit and approval basis |
| Tests | Control-point source, measured residuals, round-trip and edge-case results |
| Output | Checksum, feature mapping, limitations and independent reviewer |
| Decision | Pass or block; signed record locator and date |