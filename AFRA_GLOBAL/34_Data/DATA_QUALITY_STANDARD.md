# Data Quality Standard

| Field | Value |
|---|---|
| Title | AFRA Global Data Validation and Fitness for Use |
| Document ID | AFRA-34-DATA-QUALITY-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - test specification, not a quality certificate |
| Purpose | Define reproducible checks and explicit dispositions for defective or incomplete data. |
| Scope | Tabular, reference and spatial handoffs; no source-value correction by assumption. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4 and 9.1 |
| Owner | Data Director |
| Assurance | Chief Compliance Officer |
| Prepared | 2026-09-08 |

## PURPOSE

Quality is fitness for a declared question and use, not merely successful parsing.
No dataset is certified by this document. Each check needs an actual result,
source version, responsible reviewer and disposition.

## SCOPE

### Validation contract

| Dimension | Reproducible check | Required response to failure |
|---|---|---|
| Identity/schema | Required fields, declared types and version match source contract | Quarantine incompatible payload; preserve original |
| Uniqueness | Count duplicate observation keys including series, geography, period and relevant dimensions | Distinguish duplicate delivery from conflicting observation; do not arbitrarily keep first |
| Completeness | Compare returned keys with evidenced expected universe and query scope | Report missing/unknown coverage separately from zero |
| Validity | Units, categories, dates and ranges against publisher definitions | Flag, never silently coerce or clamp |
| Consistency | Reconcile related totals only where definitions permit | Investigate differences; no balancing plug |
| Timeliness | Compare source vintage and retrieval time with approved use-specific freshness requirement | Show staleness or block use according to declared policy |
| Comparability | Match populations, geography, periods, units and definition versions | Separate incomparable results or disclose approved method |
| Provenance/rights | Source locator, checksum, transformations and exact-use approval resolve | Block publication despite otherwise valid values |

Define each observation key before counting. Publisher aggregates are not countries
merely because they share a code-shaped field. Identify them using source metadata
and document inclusion/exclusion. Record expected row counts only when the source
or acquisition contract supports them; do not infer completeness from a populated table.

### Missingness and query semantics

Use distinct states for recorded zero, source null, suppressed, not applicable,
not returned by query, retrieval failure and unknown. Preserve publisher codes
and map them through a documented crosswalk. [DATA_CATALOGUE.md](DATA_CATALOGUE.md)
section 4.2 records a latest-non-empty query caveat: returned non-null observations
cannot establish full country-year coverage. This is an `INTERNAL` methodological
warning, not a new assessment of the live source.

For important metrics, define numerator, denominator, inclusion rules and time zone
before calculation. Run SQL/Python over the approved extract; independently check
results using a separate query or reconciliation. Where the expected universe is
not evidenced, report the returned population and explicitly decline a coverage
percentage. Do not aggregate unlike units or count a duplicated delivery twice.

### Normalisation and thresholds

Preserve raw values alongside normalized fields and log the transformation. Trim
labels only for an approved comparison purpose; do not turn changed group names
into assumed equivalent membership. Parse monetary amounts as exact decimals with
explicit currency; reject malformed precision rather than silently rounding.

Set tolerances and freshness requirements before reviewing results, using source
precision and intended decision risk. Record rationale, unit, owner and review date.
This standard supplies no invented universal threshold. Non-negotiable failures
such as unknown rights, broken lineage or missing required evidence are not averaged
away by a composite quality score.

### Release and error handling

Steward produces the quality report with failed keys and safe examples. Independent
reviewer tests important results and inspects exclusions. Use-specific approval may
permit a visibly bounded descriptive output with missing data, but cannot permit
fabricated values or an unsupported causal claim. Record whether the product is
accepted, limited, quarantined or withdrawn.

A corrected source becomes a new version with old/new comparison and downstream
impact review. Parser failures are investigated against the retained authorised
payload before declaring source failure. Logs carry correlation ID, dataset/version,
test, severity and disposition without sensitive row values. Do not publish a pass
when tests did not run or evidence was inaccessible.

## DEPENDENCIES

- [DATA_GOVERNANCE.md](DATA_GOVERNANCE.md): accountable lifecycle decisions.
- [SOURCE_LICENSING.md](SOURCE_LICENSING.md): rights inputs and pending decisions.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 3, CUR-04/05, REP-03/04 and ATL-07/08: `INTERNAL` control basis.
- [DATA_CATALOGUE.md](DATA_CATALOGUE.md), sections 4.2A and 4.2: reference normalization and query limitations.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING test specification | Not recorded in this draft |
| Chief Compliance Officer | PENDING independent controls review | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Quality contract, missingness, calculation and defect dispositions. |

## CROSS REFERENCES

- [../19_GIS/GEOSPATIAL_PIPELINE.md](../19_GIS/GEOSPATIAL_PIPELINE.md): join and spatial tests.
- [../33_Research/EVIDENCE_BASE.md](../33_Research/EVIDENCE_BASE.md): claim-level independent validation.

## APPENDICES

### Appendix A - Quality report form

Record dataset/hash, intended use, schema/key definitions, expected-universe basis,
test definitions, calculations, results, failed-key inventory, missingness,
predeclared tolerances, independent reviewer, limitations and disposition. Results
are actual measured outputs only; unrun tests are NOT RUN, not pass.

### Appendix B - Negative controls

Use labelled test fixtures containing duplicate keys, conflicting values, absent
currency, malformed dates, null versus zero, unknown categories and missing source
links. Confirm each triggers its intended rejection or missing-state behavior.
Keep test fixtures separate from publication evidence.