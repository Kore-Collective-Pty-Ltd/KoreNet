# Local Baseline Standard

| Field | Value |
|---|---|
| Title | AFRA Global - Provincial and District Baseline Standard |
| Document ID | AFRA-27-LOCAL-BASELINE-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed data acceptance instrument; no local measurements supplied |
| Prepared | 2026-09-08 |
| Purpose | Establish measured local baselines with lawful provenance, geography, missingness and reproducibility. |
| Scope | Provincial/district baseline preparation and release; excludes national down-allocation, unlicensed collection and inferred participant eligibility. |
| Inherits | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.4, 5.2, 7.2 and 9.1-9.3 |
| Accountable role | Regional Director with Data/GIS stewards; named owners required |
| Assurance | Audit Branch and independent data reviewer |
| Classification | INTERNAL evidence rules; ASSUMPTION proposed data contract |
| Review | Before adoption/release; source revision, boundary, licence, observation or cohort change |

## DEPENDENCIES

| Input | Required evidence | Held use |
|---|---|---|
| Local source | National statistics office or other approved authoritative local observation source, series and licence | PE-03 and measured provincial claim |
| Geographic identity | Sourced subdivision code, authoritative boundary version and correspondence | Ambiguous location join |
| Lawful processing | Use rights, privacy basis, residency and disclosure rules | Unapproved ingestion or release |
| Reproducible method | Frozen extract/query, transformation log and independent rebuild | Published baseline without validation |

## REFERENCES

- [Data catalogue](../34_Data/DATA_CATALOGUE.md): dated national-data inventory, non-null query caveat and provincial limitations.
- [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md): source, missingness and boundary rules.
- [GIS quality standard](../19_GIS/QUALITY_STANDARD.md): authoritative source, version pinning and coordinate system.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): PE-03/POP-02 before populated provincial design.

## APPROVALS

| Decision | Proposed role | Status | Required record |
|---|---|---|---|
| Contract and source suitability | Data/GIS stewards | PENDING | Provenance, licence and geography review |
| Independent rebuild/privacy | Audit Branch and competent privacy reviewer | PENDING | Validation/disclosure findings |
| Adoption | Programme Owner | PENDING | Version-specific decision |
| Actual baseline release | Authorised data owner with independent review | Not supplied here | Scoped source release manifest |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Proposed local observation schema, geography controls and verification |

## CROSS REFERENCES

- [PROVINCIAL_ELIGIBILITY_ASSESSMENT.md](PROVINCIAL_ELIGIBILITY_ASSESSMENT.md): PE-03 evidence consumer.
- [PROVINCIAL_MODEL_TEMPLATE.md](PROVINCIAL_MODEL_TEMPLATE.md): design uses only accepted baseline scope.
- [PROVINCIAL_MONITORING.md](PROVINCIAL_MONITORING.md): baseline-to-follow-up comparability.
- [Education outcome framework](../11_Education/OUTCOME_FRAMEWORK.md): cohort attrition and purpose-limited disaggregation.

## APPENDICES

### A. Accepted Measurement Versus Context

National statistics may contextualise a country but cannot supply measured provincial values through population shares, land area, household-size assumptions or neighbouring averages. Do not relabel a modelled allocation as baseline evidence. A map geometry is not population data. Provider service records describe that provider's recorded cohort, not all residents.

A statistical survey estimate can be recorded only as publisher-supplied with its method, sampling population, weights, uncertainty and geographic fitness explicitly disclosed. It is not an invented local estimate. Do not calculate a finer-area result than the source supports. PE-03 requires a qualified reviewer to judge whether the actual licensed local evidence supports the proposed design, not just that a file exists.

The catalogue's dated acquisition and gap descriptions are not a fresh complete inventory; no actual local absence claim is made here. Charter parameter adoption remains with its authorised process. All methods below are proposed ASSUMPTION for review before use.

### B. Observation and Geography Schema

