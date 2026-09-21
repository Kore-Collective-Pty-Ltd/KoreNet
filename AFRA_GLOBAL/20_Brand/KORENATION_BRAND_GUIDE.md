# KoreNation Brand Guide

| Field | Value |
|---|---|
| Title | KoreNation Programme Identity System |
| Document ID | AFRA-20-KORENATION-BRAND-GUIDE |
| Version | 1.0.0 |
| Status | DRAFT - human approval required |
| Purpose | Define the shared visual and verbal system without inventing identity assets. |
| Scope | Programme colour, typography, marks, layouts and production review. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 1.1, 2.4 and 9 |
| Owner | Brand Director |
| Assurance | Programme Owner |
| Prepared | 2026-09-08 |

## PURPOSE

Use KoreNation as the programme's shared design system. The Charter's recorded
governance identity is `INTERNAL`; a crest or institutional layout cannot establish
recognition, endorsement or legal powers.

## SCOPE

### Sourced palette

The following `INTERNAL` implementation facts match both the HEX mapping in
[brand.py](../_tooling/brand.py) and root variables in
[site.css](../../AFRA.Module/wwwroot/css/site.css). Proposed usage roles are design
instructions, not measured accessibility certifications.

| Token | Exact colour | Proposed role |
|---|---|---|
| ink | #16201c | Primary text |
| forest | #163f34 | Section emphasis and primary controls |
| forest-deep | #0c2c25 | Major headings and dark bands |
| copper | #b85c38 | Limited editorial accent |
| gold | #cda349 | Highlight, never the sole status cue |
| paper | #f4f1e9 | Document ground |
| paper-deep | #e9e4d8 | Secondary ground and missing-data fill |
| white | #fffdf8 | Light surface |
| muted | #66716b | Secondary text subject to contrast testing |
| line | #cfc9bc | Decorative separators, not automatically accessible controls |

No substitute navy/green system is introduced. Do not derive a new entity palette
from an institution's flag or a presumed regional identity. Colour pairs must be
tested in their actual size, weight and background before release.

### Typography and composition

The CSS declares Cormorant Garamond with Georgia/serif fallbacks for display and
Manrope with Trebuchet MS/sans-serif fallbacks for body. The PDF tooling attempts
Georgia then Cambria for serif and Arial for sans, with base-font fallbacks.
These are distinct medium-specific implementations; do not claim one font appears
in every export. Record the actual fonts embedded or substituted and verify glyphs,
rights and line wrapping in each language.

Keep the document title, status, version and evidence limitations prominent. Use
editorial spacing and restrained accents; do not style a design proposal as an
issued certificate. Tables need readable headers and units. Charts retain their
source note and missingness treatment when cropped into slides or social assets.

### Mark control

Use only a supplied original whose custodian has approved the intended medium and
audience. Record asset ID, checksum, provenance, permitted variants, background,
clear-space rule and minimum-size evidence. If those rules are not supplied,
request a proof decision; do not fabricate dimensions or redraw the crest. Plain
text naming is the drafting fallback, not a substitute assertion of mark clearance.
Never stretch, recolour, rotate or merge marks. Third-party marks require written
permission separately from data attribution.

### Voice and release

Prefer "the Charter records" for institutional descriptions and "proposed" for
unapproved arrangements. Avoid "official", "guaranteed" or certification-like
seals unless the precise claim and use have evidence. Brand Director checks the
proof; evidence reviewer checks implied as well as explicit claims; legal reviewer
checks external context; Owner approves the exact edition. A missing rights record
or illegible limitation returns the proof. Correct public misuse through versioned
withdrawal/correction, retaining the incident and distribution record.

## DEPENDENCIES

- [SCOPE.md](SCOPE.md) and [QUALITY_STANDARD.md](QUALITY_STANDARD.md): authorised brand remit and acceptance.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md): source attribution is separate from mark permission.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), BR-01 through BR-06: `INTERNAL` drafting authority.
- [brand.py](../_tooling/brand.py) and [site.css](../../AFRA.Module/wwwroot/css/site.css): colour and typography provenance only.

## APPROVALS

| Role | Decision for this version | Evidence/date |
|---|---|---|
| Brand Director | PENDING design review | Not recorded in this draft |
| The Jurist / Lex | PENDING external-use review | Not recorded in this draft |
| Programme Owner | PENDING publication approval | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Source-matched palette and medium-specific identity controls. |

## CROSS REFERENCES

- [../21_Media/README.md](../21_Media/README.md): public communication consumer.
- [../24_Presentations/README.md](../24_Presentations/README.md): slide consumer.

## APPENDICES

### Appendix A - Brand proof form

Record product/version, audience, source tokens, actual fonts, asset IDs and hashes,
rights/permission references, mark geometry checks, contrast measurements, language
proof, evidence caveats, reviewer and dated approval. Any material design change
after approval requires a new proof. A successful export does not approve content.