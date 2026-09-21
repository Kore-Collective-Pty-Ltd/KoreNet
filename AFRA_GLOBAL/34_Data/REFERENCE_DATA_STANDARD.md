# Reference Data Standard

| Field | Value |
|---|---|
| Title | AFRA Global Versioned Identifiers and Semantic Crosswalks |
| Document ID | AFRA-34-REFERENCE-DATA-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed standard; no new reference dataset issued |
| Purpose | Keep identifiers, names, units and group memberships reproducible across products. |
| Scope | Country/subdivision, currency, dates, statistical codes, aliases and controlled vocabulary. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3, 4.5 and 9.1/9.3 |
| Owner | Data Director |
| Assurance | Chief Compliance Officer |
| Prepared | 2026-09-08 |

## PURPOSE

Reference data determines what a join or comparison means. It must be sourced and
versioned, not reconstructed from familiar names. This document publishes no code
list and claims no externally certified standards conformance.

## SCOPE

### Reference domains

| Domain | Required treatment | Reject |
|---|---|---|
| Country/subdivision | Charter ISO 3166-1/2 requirement; record approved source/version and publisher crosswalk | Treating every publisher aggregate as a country |
| Currency | Explicit ISO 4217 code and decimal semantics per Charter CUR rules | Bare amounts or silent currency substitution |
| Dates and times | ISO 8601 representation, source timezone and distinction between observation/retrieval/publication | Assuming missing timezone is UTC |
| Indicator/series | Publisher identifier, definition, unit, population basis and vintage | Reusing a display label as a stable measure identity |
| Regional membership | Versioned publisher membership at observation/reference date | Grouping by remembered continent or stale region name |
| Programme vocabulary | Charter terms and qualified entity naming | Alias interpreted as new legal entity or authority |

### Source and licence review

Use supplied approved reference sources. Record terms for redistribution of the
actual code list separately from using an identifier in a record. The extended
register contains standards/licensing observations; it does not clear reproduction
of standard text or certify that all code lists may be republished. Counsel reviews
the intended use. Do not fetch or invent a replacement list under this document's
authority.

### Version and crosswalk contract

Each entry requires stable source ID, source label, namespace, effective-from/to
where supplied, publication vintage, status, provenance and rights record. Keep
display labels and translations separate from identity. Preserve retired codes
with effective periods; never recycle an internal ID for a different entity.

| Mapping case | Required handling |
|---|---|
| Exact code match | Verify namespace and vintage, then record equivalence |
| Alias or spelling variation | Preserve original; add reviewed alias with source and language |
| Split or merger | Record many-to-many relationship and dates; do not invent allocation weights |
| Unknown code | Quarantine or expose unknown status; seek source evidence |
| Conflicting definitions | Classify DISPUTED and block dependent comparison |
| Whitespace normalization | Store raw and normalized labels with transformation rule |

`INTERNAL` catalogue observations describe padded region labels and a changed
publisher region name. They justify testing normalization and versioned membership;
they do not authorise hardcoding historical memberships into future products.
Never use fuzzy matching to decide a territorial, participant or financial identity
without a separately reviewed evidenced mapping.

### Update procedure

Steward records the new publisher release and compares added, retired, relabelled
and semantically changed entries. Independent reviewer checks crosswalks and
effective dates. Replay affected joins and report unmatched/duplicated records.
Approve the new version for specified products; retain old versions for historical
reproduction. A newer list must not silently rewrite the meaning of an old report.

### Error and publication handling

Unknown codes, incompatible periods and unsupported mappings fail the affected
join rather than being assigned to a convenient category. Record correlation ID,
reference version, error type, affected keys and responsible steward; do not log
personal identifiers unnecessarily. Correct mappings through new versions and
trace downstream outputs for re-review. Public reference exports require their own
rights and human publication decisions, with limitations visible.

## DEPENDENCIES

- [DATA_GOVERNANCE.md](DATA_GOVERNANCE.md): accountable use and release decisions.
- [DATA_QUALITY_STANDARD.md](DATA_QUALITY_STANDARD.md): uniqueness and semantic validation.
- [DATA_LINEAGE.md](DATA_LINEAGE.md): version-to-output traceability.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), CUR-01 through CUR-06, ATL-05 and DOC-03: `INTERNAL` identifier requirements.
- [DATA_CATALOGUE.md](DATA_CATALOGUE.md), section 4.2A: retained normalization/membership observations.
- [EXTENDED_SOURCE_REGISTER.md](EXTENDED_SOURCE_REGISTER.md), section 4B.2: retained standards-rights cautions, not a use approval.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Data Director | PENDING reference lifecycle | Not recorded in this draft |
| Chief Compliance Officer | PENDING semantic/control review | Not recorded in this draft |
| The Jurist / Lex | PENDING redistribution/external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Versioned namespaces, dated crosswalks and rights-aware reference release. |

## CROSS REFERENCES

- [../19_GIS/BOUNDARY_SOURCE_POLICY.md](../19_GIS/BOUNDARY_SOURCE_POLICY.md): geographic identity and boundary changes.
- [../20_Brand/BENJII_BRAND_GUIDE.md](../20_Brand/BENJII_BRAND_GUIDE.md): Benjii Prime and Benjii Mass (MASS, Multi-Agent Surveillance System) naming.

## APPENDICES

### Appendix A - Reference entry form

Record namespace, source code/label, version, definition, units or administrative
level, effective period, retired/replacement relationship, raw and display labels,
provenance, rights, mapping rationale, reviewer and affected products.

### Appendix B - Change-review sheet

| Check | Evidence to retain |
|---|---|
| Source delta | Added/removed/changed entry inventory from pinned releases |
| Mapping validity | Reviewed equivalents and unresolved splits/mergers |
| Consumer impact | Join replay, duplicate/unmatched report and historical-version check |
| Rights | Exact intended export/use decision |
| Release | Version/hash, approver, date, rollback and correction plan |