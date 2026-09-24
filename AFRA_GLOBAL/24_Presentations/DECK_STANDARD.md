# AFRA Global / KoreNation - Editorial Deck Standard

| Field | Value |
|---|---|
| Document ID | AFRA-24-DECK-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - editorial specification; approval and external release pending |
| Prepared | 2026-09-08 |
| Purpose | Make each presentation independently understandable, source-checkable and honest about programme design. |
| Scope | Slide manuscripts, speaker notes, visual briefs, accessible production and release review for the declared presentation set. No investment offering, legal opinion or operational authorisation. |
| Owner | Communications Director; individual assignment not recorded here |
| Assurance | Finance Director; review not recorded here |
| Inherits | Charter Articles 2.4, 3, 4, 9.2, 9.3 and Appendix B |
| Evidence basis | INTERNAL: programme documents and local design tooling. Editorial layout choices are proposed specifications, not measured programme facts. |
| Review trigger | Before first use and whenever a cited source changes |

## DEPENDENCIES

- [../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md): controlling drafting standard; active for drafting, pending Owner ratification as an instrument.
- [../03_WhitePaper/AFRA_GLOBAL_WHITEPAPER.md](../03_WhitePaper/AFRA_GLOBAL_WHITEPAPER.md): technical argument; a draft, not independent evidence of operations.
- [../04_Bible/AFRA_BIBLE.md](../04_Bible/AFRA_BIBLE.md): narrative principles; not a source of statistics or legal conclusions.
- [../_tooling/brand.py](../_tooling/brand.py): AFRA / KoreNation palette, typography and missing-data treatment.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): local acceptance and reviewer roles. Authored does not mean approved, indexed or released.

## REFERENCES

| Key | Source location | Permitted use |
|---|---|---|
| C | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), version 1.0.0, effective 2026-09-07 | INTERNAL rules, recorded definitions, restrictions and named UNSET parameters |
| W | [White Paper](../03_WhitePaper/AFRA_GLOBAL_WHITEPAPER.md), version 1.0.0, generated 2026-09-07 | Attributed programme argument; claims remain bounded by C |
| B | [Bible](../04_Bible/AFRA_BIBLE.md), version 1.0.0, generated 2026-09-08 | Editorial narrative, not evidence of achieved outcomes |
| BR | [Brand source](../_tooling/brand.py), inspected 2026-09-08 | Palette HEX, register_fonts, Source and missing-data conventions; inspection date is not a dataset vintage |
| D | [Declared domain](../_tooling/generate_structure.py), domain 24 | Eight audience decks and this production standard |

## APPROVALS

| Review | Required evidence | Status |
|---|---|---|
| Communications Director | Signed editorial and visual review of the rendered deck | PENDING |
| Finance Director | Slide-level evidence review; financial terms and source limitations checked | PENDING |
| The Jurist / Lex | Recorded counsel sign-off for external-facing content; investor and Prospectus restrictions specifically reviewed | PENDING; no opinion supplied by this manuscript |
| Programme Owner | Approval of exact version and circulation scope | PENDING |

Internal drafting is authorised by the task. No external circulation, financial action, government engagement mandate or brand-rights grant follows from authorship. Review roles are required assignments, not claims that a reviewer is appointed or has signed.

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Initial substantive editorial, evidence and production standard for the declared decks. |

## CROSS REFERENCES

- [SCOPE.md](SCOPE.md): presentation-only boundary.
- [../07_Prospectus/README.md](../07_Prospectus/README.md): upstream Prospectus work; a directory reference is not an approved Prospectus.
- [../18_Atlas/README.md](../18_Atlas/README.md): geographic and statistical publication ownership.
- [../20_Brand/README.md](../20_Brand/README.md): institutional mark ownership and approval workflow.
- [../22_Launch/README.md](../22_Launch/README.md): downstream launch coordination, not launch authorisation.

## APPENDICES

### Appendix A - The Slide Contract

Use `## Slide NN - Actual title` for every projected slide. Write every title as an editorial assertion or direct question, not an instruction to the presenter. Include these four fields in this order:

1. **On-slide copy:** the complete words to be projected. No prompts to add statistics, testimonials or a partner name later.
2. **Speaker notes:** a complete spoken explanation, the important qualification and the transition or discussion cue. Notes may clarify but may not hide a qualification material to the visible claim.
3. **Visual specification:** a fully drawable diagram, typographic composition or sourced image brief, including labels, reading order, caption and accessible text. Non-quantitative process diagrams need no invented widths or percentages.
4. **Evidence and slide footer:** classification, source key with exact article/section, version or vintage, and limitation. C/W/B/BR resolve through the REFERENCES table in that same file. The renderer must expand these references in the accessible source appendix; abbreviated keys alone are not sufficient for a detached export.

Opening slides state DRAFT and designed status. Each deck has a visible disclosure slide and ends with questions and a bounded decision request. Repeated restrictions are deliberate: a slide detached from its deck must not become an unsupported institutional claim.

### Appendix B - AFRA / KoreNation Art Direction

