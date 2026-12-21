# AFRA Global / KoreNation - Reading the Atlas Without Overclaiming

| Field | Value |
|---|---|
| Document ID | AFRA-24-ATLAS-DECK |
| Version | 1.0.0 |
| Status | DRAFT - editorial and data-review briefing; no statistical release approval |
| Prepared | 2026-09-08 |
| Purpose | Give researchers, planners and editors a usable narrative for reading source coverage, geography, vintage and missingness correctly. |
| Scope | Atlas interpretation and provenance; no newly calculated indicators, maps, jurisdiction claims or programme-coverage claims. |
| Audience | Data editors, researchers, country planners and non-specialist Atlas readers |
| Owner | Communications Director |
| Assurance | Finance Director; Data Director and Research Lead review required |
| Inherits | Charter Articles 3, 4.3-4.4, 7, 9 and Appendix B |
| Review trigger | Before publication, licence decision, data refresh or source-status reconciliation |

## DEPENDENCIES

[DECK_STANDARD.md](DECK_STANDARD.md) controls production. A governs Atlas interpretation. G and L are generated INTERNAL records, not independently revalidated datasets in this task. C/W describe an earlier data gap; G/L report later data holdings. That difference is disclosed, not resolved by editing the Charter or asserting permission. No quantitative plate is copied into this manuscript.

## REFERENCES

| Key | Existing source | Version / vintage |
|---|---|---|
| C | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) | 1.0.0; 2026-09-07 |
| W | [White Paper](../03_WhitePaper/AFRA_GLOBAL_WHITEPAPER.md) | 1.0.0; 2026-09-07 |
| B | [Bible](../04_Bible/AFRA_BIBLE.md) | 1.0.0; 2026-09-08 |
| A | [Atlas data standard](../18_Atlas/ATLAS_DATA_STANDARD.md) | 1.0.0; 2026-09-08 |
| G | [Global Atlas](../18_Atlas/GLOBAL_ATLAS.md) | 1.0.0; generated 2026-09-08; retrieval vintage 2026-09-07 |
| L | [Atlas source licence register](../18_Atlas/SOURCE_LICENCE_REGISTER.md) | 1.0.0; generated 2026-09-08 |
| BR | [Brand source](../_tooling/brand.py) | Inspected 2026-09-08 |

## APPROVALS

| Role | Required review | Status |
|---|---|---|
| Communications Director | Readable, non-misleading narrative and visual render | PENDING |
| Finance Director | Evidence classification and absence of implied financial/programme reach | PENDING |
| Data Director / Research Lead | Source reconciliation, Atlas fidelity and any future recalculations | PENDING |
| The Jurist / Lex | External use and outstanding licence obligations referred by source owners | PENDING; no legal opinion authored here |
| Programme Owner | Exact-version release and any separately required source ratification | PENDING |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Complete provenance-led Atlas deck, disclosing source-status differences and withholding unvalidated quantitative slides. |

## CROSS REFERENCES

- [../18_Atlas/GLOBAL_ATLAS.md](../18_Atlas/GLOBAL_ATLAS.md): existing generated volume, not copied as new statistical evidence.
- [../18_Atlas/SOURCE_LICENCE_REGISTER.md](../18_Atlas/SOURCE_LICENCE_REGISTER.md): records per-series permissions and outstanding review.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): upstream licence-decision ownership.
- [../19_GIS/README.md](../19_GIS/README.md): geographic production ownership.

## APPENDICES

### Appendix A - Presentation Manuscript

Use BR paper, ink, forest and the missing-data hatch `///` on #e9e4d8. Georgia headings and Arial labels; AFRA Global and KoreNation as separate text names. Every footer reads DRAFT / ATLAS INTERPRETATION with source key, section and version. The diagrams are complete categorical infographics about evidence handling, not empty numerical chart templates. No actual map or indicator value is rendered.

## Slide 01 - An Atlas Is a Set of Claims You Can Inspect

**On-slide copy:**

AFRA Global / KoreNation

Read each figure through its publisher, series, observation period, retrieval vintage, geography and permitted use.

This briefing explains the Atlas evidence method. It does not announce programme coverage, territorial authority or new statistical findings. The available source records require reconciliation before their data-status claims are presented as one current position.

**Speaker notes:**

The purpose is to make the Atlas more understandable, not to make its pages appear more certain. A map and a table can both be persuasive without answering the reader's actual question. We will distinguish what a source measures, what the programme groups for publication and what the data cannot establish. The disclosure about source timing remains visible throughout.

**Visual specification:**

Central word "Claim" surrounded by labelled source fields "Publisher / Series / Time / Geography / Rights". No globe shaded in programme colours. Accessible text identifies an evidence model, not geographic reach.

**Evidence and slide footer:** INTERNAL - C 3 and 9.1; A 1-2; B chapter 4. No numerical finding or map licence asserted.

