# Geospatial Pipeline

| Field | Value |
|---|---|
| Title | AFRA Global Spatial Preparation and Release Workflow |
| Document ID | AFRA-19-GEOSPATIAL-PIPELINE |
| Version | 1.0.0 |
| Status | DRAFT - executable work instructions for human adoption, not implementation evidence |
| Purpose | Specify deterministic preparation, validation and release of spatial products. |
| Scope | Approved-source intake through GIS publication; no live operations authorised. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

Define inputs, outputs and stop conditions for an implementer without claiming a
pipeline is deployed. Each run consumes pinned evidence, not whatever a publisher's
latest endpoint happens to return.

## SCOPE

### Stage contracts

| Stage | Input | Output | Stop condition |
|---|---|---|---|
| Authorise intake | Purpose, source record and intended use | Acquisition decision and run ID | Terms, ownership or privacy basis unresolved |
| Archive | Approved supplied payload and metadata | Immutable bytes and checksums | Payload differs from manifest or is an error document |
| Inspect | Geometry and coordinate definition | Schema, CRS, geometry and extent report | Unknown CRS, invalid type or incomplete metadata |
| Transform | Approved operation and source version | Canonical layer and transformation record | Grid missing, axis mismatch or accuracy test fails |
| Reconcile identifiers | Source keys and dated reference crosswalk | Reviewed feature-key table | Ambiguous, duplicate or temporally incompatible mapping |
| Join indicators | Approved extract, keys and periods | Joined table plus unmatched/excluded tables | Join multiplies rows or mixes units/periods |
| Compose | Reviewed geometry, values and styles | Candidate map, table and manifest | Missing values or disputes lose their meaning |
| Independently verify | Candidate and retained evidence | Replay/evidence/rights review records | Reviewer cannot reconstruct a material output |
| Publish | Human approval tied to candidate hash | Versioned release and distribution record | Approval is stale or does not cover audience/use |

### Join discipline

Declare the observation key, geographic level, measure and period before joining.
Verify uniqueness on both sides. Keep unmatched geometries and unmatched
observations in separate reports; one does not explain the other. Filter aggregate
entities using supplied reference metadata, not a memorised country list. A
national series cannot populate provincial polygons as measured provincial data.

Preserve raw labels; any whitespace cleaning or alias mapping produces a documented
normalised field. The catalogue's padded-region and changed-region examples are
`INTERNAL` historical warnings. Build current group membership from the pinned
reference, not those examples. A query returning only non-empty observations does
not establish completeness across all expected geography-period combinations.

### Reproducibility and idempotency

The run key combines input hashes, transformation/configuration versions and
product definition. Re-running the same inputs must reproduce analytical content;
record nondeterministic packaging metadata separately. Never append duplicate
observations on retry. A changed source version creates a new run and a comparison
report showing changed features, values, missingness and source terms.

Do not automatically promote successful builds. Review rights and approvals against
the exact candidate, then publish atomically so geometry, table and legend cannot
come from different versions. Retain the previous approved package subject to its
retention and rights restrictions, with a superseded notice rather than deletion.

### Error handling

Classify failures as access, transport, payload, schema, spatial, join, rights,
privacy or publication. Capture sanitised diagnostics and the stage that failed.
Retry only transient acquisition failures under an approved bounded retry policy;
never retry a rights denial as a technical fault. A parser error is not proof the
publisher is unavailable. Keep the raw authorised response for diagnosis in the
restricted archive. Escalate unresolved errors to the steward and Research Lead;
do not fill failed joins with zeros or nearby values.

## DEPENDENCIES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): zones and product contract.
- [CRS_STANDARD.md](CRS_STANDARD.md): coordinate tests.
- [BOUNDARY_SOURCE_POLICY.md](BOUNDARY_SOURCE_POLICY.md): version and dispute selection.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), ATL-01 through ATL-09: `INTERNAL` requirements.
- [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md), section 4.2: recorded query and reference-data limitations.
- [../34_Data/EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md): parser-failure distinction; historical record only.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING workflow acceptance | Not recorded in this draft |
| Research Lead | PENDING independent validation | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication approval | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Stage contracts, deterministic joins and failure recovery. |

## CROSS REFERENCES

- [CARTOGRAPHIC_STANDARD.md](CARTOGRAPHIC_STANDARD.md): proof acceptance.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): licence conditions and pending decisions.

## APPENDICES

### Appendix A - Run record

| Field | Required record |
|---|---|
| Identity | Run ID, correlation ID, initiating request and custodian |
| Inputs | Source versions/hashes, terms snapshot, CRS and crosswalk versions |
| Processing | Stage results, tool versions, configuration and transformation references |
| Reconciliation | Input, matched, excluded and unmatched counts with query definitions |
| Validation | Independent replay, negative tests, visual review and unresolved issues |
| Release | Candidate hash, approver, audience, expiry, output IDs and correction route |

### Appendix B - Acceptance cases

Use authorised test fixtures with explicit expected outcomes: duplicate keys must
reject the join; missing observations must remain missing; changed boundaries must
invalidate affected approvals; disputed geometry must retain its legend; missing
rights evidence must block publication. Fixture values are test data and must
never enter an Atlas evidence store.# Geospatial Pipeline

| Field | Value |
|---|---|
| Title | Reproducible Spatial Preparation and Release Workflow |
| Document ID | AFRA-19-GEOSPATIAL-PIPELINE |
| Version | 1.0.0 |
| Status | DRAFT - workflow specification, not an execution record |
| Purpose | Define controlled processing from authorized source package to reviewed map. |
| Scope | Ingestion handoff, spatial validation, joins, rendering and rollback; no live operations in this document. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9.1 |
| Owner | Data Director |
| Assurance | Research Lead |
| Prepared | 2026-09-08 |

