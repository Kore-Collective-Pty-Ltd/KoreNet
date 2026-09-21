# Bible Production Specification

| Field | Value |
|---|---|
| **Title** | AFRA Bible — Production Specification |
| **Document ID** | AFRA-04-BIBLE-PRODUCTION-SPEC |
| **Version** | 1.1.0 |
| **Status** | DRAFT — pending Owner approval and printer quotation |
| **Purpose** | Specify the physical and digital production of the coffee-table AFRA Bible. |
| **Scope** | Format, typography, colour, imagery, binding, print and digital output. Excludes content ([BIBLE_EDITORIAL_STANDARD.md](BIBLE_EDITORIAL_STANDARD.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 3 and 9 |
| **Owner** | Editorial Director |
| **Assurance** | Brand Lead |
| **Generated** | 2026-09-08 |

---

## 1. FORMAT

`INTERNAL`: the existing [production report](../exports/publication/PRODUCTION_REPORT.md)
and [exporter](../_tooling/export_publication.py) describe an internal-review
screen publication. The expanded manuscript requires a fresh parent render;
this specification does not certify that the current PDF contains this revision.
`ASSUMPTION - proposed production design`: dimensions, materials and prepress
targets below await printer and editorial review. They are not delivered-print
properties or evidence of a commissioned print run.

| Attribute | Specification | Rationale |
|---|---|---|
| Trim | **260 × 260 mm** square | Square holds a full-bleed plate without cropping; distinguishes it from A4 report stock |
| Extent | Recalculate after the full expanded manuscript and plates are laid out; no fixed page count adopted | Printer to specify imposition, signatures and any blank pages from the approved final extent |
| Orientation | Portrait-neutral (square) | Plates may be composed either way |
| Bleed | Proposed 3 mm all edges for print; confirm with selected printer | Screen proof is not evidence of a bleed-ready print file |
| Safe margin | 18 mm from trim | Protects text from binding creep |

### 1.1 On the square

The proposed square format gives conceptual plates and essays a common visual
rhythm. Full chapters take priority over forcing a fixed page count: preserve
readable type, source notes and chapter continuity, then determine the physical
extent. The manuscript's twelve book openings must not become substitutes for
the complete essays.

---

## 2. TYPOGRAPHY

These are proposed print-layout targets, not a font inventory certified for the
current screen PDF. Verify embedded fonts, rendering, licensing and actual body
settings against each delivered file. Preserve full manuscript text at readable
size instead of shrinking chapters to fit the former extent.

| Role | Face | Size | Leading |
|---|---|---|---|
| Book title | Georgia Bold | 34 pt | 40 pt |
| Chapter title | Georgia Bold | 22 pt | 27 pt |
| Body | Georgia Regular | 11 pt | 17 pt |
| Pull quote | Georgia Italic | 15 pt | 22 pt |
| Plate number | Arial Bold | 8 pt | 11 pt |
| Caption | Arial Regular | 8.5 pt | 12 pt |
| Source line | Arial Regular | 7 pt | 10 pt |

| Rule | Value |
|---|---|
| Measure | 62–72 characters |
| Alignment | Body justified; captions ranged left |
| Hyphenation | On for body, off for headings and captions |
| Plate number alignment | **Ranged left**, aligned to the plate edge |

### 2.1 Why the plate number is ranged left

Centred plate numbers float when plates vary in width, and read as decoration.
Ranged left, the number aligns to the plate and reads as a reference — which is
what it is.

---

## 3. COLOUR

The KoreNation palette, taken from the live brand implementation, **not** from the
Kore Collective corporate palette. The two are distinct and must not be mixed.

| Token | Hex | Use |
|---|---|---|
| `ink` | `#16201c` | Body text |
| `forest` | `#163f34` | Headings, primary series |
| `forest-deep` | `#0c2c25` | Rules, deep fills |
| `copper` | `#b85c38` | Accent, emphasis series |
| `gold` | `#cda349` | Highlight, secondary accent |
| `paper` | `#f4f1e9` | Page ground |
| `paper-deep` | `#e9e4d8` | Panel ground |
| `white` | `#fffdf8` | Reversed text |
| `muted` | `#66716b` | Captions, source lines |
| `line` | `#cfc9bc` | Hairlines, table rules |

| Attribute | Specification |
|---|---|
| Process | Current exporter describes an sRGB screen proof; CMYK is a proposed separate print deliverable |
| Conversion | Printer-selected output intent for actual stock/process; earlier ISO Coated v2 (FOGRA39) choice is provisional, not imposed on uncoated stock |
| Black | Proposed `100K` body text; printer to approve solid-black build and ink limits for actual stock; no delivered CMYK separation claimed |
| Spot colours | None specified — confirm with printer if `gold` fails on press |

### 3.1 Print risk

Proof `gold #cda349`, `copper #b85c38`, fine rules, reversed captions and body
contrast on the proposed stock. Their actual printed appearance cannot be
determined from hexadecimal screen values. **Colour approval requires the
printer's agreed physical proof, not screen approval alone.**

---

## 4. IMAGERY AND PLATES

| Rule | Specification |
|---|---|
| Resolution | 300 dpi at final size, minimum |
| Vector | Preferred for all diagrams and charts |
| Full-bleed plates | Extend 3 mm past trim |
| Caption | Every plate; no plate stands without one |
| Source line | Every data plate, per [../18_Atlas/ATLAS_DATA_STANDARD.md](../18_Atlas/ATLAS_DATA_STANDARD.md) |
| Licence | Record actual-use rights before public/print release; internal-review placement must retain unresolved-rights status |

### 4.1 Print licensing is a separate grant

Permission for one use does not, without its terms, establish another. Review
each actual asset for the intended medium, distribution, territory, modification,
attribution and any commercial use. Include font embedding and redistribution
conditions. Do not infer missing permission or confirmed clearance from the
absence of a record in this specification.

Conceptual illustrations derived from chapter headings are not empirical charts
or depictions of actual participants. Caption them accordingly. A source-data
licence does not establish rights clearance for every asset in the publication.
The [Source Licensing](../34_Data/SOURCE_LICENSING.md) record separately leaves
O-6 ratification outstanding; this specification neither accepts those terms nor
assumes that a conceptual Bible plate uses that dataset.

### 4.2 Emblems

Do not introduce the Red Cross emblem or a third-party mark without the required
express authority and actual-use review. Charter BR-04 is the programme source
for third-party mark restrictions. The exporter describes no third-party emblems
introduced by its workflow; that description still needs checking against the
actual final assets. Where no such emblem is used, record not applicable rather
than inventing an outstanding licence application. Legal questions go to counsel;
this specification makes no jurisdiction-specific legal finding.

---

## 5. PAPER AND BINDING

| Component | Specification |
|---|---|
| Text stock | 150 gsm uncoated cream, FSC-certified |
| Plate stock | 170 gsm matt-coated (if plate section printed separately) |
| Endpapers | 170 gsm, `forest-deep` solid |
| Cover board | 3 mm greyboard |
| Cover material | Cloth or matt-laminated litho wrap |
| Binding | **Section-sewn, case-bound** |
| Finish | Foil block, `gold`, front and spine |
| Head/tail bands | `copper` |

### 5.1 Why section-sewn

Section-sewn case binding is the proposed durability and opening preference,
not the only binding capable of meeting a performance requirement. Assess a
printer-supplied dummy at the actual extent and stock for opening, gutter loss,
handling and durability. A substitution requires documented editorial approval
against those requirements, not an unsupported universal claim about materials.

### 5.2 Uncoated stock

Uncoated cream is chosen for reading comfort over the whiter, glossier alternative.
It will render the plates slightly softer. That trade is accepted deliberately —
the book is to be read, not only looked at.

---

## 6. DIGITAL OUTPUT

| Output | Specification |
|---|---|
| Print PDF | PDF/X-4, CMYK, fonts embedded, 3 mm bleed, crop marks |
| Screen PDF | sRGB, fonts embedded, no bleed, bookmarked |
| Accessibility | Tagged PDF, logical reading order, alt text on every plate |
| Generation | Current illustrated screen workflow: [export_publication.py](../_tooling/export_publication.py); reproducibility and completeness must be checked for the actual revision |

The table above states target deliverables, not current certification. The current
illustrated workflow is [export_publication.py](../_tooling/export_publication.py);
[make_bible.py](../_tooling/make_bible.py) is a separate legacy path and must not
be assumed to include every expanded chapter. The parent must re-render and check
the revised manuscript across its requested formats; this editing scope runs
neither exporter and changes no generated files.

| Delivery state | Evidence and limitation |
|---|---|
| Existing illustrated screen PDF | Present under exports/publication; current-version inclusion requires a fresh render and text-completeness check |
| Exporter-described screen properties | sRGB, embedded fonts, bookmarks/contents and conceptual illustrations; verify on the actual regenerated file |
| Print PDF/X-4 and CMYK | Proposed, not delivered or certified here; requires output intent, correct page boxes, bleed where used, printer requirements and preflight |
| Tagged accessible PDF | Proposed; exporter expressly does not provide tagged PDF/UA or embedded alt-text structure |
| Companion descriptions/SVG | Useful review artefacts, not substitutes for PDF tags, reading order, accessible tables or a validated accessible edition |
| Public release | Pending content, actual-use rights, accessibility and Owner review; no print clearance asserted |

Accessibility acceptance should test logical reading order, heading hierarchy,
table headers, link descriptions, alternative text and navigation using competent
manual and automated review. A caption visible on a page does not prove that an
image has accessible alternative text. An accessible digital edition and a
press-ready print edition are distinct deliverables and may require separate PDFs.

---

## 7. PROOFING

| Stage | Requirement |
|---|---|
| 1 | Fresh digital proof — all 12 books/36 full chapters, source notes, links, tables, typography, alignment and absence of clipping |
| 2 | **Wet proof on final stock** — colour, especially `gold` and `copper` |
| 3 | Binding dummy — extent, bulk, spine width, lay-flat |
| 4 | Owner sign-off |

Stage 2 is not optional. Screen colour is not press colour, and the two palette
tokens most at risk are the two the brand most depends on.

---

## 8. WHAT WOULD BREACH THIS SPECIFICATION

1. Binding substituted without approved performance review and a suitable dummy.
2. Any image not cleared for print and commercial use.
3. The Red Cross emblem in any form, absent authorisation.
4. Kore Collective corporate colours substituted for KoreNation.
5. A run approved on screen proof alone.
6. A plate without caption, source line or alt text.
7. Body text set in rich black.

---

## DEPENDENCIES

| Dependency | Source | Status |
|---|---|---|
| Content | [AFRA_BIBLE.md](AFRA_BIBLE.md) | Expanded editorial draft; source review and approval pending |
| Editorial rules | [BIBLE_EDITORIAL_STANDARD.md](BIBLE_EDITORIAL_STANDARD.md) | Draft |
| Palette | [Brand implementation](../_tooling/brand.py) | Screen reference; press conversion not established |
| Plate sourcing | [../18_Atlas/ATLAS_DATA_STANDARD.md](../18_Atlas/ATLAS_DATA_STANDARD.md) | Draft |
| Image/font rights | [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md) plus actual asset inventory | **Actual-use clearance not established here** |
| Emblem review | Asset inventory and counsel where applicable | Verify exclusion; no application or approval assumed |
| Printer quotation | Current printer-issued scope required | **Not supplied for this review; procurement status unknown** |

## REFERENCES

1. [AFRA_BIBLE.md](AFRA_BIBLE.md)
2. [BIBLE_EDITORIAL_STANDARD.md](BIBLE_EDITORIAL_STANDARD.md)
3. [../18_Atlas/ATLAS_DATA_STANDARD.md](../18_Atlas/ATLAS_DATA_STANDARD.md)
4. [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Editorial Director | — | PENDING | — |
| Brand Lead | — | PENDING | — |
| Legal Counsel (emblems) | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Initial specification |
| 1.1.0 | 2026-09-08 | GitHub Copilot, editorial drafting | Supersedes fixed 31-page/32pp extent, blanket binding claims and implied delivered print/accessibility status; separates existing screen workflow from proposed prepress, rights and accessibility acceptance. |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [BIBLE_EDITORIAL_STANDARD.md](BIBLE_EDITORIAL_STANDARD.md) | Content counterpart |
| [../20_Brand/README.md](../20_Brand/README.md) | Owns the palette |
| [../31_Legal/README.md](../31_Legal/README.md) | Owns emblem clearance |

## APPENDIX A — BLOCKERS TO PRINT

**Press readiness is not established.** The following acceptance evidence is
required; an unreviewed item remains unknown rather than a claim that no work
has been done elsewhere.

| Acceptance item | Evidence required | Proposed owner |
|---|---|---|
| Complete revised content | Fresh full-text export, heading/body checks, source review and editorial sign-off | Editorial Director |
| Actual-use rights | Asset/font inventory, relevant terms, permissions where required, attribution and applicable Owner decisions | Data Director with counsel |
| Print manufacture | Printer quotation/specification, selected stock, final extent, imposition and binding dummy | Editorial Director and printer |
| Press file | CMYK/output-intent review, PDF/X-4 preflight, embedded fonts, page boxes and required bleed | Prepress specialist |
| Physical proof | Approved proof on agreed stock/process and recorded colour/legibility decisions | Brand Lead and Owner |
| Accessible edition | Tagged reading order, tables, links, image alternatives and competent accessibility validation | Accessibility reviewer |
| Release | Version-specific content, rights and production decisions; no assumed copyright approval | Programme Owner |

The existing screen PDF is a review artefact, not evidence that these print
conditions passed. A proposed material specification is not an order placed,
and a successful export is not a publication approval.