## Slide 02 - Start With the Source Record, Not the Picture

**On-slide copy:**

Publisher identifies who issued the data. Series identifies what was measured. Observation time identifies when the measurement applies. Retrieval vintage identifies the version obtained. Licence and recorded obligations govern the intended use.

A reachable endpoint is not permission. A completed source form is not independent proof that the declared permission is valid.

**Speaker notes:**

The brand tooling requires source metadata before rendering a chart, which is a useful structural check. It cannot by itself evaluate whether a rights claim entered into a field is legally sound. The data owner must retain and review the underlying evidence. This distinction keeps a software validation from being presented as licensing approval.

**Visual specification:**

Draw a labelled evidence card containing only field names and their explanations, not sample values. Caption: "Required provenance fields". Accessible text explains why each field matters. No third-party logo.

**Evidence and slide footer:** INTERNAL - A 2; BR Source class; C ATL-01/02. Metadata validation does not settle licensing questions.

## Slide 03 - Two Geographic Groupings Can Answer Different Questions

**On-slide copy:**

The Atlas carries a programme continent convention and a publisher-region classification.

Keep them distinct. State which grouping produced a table. Show disagreements instead of silently relabelling a publisher's region. A publication convention is not a political ruling, and a country absent from a source is a coverage limitation, not a status determination.

**Speaker notes:**

G describes classification differences; we are not reproducing its counts or recomputing them here. A reviewer should be able to trace every aggregation to its grouping. The programme cannot infer recognition or territorial status from a database key. Avoid a single unlabeled "region" field that mixes conventions and makes different results look contradictory when they answer different questions.

**Visual specification:**

Two parallel labelled containers: "Programme volume convention" and "Publisher region". A shared record connects separately to each; no country is named. Accessible text explains that the same record may have different grouping labels without a territorial claim.

**Evidence and slide footer:** INTERNAL - A 5-6; G 2-4; C ATL-04/09. Classification counts and political status not assessed.

## Slide 04 - Missing Is a Result of Coverage, Not a Zero

**On-slide copy:**

An observed zero, a missing value and a country absent from a series are different states.

The Atlas standard says its ingest can return only non-null observations. Counting returned nulls therefore does not establish country coverage. Coverage needs comparison against the declared reference set.

Display missing data explicitly and preserve the reason where known.

**Speaker notes:**

This is a method rule, not a new coverage calculation. A dataset can contain no null cells and still omit entities entirely. Reviewers should ask what denominator was expected, what was returned and whether aggregate entities were excluded appropriately. Do not label every returned entity as a country without checking the reference. These checks belong to the upstream data validation before a numerical slide is released.

**Visual specification:**

Three equal legend swatches: "Observed zero: valid measurement", "Missing value: unavailable", "Entity absent: no record". Use textual labels and hatch for absent data. Accessible text preserves the distinction without plotting any number.

**Evidence and slide footer:** INTERNAL - A 4 and 4.1; C ATL-08; BR MISSING_FILL/MISSING_HATCH. No coverage count calculated.

## Slide 05 - A Recent Download Can Contain Older Observations

**On-slide copy:**

Retrieval vintage and observation year are not interchangeable.

The Global Atlas warns that its held population figures mix observation years and omit places without data. A sum of held observations is not automatically a world estimate or a same-year comparison.

Do not erase dates to make a table look uniform.

**Speaker notes:**

G includes quantitative totals, but this deck does not restate them because this task has not independently recalculated them from the licensed store. The important editorial lesson is still available: preserve the period attached to each observation and explain the aggregation. A current publication date should never lend apparent freshness to an older measurement.

**Visual specification:**

Draw three unscaled rows labelled "Observation period", "Retrieval vintage" and "Publication date", connected by "Different meanings". No fictional dates or time series. Accessible text states that download date does not change observation time.

**Evidence and slide footer:** INTERNAL - G 1 caveat; A 3 and 7 D-4/D-5; C ATL-02. No aggregate or population estimate reproduced.

## Slide 06 - National Context Cannot Establish Provincial Need or Reach

**On-slide copy:**

A national indicator can describe national context within its source limits. It does not measure a province, identify an eligible individual or prove that programme services reach a community.

Province-level design needs sourced local baselines and its own eligibility evidence. Do not allocate national figures across localities and call the result measured.

**Speaker notes:**

This distinction matters when a planning audience wants to move quickly from a country page to a site decision. Neither population data nor an economic indicator certifies operational reach. The Charter requires local baseline and delivery evidence. L records a sub-national source limitation at its generation date; any later source must be checked for the exact geography and use before it fills that gap.

**Visual specification:**

"National context" is separated from "Provincial baseline" and "Programme reach" by labelled boundaries "No automatic inference". Accessible text says no values cross those boundaries in this diagram.