| Field | Contract and validation |
|---|---|
| dataset_id, release_id, observation_id | Stable identifiers; preserve publisher originals and revision lineage |
| publisher, series_id, source_locator, source_record | Resolve the precise published record, not only a homepage |
| licence_ref, permitted_use, checked_at | Evidence of ingestion, analysis, redistribution and attribution rights |
| geo_code, code_system, geo_level | Sourced country/subdivision/local code; unresolved code means no geographic join |
| boundary_source, boundary_version, valid_period | One declared authoritative version with dispute annotation; names alone are not join keys |
| coordinates_crs | EPSG:4326 unless a required national grid is declared; record any transform |
| indicator, unit, population_definition | Exact construct and universe, individual/household/site distinction |
| observation_start/end, source_zone | Actual reference period; keep survey/census date distinct from retrieval |
| published_at, retrieved_at, vintage | Source revision and ingestion timing, never substituted for observation time |
| value, value_state | Exact source value or null; OBSERVED_ZERO / OBSERVED_NONZERO / NOT_RETURNED / NOT_COLLECTED / SUPPRESSED / INVALID / DISPUTED / UNKNOWN |
| numerator, denominator, weight_basis | Required for rates/weighted estimates; no inferred denominator |
| method, sample_size, uncertainty | Source-supplied method, coverage, confidence interval where provided and limitations |
| classification, confidence, transformations | Charter class, reviewer confidence, original/normalised fields and reproducible calculation reference |

Do not assign OBSERVED_ZERO from a blank cell or missing record. A non-null-only query, such as the catalogue's described `mrnev` ingestion, cannot prove complete country-year or subdivision coverage. Build an expected observation frame from approved scope and report missing returns separately.

### C. Collection to Release Workflow

1. Register the decision question, required geography/period and indicator before collecting. Confirm existing authorised local source availability; do not assume an empty search proves absence.
2. Review licence and lawful processing, including proposed transfers, identifiable records and field research requirements. A successful download is not permission.
3. Preserve a versioned raw extract with source locator/hash, extraction parameters and retrieval time. Ingest without rewriting source values; log normalisation separately.
4. Validate keys, units, denominators, geography, duplicates and boundary versions. Keep conflicting observations DISPUTED; do not pick the most convenient value.
5. Calculate only supported measures in reproducible SQL/Python. Sum local counts only where units, periods and disjoint coverage agree. Never sum percentages; derive a combined rate only from compatible underlying counts. No FX or monetary precision assumption is supplied here.
6. Independently rebuild from the frozen source, check expected observation coverage, and inspect geographic joins. Data steward signs the exact accepted scope and limitations; privacy reviewer approves disclosure.
7. Release a baseline manifest to the PE assessor and local model owner. An accepted health or education baseline is not automatically valid for population eligibility or a different service.
8. On revised statistics or boundaries, preserve prior release and disclose old/new values and reasons. Do not silently rebase a trend.

### D. Boundary Change and Exception Rules

Where source and programme boundaries differ, retain source geography and mark comparisons NOT_COMPARABLE unless an authoritative, legally usable correspondence supports a disclosed method. A population-weighted boundary allocation is still modelled, not measured in this instrument, and cannot establish PE-03. A name change with unchanged sourced code is recorded as metadata; a split/merge requires substantive review.

Show disputed boundaries as disputed without claiming territory. Missing subdivisions remain explicitly uncovered; no nearest-neighbour fill. Privacy suppression must prevent recovery by subtraction across totals or successive releases. Unset disclosure thresholds hold affected public detail, not the protected original evidence.

### E. Baseline Release and Verification Form

Release form: dataset/release IDs; question; geography/boundary; observation frame; source/licence; extracted and expected keys; duplicate/conflict/missing states; method and calculation references; independent rebuild; privacy disposition; reviewer; accepted scope; limitations; next review.

Test national record with provincial label (reject), duplicate key (review), absent period (missing, not zero), mixed boundary vintages (not comparable), rate without denominator (not calculable), provider cohort labelled population (reject), expired rights (hold use) and disclosure by subtraction (suppress/coarsen after review). Retain expected/observed results and defects. No quantitative baseline, source completeness or legal permission is claimed by these test specifications.