Use AFRA Global as the programme title and KoreNation as a separate textual brand attribution. Do not draw a combined emblem. Until the brand custodian supplies cleared originals and usage permission, use plain names only, not a fabricated seal, crest or reconstructed logo.

The palette is copied from BR, not the unrelated Kore Collective branding:

| Token | Exact colour | Deck application |
|---|---|---|
| ink | #16201c | Main body copy |
| forest | #163f34 | Section titles, process outlines |
| forest-deep | #0c2c25 | Cover field and strong headings |
| copper | #b85c38 | Proposed actions, not success signals |
| gold | #cda349 | Rules and small accents, not body text on paper |
| paper | #f4f1e9 | Main background |
| paper-deep | #e9e4d8 | Missing-data field |
| white | #fffdf8 | Reversed cover text |
| muted | #66716b | Secondary annotations subject to contrast testing |
| line | #cfc9bc | Rules and non-essential dividers |

Use Georgia headings when available, Cambria next; BR falls back to Times-Roman. Use Arial for labels and body, Helvetica fallback, matching BR. Proposed slide canvas is 16:9. Proposed production sizes are 32 pt titles, 24 pt main copy and 16 pt footers, with wrapping rather than clipping. These are editorial specifications, not inherited measurements. Split an overcrowded slide at production only with a version update and a new slide-count check.

Keep one primary reading path, clear margins and a source band. Colour never carries meaning alone. Label all process stages; use a written stop condition as well as a stop symbol. Missing data uses #e9e4d8 and `///` hatching with the words "Not established from the cited sources". Never render it as an empty bar that could mean zero.

No stock photograph may stand in for a programme participant, site or achievement. The supplied manuscripts use original non-quantitative diagrams derived from C/W/B. Their captions must say "Programme design" or "Editorial specification". No third-party logos, protected humanitarian emblems, government seals, invented testimonials or currency imagery implying holdings.

### Appendix C - Evidence Editing and Source Conflicts

Label a documented rule INTERNAL even where its purpose is good. VERIFIED is reserved for an independent artefact supporting that exact claim. ASSUMPTION requires a declared basis and review date; it is not permission to invent an investment return. UNSET means no usable input here, not a measured zero. DISPUTED records an actual source conflict without selecting a convenient answer.

The White Paper and Bible contain broad rhetorical claims about institutional failure and use absolute amendment language. Do not turn those passages into empirical sector findings or legal opinions. In these decks, C Article 10 controls amendment language: no assurance that a rule is legally immutable. Financial and clinical benefits are design intentions until evidenced.

C Article 3.5 and W section 14 describe E6 at their own drafting dates. A subsequent data ingestion does not itself amend the Charter, approve a map, establish programme coverage or supply financial parameters. These decks contain no numerical Atlas series. Before adding one, obtain the exact data file, publisher, series, observation period, retrieval vintage, licence and transformations; have the upstream owner reconcile the source record. Do not silently "close E6" in a presentation.

For each material claim, the reviewer completes: Finding; Classification; Supporting source; Record/section; Calculation or "none - textual rule"; Confidence in textual traceability; Limitations. High confidence in a faithful paraphrase is not high confidence in delivery capacity. Do not promote W's statements of absence into freshly verified live counts.

### Appendix D - Charts and Accessibility

No quantitative chart is supplied by these manuscripts. If a later approved revision includes one, the face of the slide must name publisher, series, vintage, unit, population, period and classification. State licence and transformations in its source record. Bar charts start at zero unless a conspicuous justified exception is approved. All axes are labelled; maps state boundary source, disputed-area treatment, geographic identifiers and CRS. Missing and zero values must remain visually distinct.

Charts require reproducible SQL/Python calculations plus independent recomputation. Approved assumptions and scenario outputs are different records; never substitute one for the other. No financial scenario runs while INV-01 remains UNSET. Decorative rising curves, proportionally sized flows and coloured coverage maps are quantitative implications too and are excluded here.

Every visual brief supplies accessible text. The final renderer must preserve reading order, selectable text, source links and speaker-note access. Test contrast to WCAG 2.2 AA on the actual render; palette provenance alone is not a contrast test. Check projection legibility and exported-page clipping. Animation must not be required to understand the argument.

### Appendix E - Release and Corrections

Review the source manuscripts and the rendered deck together. Check slide numbering, complete notes, visual captions, source expansion, disclosure visibility, local links and all DOC-00 sections. A manuscript validator cannot certify visual rendering, data licences or legal release.

For investor use, require the exact approved Prospectus/disclosure package, counsel's recorded circulation advice and Owner approval. Until then the investor manuscript is restricted to internal design due diligence: no offering terms, subscriptions, capital call, return promise or invitation to invest. A disclaimer cannot cure solicitation in the body.

Record reviewers, version, scope, date and unresolved issues before external release. Retain rejected versions as superseded records; do not overwrite the evidence trail. Corrections to a circulated claim must identify the affected slide, prior wording, replacement, source and recipients. Do not alter a source document to make the deck pass.

The parent workflow owns export, indexing and generated status. This standard and its companion manuscripts do not regenerate those records or assert that publication gates have passed.