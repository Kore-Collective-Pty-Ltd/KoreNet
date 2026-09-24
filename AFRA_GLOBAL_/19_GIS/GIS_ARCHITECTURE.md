# GIS Architecture

| Field | Value |
|---|---|
| Title | AFRA Global Spatial Evidence Architecture |
| Document ID | AFRA-19-GIS-ARCHITECTURE |
| Version | 1.0.0 |
| Status | DRAFT - proposed specification; not a deployed system |
| Purpose | Define the controlled path from spatial evidence to a publishable map. |
| Scope | Spatial storage, interfaces, access and release; excludes territorial adjudication and financial execution. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 5.2 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

Make every map reproducible without treating a boundary supplier, a database or a
licence label as proof of jurisdiction. Requirements below are proposed design
controls, not assertions that storage, permissions or pipelines are operating.

## SCOPE

The architecture serves Atlas plates, country and provincial analysis and dashboard
map layers. It does not determine eligibility, land title or service availability.
An area displayed on a map is not thereby participating in AFRA Global.

### Evidence and trust zones

| Zone | Contents | Admission rule | Consumer access |
|---|---|---|---|
| Source archive | Original geometry, metadata, terms snapshot and retrieval record | Approved acquisition purpose and accountable steward | Restricted read; originals preserved |
| Quarantine | Unidentified CRS, broken topology, disputed joins or unresolved rights | Capture failure reason without changing source bytes | Steward and reviewer only |
| Canonical spatial store | Versioned geometry and identifiers, source-to-feature mapping | Spatial tests and recorded transformation review pass | Read-only analytical views |
| Derived products | Generalised layers, indicator joins and render manifests | Method, source vintages and exclusions recorded | Named preparation roles |
| Release store | Approved public layers, accessible tables and map packages | Independent evidence check, rights decision and human publication approval | Only approved public content |

Keep participant addresses and precise service-user locations out of public map
layers. A public statistical boundary does not make a joined personal dataset
public. Apply purpose-specific access to the combined product and its exports.

### Product contract

Each product manifest must contain product ID, version, intended audience, area and
administrative level, boundary publisher and release, archive checksum, source CRS,
output CRS, transformation record, dispute treatment, indicator series and vintage,
join keys, missingness categories, licence evidence, approved-use decision, reviewer
and release decision. Store the manifest with the output; do not depend on a mutable
dashboard configuration to reconstruct a published plate.

Use a single declared boundary authority for the administrative geometry in each
map edition. Contextual terrain or coastline layers must have separately identified
roles and cannot silently supply replacement administrative edges. Alternate
territorial representations belong in separate, explicitly attributed views.

### Interfaces and ownership

| Handoff | Producer supplies | Receiver verifies |
|---|---|---|
| Data to GIS | Dataset version, rights decision, definition, geography and observation keys | Licence covers derived maps; keys and periods are compatible |
| GIS to Atlas | Geometry release, CRS record, legend and dispute note | Printed source note, readable uncertainty and accessible companion table |
| GIS to dashboards | Approved layer version, stable feature IDs, freshness metadata | No automatic substitution of a newer boundary; no missing-as-zero rendering |
| GIS to country planning | Geographic extent and quality limitations | No inference of accession, title or benefit eligibility |

### Failure and recovery

Publish preparation failures as restricted operational records containing run ID,
correlation ID, stage, dataset version, failure category and responsible steward.
Never place coordinates tied to people, credentials or raw personal records in
diagnostics. A failed release keeps the last approved version available only if its
rights and safety remain valid; show its actual vintage. Otherwise withdraw access
and display an explicit unavailable state. Recovery creates a new candidate with a
linked incident record and repeat checks, never an in-place alteration of evidence.

Acceptance requires a reviewer to rebuild a candidate from the retained manifest,
trace a displayed feature to its source geometry and explain every excluded join.
Unknown CRS, unresolved rights or erased dispute information blocks release.

## DEPENDENCIES

| Dependency | Requirement |
|---|---|
| [DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md) | Discover recorded assets; do not infer present coverage from its historic survey |
| [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) | Check use-specific obligations and pending acceptance |
| [QUALITY_STANDARD.md](QUALITY_STANDARD.md) | GIS acceptance and independent review |

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL-01 through ATL-09: binding drafting requirements, classified `INTERNAL`.
- [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md), sections 2, 3 and 5: existing licence record, not a new clearance decision.
- [SCOPE.md](SCOPE.md): declared spatial infrastructure remit, classified `INTERNAL`.

## APPROVALS

| Required role | Decision for this version | Evidence/date |
|---|---|---|
| Data Director | PENDING technical acceptance | Not recorded in this draft |
| Research Lead | PENDING independent evidence review | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use legal review | Not recorded in this draft |
| Programme Owner | PENDING publication approval | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Draft architecture with separate evidence, rights and release controls. |

## CROSS REFERENCES

- [../18_Atlas/README.md](../18_Atlas/README.md): print consumer boundary.
- [../35_Dashboards/README.md](../35_Dashboards/README.md): interactive consumer boundary.
- [../34_Data/EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md): historical discovery, not blanket rights approval.

## APPENDICES

### Appendix A - Architecture acceptance record

| Field to complete | Required evidence |
|---|---|
| Candidate and source IDs | Immutable version identifiers and checksums |
| Boundary decision | Publisher release, intended scale, disputed-area policy |
| CRS decision | Original definition, transformation and output definition |
| Restricted-data check | Fields excluded; disclosure-risk assessment |
| Replay test | Independent run reference and comparison result |
| Rights and publication | Separate approval records with audience and expiry |
| Failure disposition | Quarantined, corrected or withdrawn; reviewer and rationale |

### Appendix B - Source-status conflict rule

The catalogue records acquisition and partial E6 closure, while Charter Article
3.5 retains E6 as open and SOURCE_LICENSING section 5 records pending O-6
ratification. This is an `INTERNAL` documentary conflict, not a finding of current
availability. Retain both records, refer the status decision to the Owner, and
require asset-specific evidence before relying on a map. This specification closes
neither the Charter gap nor the licensing decision.