**Evidence and slide footer:** INTERNAL - A 7.1 and 8; L 4; C 7.2 PE-03..06 and ATL-07. No local allocation or coverage claim.

## Slide 07 - A Map Needs Its Own Evidence and Rights

**On-slide copy:**

Every map needs a declared boundary source, pinned version, geographic identifiers, coordinate reference system and treatment of disputed boundaries.

The programme takes no position on territorial disputes and no map may imply its jurisdiction. A statistical-series licence does not establish rights to a basemap or third-party logo.

No map is presented in this briefing.

**Speaker notes:**

Do not improvise a boundary image from a familiar online mapping service. Even a background map carries source and use questions. The local licence register's mapping statements are dated records, not a universal assessment of every mapping source. The GIS and data owners must resolve the exact asset and intended use, and counsel handles legal questions. The deck provides no legal permission.

**Visual specification:**

A map-publication checklist using text only: "Boundary source / Version / CRS / Dispute legend / Rights / No jurisdiction implication". No decorative geographic silhouette. Accessible text identifies required evidence, not a cleared map asset.

**Evidence and slide footer:** INTERNAL - C ATL-01..06/09 and BR-04; A 6; L 4. No mapping-rights conclusion or boundary choice made.

## Slide 08 - Disclosure: The Data-Status Records Differ

**On-slide copy:**

C Article 3.5 and W section 14 record E6 as open at their drafting date. Later generated Atlas records G and L report held series and describe their recorded licence basis.

L still marks O-6 Owner ratification and counsel review as outstanding. This deck does not close E6, approve licensing terms or treat the sources as one reconciled current status.

Quantitative publication remains withheld here.

**Speaker notes:**

This is a source-status discrepancy, not a claim that no data exists. Equally, the presence of generated data does not establish that all conditions for publication have passed. We have read the records and preserve the difference. Their responsible owners must reconcile the programme position. Do not provide an interpretation of the licence's legal effect in response to a question; refer it to counsel.

**Visual specification:**

Two source cards labelled with actual source dates: "C/W: 2026-09-07 drafting position" and "G/L: 2026-09-08 generated records". Between them: "Status reconciliation required". Accessible text includes L's outstanding review and no inferred permission.

**Evidence and slide footer:** DISPUTED / unreconciled source status - C 3.5; W 14; G metadata; L 3.3, DEPENDENCIES and APPROVALS. Dates identify source records only.

## Slide 09 - Make the Publication Check Reproducible

**On-slide copy:**

Before a numerical plate is reused, confirm its exact source file, series, entity set, unit, observation dates, retrieval vintage, licence record and transformations.

Recalculate in SQL or Python and independently validate. Inspect the rendered labels, missing-data treatment and scope statement. An attractive image is not a successful evidence check.

**Speaker notes:**

This is the hand-off specification for a later data-backed slide revision, not an unfilled slide waiting for a guessed chart. The current deck is complete as a methods briefing. Data owners should verify entity denominators and aggregate exclusions rather than copy a generated total into another medium. Editorial reviewers then check that the visual communicates the same limitations as the calculation record.

**Visual specification:**

Pipeline "Source record" to "Recalculation" to "Independent check" to "Rendered review" to "Release decision", with "Fail: withhold" at each stage. Accessible text states no stage is marked passed here.

**Evidence and slide footer:** INTERNAL rule basis - C 3.4, 9.1-9.3; A 2-8; BR Source. Proposed publication workflow; no computation performed in this deck.

## Slide 10 - What Question Can the Atlas Actually Answer?

**On-slide copy:**

Does the geography match the decision?
Do the observation periods match the comparison?
Are absent records visible in the coverage statement?
Are the exact intended-use rights and approvals evidenced?

Decision requested: agree the interpretation method and assign source-status reconciliation. Do not approve numerical publication, country eligibility or programme reach through this discussion.

**Speaker notes:**

Close with the question a reader needs answered, not with the size of the data collection. A useful Atlas may have clear limits; a misleading one conceals them. Record any new statistical request for the upstream data team with its intended use and required geography. Do not expand the scope into live ingestion or a Charter amendment as part of the presentation work.

**Visual specification:**

Four questions, followed by "Interpretation review now; data release separately". Accessible text repeats that distinction. No approval badge or map thumbnail.

**Evidence and slide footer:** INTERNAL basis - C 3, 7 and 9.1; A 7; B chapter 14. Editorial questions; source reconciliation and release pending.

### Appendix B - Evidence Boundary

All source descriptions are attributed INTERNAL records except the explicitly unreconciled status on slide 08. No series values, coverage totals, population aggregates or licence-law conclusions are reproduced. The presence of G/L prevents an honest claim that the Atlas directory contains no data work; the open review entries prevent an honest claim that publication is approved. Independent quantitative validation and legal review are outside this manuscript and remain unresolved.