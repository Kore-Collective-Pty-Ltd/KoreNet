# Template Library

| Field | Value |
|---|---|
| Title | AFRA Global Reusable Publication Recipes |
| Document ID | AFRA-20-TEMPLATE-LIBRARY |
| Version | 1.0.0 |
| Status | DRAFT - layout specifications; no exported assets supplied here |
| Purpose | Provide usable composition recipes with evidence and approval fields built in. |
| Scope | Report, plate, deck, form, social and speech layouts; excludes exporter changes. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 9 |
| Owner | Brand Director |
| Assurance | Programme Owner |
| Prepared | 2026-09-08 |

## PURPOSE

Reuse a controlled information structure rather than copying a previous document's
claims or signatures. Recipes below are proposed templates, not claims that a
design file, PDF or rights-cleared asset has been generated.

## SCOPE

### Template specifications

| Recipe | Reading order | Required attachment | Reject when |
|---|---|---|---|
| Programme report | Title/status/version; purpose; scope; findings and limitations; dependencies; references; approvals; revisions; cross references; appendices | Claim-to-source register and independent calculation review | Assumptions presented as outcomes |
| Atlas plate | Subject/period; map; legend; interpretation; evidence/rights strip; accessible table reference | Boundary/CRS manifest and final-size proof | Missingness or disputes hidden |
| Presentation | Literal subject; bounded argument; evidence visual; limitation; decision sought | Speaker notes with sources and distribution restrictions | Speaker notes contradict the visible slide |
| Human review form | Purpose; instructions; fields; evidence attachments; decision; reviewer/date | Privacy notice and retention decision | Pre-ticked approval or invented signature |
| Social card | Single evidenced statement; visible qualification; source/correction link | Approved caption, accessible description and asset rights | Cropping removes the qualification |
| Speech script | Draft notice; audience; complete speech; evidence map; release/delivery record | Speaker approval, rights and transcript instructions | Draft labelled as delivered words |

### Common metadata block

| Field | Completion rule |
|---|---|
| Title and document ID | Identify subject and stable record, not external certification |
| Version and status | Semantic version; DRAFT until the specific approval is recorded |
| Purpose and scope | State intended decision, audience and exclusions |
| Inheritance | Link the Charter and applicable clauses |
| Owner and assurance | Responsible roles; do not invent appointments |
| Prepared date | Actual drafting date; approval/delivery dates remain separate |

Follow DOC-00 section order. Place substantive work between Scope and Dependencies,
with detailed forms in Appendices. An empty approval cell is not consent; mark the
decision pending and identify the evidence required. A form's uncompleted fields
are inputs for an actual case, never purported records of completed work.

### Styling and production

Apply [KORENATION_BRAND_GUIDE.md](KORENATION_BRAND_GUIDE.md) and
[ACCESSIBILITY_STANDARD.md](ACCESSIBILITY_STANDARD.md). `INTERNAL` tooling fact:
[brand.py](../_tooling/brand.py) defines report and plate page specifications and
medium-specific font fallbacks. Consume those definitions during production rather
than inventing a new page geometry here. This task supplies Markdown only; the
parent production workflow handles generation and export.

Templates must retain visible draft notices, table units, source captions, image
credits and correction routes. No default signature, partner logo, balance,
accreditation badge or positive outcome is embedded. Blank datasets render an
explicit missing-data panel rather than a demonstration chart posing as evidence.

### Library lifecycle

Brand Director receives a use request and chooses the recipe. The preparer records
template version and content dependencies, produces a proof, and routes evidence,
rights and accessibility checks before human release approval. A template change
requires a representative proof for each affected medium. Retire old versions with
a replacement link and assess existing products; do not silently change their
approval basis. Rendering errors return the product with diagnostics and a retest
record; export success is not a substitute for review.

## DEPENDENCIES

- [BRAND_ARCHITECTURE.md](BRAND_ARCHITECTURE.md): identity placement.
- [KORENATION_BRAND_GUIDE.md](KORENATION_BRAND_GUIDE.md): sourced colours and fonts.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), DOC-00 through DOC-07: `INTERNAL` document requirements.
- [brand.py](../_tooling/brand.py): existing production definitions, not exported deliverables.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Brand Director | PENDING recipe review | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use controls review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Layout recipes, required inputs and version lifecycle. |

## CROSS REFERENCES

- [ACCESSIBILITY_STANDARD.md](ACCESSIBILITY_STANDARD.md): final-format checks.
- [../24_Presentations/README.md](../24_Presentations/README.md): deck production ownership.

## APPENDICES

### Appendix A - Template instantiation form

Record recipe/version, product ID, audience, medium, language, content sources,
asset rights, actual fonts, proof checksum, accessibility evidence, reviewer,
approval and distribution. Changes after proof approval return to review.

### Appendix B - Release package inventory

Supply editable source, final reviewed output, source/rights register, decision
record, accessible alternatives and correction contact. Mark any unavailable
component explicitly and withhold release when it is required for the intended use.