## PURPOSE

Specify a replayable workflow whose failures remain visible. No stage may promote
an input merely because a previous run succeeded or a supplier returned a file.
These are proposed requirements for implementation, not a claim of a working
pipeline or map inventory.

## SCOPE

### Stage contract

| Stage | Input and operation | Persisted output | Gate |
|---|---|---|---|
| Request | Intended map, audience, extent, level and period | Request ID, steward and acceptance conditions | Purpose authorized |
| Acquire handoff | Approved archive and terms evidence | Source manifest and checksum | Acquisition and intended reuse separately reviewed |
| Inspect | File-format, schema, geometry and metadata checks | Inspection report and original record locators | Known CRS, identity and provenance |
| Normalize | Explicit identifier and coordinate transformations | New canonical version plus source-feature crosswalk | No silent name repair or geography inference |
| Validate | Topology, control coordinates, disputes and coverage | Machine results and reviewer exceptions | No unresolved material defect |
| Join | Indicator and geometry keys with temporal compatibility | Joined version and anti-join report | No duplicate multiplication or unevidenced disaggregation |
| Render | Versioned style, projection and legend | Candidate map, accessible table and manifest | Attribution, missingness and disputes visible |
| Review | Independent reconstruction and publication review | Signed decision tied to candidate checksum | Evidence, rights and human approval complete |
| Release | Publish the approved immutable version | Release manifest and consumer inventory | Exact reviewed bytes and scope |

### Join discipline

Declare expected cardinality before the join. Compare input keys with matched,
unmatched, duplicate and excluded keys; preserve records excluded by administrative
level or publisher aggregate type. Reject a join if a key creates extra observation
rows without an explicitly intended relationship. Keep publisher aggregates out of
country totals unless the method explicitly handles them without double counting.

Keep boundary vintage and statistical reference period separate. A newer boundary
cannot silently inherit older observations for a differently defined unit. Source
names are labels, not reliable join keys. Use reviewed versioned crosswalks and
reject fuzzy guesses. An absent response from a latest-non-empty query is labelled
"not returned by this query", not "no published data".

### Replay and idempotency

Identify a preparation run by source checksums, method version, parameters, CRS
operation, crosswalk and style version. A retry with the same inputs may reuse
validated immutable intermediates; it must not append duplicate observations or
reuse an approval for different output. Track nondeterministic metadata such as
preparation timestamps separately from the data/geometry comparison. If byte
identity is required, pin all relevant renderer and font inputs as well.

### Failure routing

| Failure | Immediate response | Resumption condition |
|---|---|---|
| Truncated or unparseable input | Quarantine; retain safe diagnostic and checksum | Complete authorized input independently parsed |
| Rights expired or unclear | Stop derived publication; assess exposed products | Updated asset-specific decision |
| CRS/topology defect | Block affected candidate | Corrected version passes original discriminating tests |
| Duplicate/unmatched join | Produce exception inventory, not a filled map | Reviewed correction or visibly bounded scope |
| Lost dispute/attribution in render | Block release | New print/screen proof approved |
| Partial publication | Mark release incomplete and stop promotion | Reconcile consumer versions; retry idempotently or withdraw |

Each record includes run ID, correlation ID, stage, dataset/product version,
timestamp with zone, severity, owner and disposition. Do not log participant
coordinates or raw confidential attributes. Retries are bounded by the approved
job policy; exhausting them alerts the steward rather than reporting success.

Rollback restores a previous approved version only after confirming its rights
and safety still hold. Otherwise withdraw the affected product and disclose the
limitation. Follow lineage to every plate, layer, deck and cached download needing
correction; retain the incident and replacement decision.

## DEPENDENCIES

- [GIS_ARCHITECTURE.md](GIS_ARCHITECTURE.md): storage and release separation.
- [CRS_STANDARD.md](CRS_STANDARD.md): transformation tests.
- [BOUNDARY_SOURCE_POLICY.md](BOUNDARY_SOURCE_POLICY.md): boundary/dispute evidence.
- [CARTOGRAPHIC_STANDARD.md](CARTOGRAPHIC_STANDARD.md): publication proof.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), REP-03, RISK-07 and ATL rules: `INTERNAL` requirements.
- [DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md), sections 4.2A and 4.2: recorded normalization and query-coverage caveats, not newly tested results.

## APPROVALS

| Role | Decision | Status |
|---|---|---|
| Data Director | Processing contract | PENDING |
| Research Lead | Independent replay review | PENDING |
| The Jurist / Lex | External-use review | PENDING |
| Programme Owner | Workflow publication | PENDING |

Execution and approval evidence must be attached to each actual release.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Draft staged pipeline, joins, idempotency and recovery. |

## CROSS REFERENCES

- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): use approval dependencies.
- [../35_Dashboards/README.md](../35_Dashboards/README.md): released layer consumer.

## APPENDICES

### Appendix A - Run and release form

Complete run ID, correlation ID, request, input checksums, software/method versions,
CRS operation, boundary decision, join cardinality, exclusions, test results,
candidate checksums, reviewer identities, rights decision, release decision,
publication destinations and rollback target. Blank mandatory evidence means the
run is not releasable.

### Appendix B - Required negative tests

Use clearly labelled synthetic test fixtures, never publication data: unknown CRS;
reversed coordinate order; duplicate join key; missing observation; changed unit
boundary; dispute attribute dropped; missing rights decision; clipped attribution.
Each must produce the intended block or visible missing state. Record expected and
actual behavior, then ensure no fixture enters a release archive.