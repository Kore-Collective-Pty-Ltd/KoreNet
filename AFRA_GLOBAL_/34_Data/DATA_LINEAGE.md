# Data Lineage

| Field | Value |
|---|---|
| Title | AFRA Global Source-to-Publication Traceability |
| Document ID | AFRA-34-DATA-LINEAGE |
| Version | 1.0.0 |
| Status | DRAFT - proposed lineage contract, not a populated lineage graph |
| Purpose | Reconstruct every material published value and propagate corrections to its consumers. |
| Scope | Source records, extracts, transformations, analytical outputs and publication dependencies. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 4.8, ATL-02 |
| Owner | Data Director |
| Assurance | Chief Compliance Officer |
| Prepared | 2026-09-08 |

## PURPOSE

Lineage must explain both where a value came from and what changed along the way.
A file checksum can establish identity of retained bytes; it does not establish
truth, independent issuance or permission to use them.

## SCOPE

### Lineage objects and edges

| Object | Required identity and evidence |
|---|---|
| Source artefact | Publisher, title/series, release, vintage, retrieval scope, original locator and checksum |
| Source observation | Stable key, raw value, unit, geography, period and source row/field or page |
| Extract | Query/filter, parameters, retrieval time with zone, returned scope and exclusions |
| Transformation | Named operation, version, environment, inputs, parameters, normalization and output hash |
| Analytical result | Formula/query, numerator/denominator, assumptions, validation and limitations |
| Publication | Product/version, exact figure/table/caption, candidate checksum, rights and human release decision |

Link objects using explicit relations such as extracted-from, transformed-from,
joined-with, calculated-from and published-in. Record all parents for joins and
aggregations. Store rights and approval decisions as linked records with their own
scope and validity; do not merge them into the scientific provenance edge.

### Building a trace

1. Preserve the approved source and metadata before transformation.
2. Assign source observation keys that survive sorting and export; row position
   alone is insufficient if a later step can reorder the data.
3. Record query filters and missing/excluded categories. Keep raw and normalized
   values distinguishable.
4. Capture each transformation's inputs, version and parameters, including CRS,
   reference crosswalk, aggregation weights and rounding where relevant.
5. Link the exact displayed result to its calculation and validation records.
6. An independent reviewer follows the trace back to the source and reproduces the
   result before publication approval.

A presentation or social card derived from a report remains a lineage consumer.
Track captions and speech figures as well as tables. A copied chart without its
source/version must not escape traceability simply because it is an image.

### Privacy and retention

Use protected locators for confidential observations. A public lineage statement
may describe the dataset and method without exposing identifiers or raw personal
records. Separate lookup keys from public product metadata. Retain the minimum
evidence required under the approved retention policy; if lawful deletion removes
inputs needed for replay, record the limitation rather than claiming continuing
full reproducibility.

### Correction and failure procedure

When a source changes, record supersedes relationships instead of overwriting the
old version. Traverse dependent products and identify which claims actually use
the changed rows, definitions or rights. Mark affected candidates blocked and
review public outputs for correction or withdrawal. Recalculate and independently
validate replacements; renew approval for changed content.

Broken locators, missing parents, cyclic transformation dependencies or unexplained
output differences fail the lineage check. Record correlation ID, object/version,
failure, affected consumers and owner. Do not create a synthetic source record to
make the trace resolve. A missing lineage graph yields "cannot determine" for
provenance-dependent conclusions, not a claim that the underlying data never existed.

## DEPENDENCIES

- [DATA_GOVERNANCE.md](DATA_GOVERNANCE.md): retention and use decisions.
- [DATA_QUALITY_STANDARD.md](DATA_QUALITY_STANDARD.md): source and output validation.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), REP-03/04, Article 3.4 and ATL-02: `INTERNAL` traceability requirements.
- [DATA_CATALOGUE.md](DATA_CATALOGUE.md): source inventory, not substitute observation lineage.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING lineage contract | Not recorded in this draft |
| Chief Compliance Officer | PENDING traceability/privacy review | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Source-to-output identities, replay and downstream correction workflow. |

## CROSS REFERENCES

- [../19_GIS/GIS_ARCHITECTURE.md](../19_GIS/GIS_ARCHITECTURE.md): spatial product manifests.
- [../33_Research/PEER_REVIEW_PROCESS.md](../33_Research/PEER_REVIEW_PROCESS.md): independent replay review.
- [../21_Media/CORRECTIONS_POLICY.md](../21_Media/CORRECTIONS_POLICY.md): publication correction propagation.

## APPENDICES

### Appendix A - Lineage record form

| Field | Required content |
|---|---|
| Identity | Object ID, type, version, checksum and custodian |
| Parents | Each source/transform parent and edge meaning |
| Operation | Query/code version, parameters, environment and normalization |
| Semantics | Units, geography, period, classification and limitations |
| Controls | Rights, privacy, quality and independent-validation records |
| Consumers | Exact products/figures, release versions and responsible contacts |
| Change | Superseded/replacement link, incident and review decision |

### Appendix B - Replay acceptance

Reviewer selects a material published figure, follows every parent, reruns the
declared calculation and reconciles exclusions and rounding. Record expected and
actual output, explanation of any permitted packaging differences and decision.
Only the tested scope may be described as replayed.