# Accessibility Standard

| Field | Value |
|---|---|
| Title | AFRA Global Accessible Publication and Interface Standard |
| Document ID | AFRA-20-ACCESSIBILITY-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - requirements, not a conformance statement |
| Purpose | Define evidence needed to release usable content across formats and abilities. |
| Scope | Documents, interfaces, maps, speech assets and media alternatives. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Articles 5.1 and 9 |
| Owner | Brand Director |
| Assurance | Programme Owner |
| Prepared | 2026-09-08 |

## PURPOSE

Charter BR-05 requires WCAG 2.2 AA minimum text/background contrast. That
`INTERNAL` requirement is a release target, not evidence that the existing palette,
CSS or PDF exporter meets it. Test actual output, including fallbacks and states.

## SCOPE

### Acceptance matrix

| Surface | Required check | Evidence retained |
|---|---|---|
| Text and controls | Measure rendered foreground/background combinations against applicable WCAG 2.2 AA criteria | Tool/version, colours, size/weight, criterion and result |
| Keyboard interface | All functions operable; meaningful focus order, visible focus and no traps | Task walkthrough with failures and fixes |
| Forms | Persistent labels, instructions, linked errors and preserved valid input | Screen-reader and keyboard submission/recovery test |
| Reflow | Content and controls remain readable under zoom and narrow views | Proofs identifying viewport/zoom and any necessary two-dimensional content |
| Documents | Semantic headings, language, reading order, table headers and meaningful links | Tagged-output inspection and assistive-technology reading test |
| Charts and maps | Non-colour encoding, units, uncertainty, source note and equivalent data/text | Comparison with source and keyboard-accessible equivalent |
| Audio/video | Checked captions, transcript and descriptions for material visual information | Human language review and synchronisation proof |
| Motion | Avoid essential information conveyed only by motion; provide applicable pause/reduced-motion behavior | Interaction and user-preference tests |

### Design and production procedure

Use sourced tokens from [KORENATION_BRAND_GUIDE.md](KORENATION_BRAND_GUIDE.md), but
select their combinations by measured results. Gold, copper, muted text and line
tokens are not automatically safe for small text or control boundaries. Replace
an inaccessible combination within the established palette or redesign the
component; do not quietly waive contrast because it is a brand colour.

Write useful alternatives: identify a chart's variable, trend only when evidenced,
limitations and table location. Describe a disputed boundary's treatment rather
than resolving its status in alt text. Do not repeat an entire dense table in an
image description when a structured table provides a better equivalent.

Test the final export rather than the editable source alone. Embedded fonts,
reading order, link targets and table continuations can change at export. An
accessible Markdown source does not prove its PDF is accessible. Where a format
cannot provide required access, release an equivalent accessible format alongside
it and disclose the specific limitation; do not claim blanket conformance.

### Review, complaints and failures

The content owner supplies representative tasks and intended languages. A reviewer
other than the preparer performs manual checks alongside automated checks; retain
the scope and limitations of both. Consultation with intended users requires
appropriate consent and must not condition benefits on participation.

Record a barrier by product/version, task, environment, reproduction and impact,
without collecting unnecessary disability information. Block a release that denies
access to essential content or action. Provide a usable alternative through an
approved support route, fix the source and recheck related formats. Track complaints
to resolution and notify affected users of the corrected edition.

## DEPENDENCIES

- [KORENATION_BRAND_GUIDE.md](KORENATION_BRAND_GUIDE.md): palette and typography provenance.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): acceptance and review responsibilities.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), BR-05, P2 and DOC rules: `INTERNAL` requirement source.
- [brand.py](../_tooling/brand.py): exporter font behavior; not an accessibility certificate.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Brand Director | PENDING accessibility test plan | Not recorded in this draft |
| Independent accessibility reviewer | PENDING output assessment | Not recorded in this draft |
| The Jurist / Lex | PENDING external claims review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Cross-format acceptance, barrier handling and scoped conformance evidence. |

## CROSS REFERENCES

- [../19_GIS/CARTOGRAPHIC_STANDARD.md](../19_GIS/CARTOGRAPHIC_STANDARD.md): map alternatives.
- [../23_Speeches/README.md](../23_Speeches/README.md): transcripts and audience access.

## APPENDICES

### Appendix A - Accessibility review record

Record product/hash, format, language, tasks, test environments, applicable
criteria, automated results, manual results, barriers, alternative formats,
remediation owner and retest evidence. A pass is scoped to that reviewed product;
new content, renderer, font or interaction changes require reassessment.