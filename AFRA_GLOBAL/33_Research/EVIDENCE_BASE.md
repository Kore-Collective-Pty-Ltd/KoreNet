# Evidence Base

| Field | Value |
|---|---|
| Title | AFRA Global Evidence Assembly and Claim Register |
| Document ID | AFRA-33-EVIDENCE-BASE |
| Version | 1.0.0 |
| Status | DRAFT - documentary evidence map, not a new empirical synthesis |
| Purpose | Define how supplied records become a traceable, qualified basis for claims. |
| Scope | Evidence intake, appraisal, synthesis and conflicts; preserves existing source registers. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 4.8 |
| Owner | Research Lead |
| Assurance | Independent Ethics Committee |
| Prepared | 2026-09-08 |

## PURPOSE

An evidence base is a claim-to-record relationship, not a list of impressive
publishers. This document maps supplied programme records and specifies appraisal;
it reports no newly calculated statistic or verified programme outcome.

## SCOPE

### Supplied documentary foundation

| Record | Use supported by reading it | Limitation that must travel |
|---|---|---|
| Charter Article 3 | Classification, hallucination check and standing drafting gaps | Programme-issued requirement; not independent proof of external facts |
| DATA_CATALOGUE sections 2 and 4 | Historical survey and acquisition assertions, series identifiers and query caveats | Survey scope is bounded; latest-non-empty queries do not prove full coverage |
| SOURCE_LICENSING sections 2 and 5 | Recorded licence observations and pending O-6 ratification | Metadata and prior interpretation are not use-specific legal approval |
| EXTENDED_SOURCE_REGISTER | Dated endpoint/terms observations and parser caveats | Reachability is not ingest, permission, reliability or current availability |
| EVALUATION_STANDARD | Rules for causal inference, registration and publication | A required method is not evidence that a study has followed it |
| RESEARCH_ETHICS | Approval, consent and protection requirements | Dated state statements must not become unqualified current absence claims |

Classification of this table: `INTERNAL`, referring to the linked records below.
Confidence is high for what those documents state, not for the current external
conditions they describe. Independent source artefacts remain necessary for any
downstream VERIFIED claim.

### Intake and appraisal workflow

1. Register the question and proposed claim before collecting convenient support.
2. Inventory supplied approved sources with publisher, document/series, version,
   date, geography, population, units and exact record locator. Preserve originals.
3. Record provenance, rights and access restrictions separately from scientific
   appraisal. Do not acquire outside sources under this document's authority.
4. Appraise design, measurement, coverage, selection, confounding, attrition,
   comparability and conflicts of interest. State which concerns affect which claim.
5. Extract findings with a second-person check of wording and values. Reproduce
   important calculations in SQL/Python and independently validate them.
6. Record inclusion and exclusion reasons. Synthesis must include unfavourable,
   null and contradictory evidence, not only material supporting the programme.

### Conflict register for this drafting basis

| Issue | Supplied records | Required downstream handling |
|---|---|---|
| E6 drafting status versus acquisition assertions | Charter 3.5; catalogue 4A; licensing 5 | Preserve the conflict; request Owner reconciliation and actual asset/use evidence |
| Availability versus reuse | Extended register's endpoint results and licence positions | Cite dated request outcomes only; require product-specific rights decision |
| Internal database observations labelled VERIFIED in catalogue | Catalogue 2; Charter 3.3 | Do not promote programme-owned contents to independent evidence; distinguish technical observation from underlying claim |
| Broad legal summaries in licensing records | Core and extended licensing sections | Seek use-specific counsel assessment; do not inherit a blanket legal conclusion |

This register does not amend upstream records or declare any gap closed. An
unresolved conflict may be described, but a conclusion that depends on resolving
it is withheld.

### Synthesis and publication

Keep measured fact, calculated result, pattern and inference distinct. A descriptive
national indicator cannot establish local need, individual eligibility or programme
impact. Do not pool unlike periods, definitions or population bases without a
declared defensible method. Where synthesis is unsupported, state: "This cannot
be determined from the available data."

Research Lead commissions independent review, resolves technical defects and
records remaining disagreements. Rights, privacy and human publication approval
apply to the exact output. Withdraw unsupported claims and trace every affected
consumer when a source is corrected. Never silently repair a source value to make
the evidence base internally consistent.

## DEPENDENCIES

- [RESEARCH_AGENDA.md](RESEARCH_AGENDA.md): decision-led questions.
- [EVALUATION_STANDARD.md](EVALUATION_STANDARD.md): causal and calculation constraints.
- [RESEARCH_ETHICS.md](RESEARCH_ETHICS.md): protected evidence and secondary-use review.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): binding internal evidence standard.
- [DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md): retained inventory and query caveats.
- [SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): retained terms and pending decisions.
- [EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md): dated source discovery and rights positions.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Research Lead | PENDING evidence-map review | Not recorded in this draft |
| Independent Ethics Committee | PENDING assurance where applicable | No appointment or study approval inferred |
| The Jurist / Lex | PENDING rights/external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Evidence appraisal workflow and explicit supplied-record conflicts. |

## CROSS REFERENCES

- [../21_Media/FACT_CHECK_STANDARD.md](../21_Media/FACT_CHECK_STANDARD.md): public claim checking.
- [../19_GIS/GEOSPATIAL_PIPELINE.md](../19_GIS/GEOSPATIAL_PIPELINE.md): spatial evidence and join exceptions.

## APPENDICES

### Appendix A - Evidence extraction form

Record evidence ID; question; exact claim; publisher and artefact; row/field/page;
version and vintage; population/geography/period; classification; method;
calculation; confidence with basis; limitations; rights decision; second reviewer;
inclusion/exclusion reason; dependent products and correction history.

### Appendix B - Independent validation gate

A reviewer not responsible for the original extraction must locate the same source,
check meaning, rerun material calculations and confirm the limitations. Failure
returns the claim to unresolved status. A signed internal register alone does not
turn an unsupported assertion into VERIFIED evidence.