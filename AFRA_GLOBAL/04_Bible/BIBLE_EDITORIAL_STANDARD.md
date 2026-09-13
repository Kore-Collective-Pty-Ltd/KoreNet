# Bible Editorial Standard

| Field | Value |
|---|---|
| **Title** | AFRA Bible — Editorial Standard |
| **Document ID** | AFRA-04-BIBLE-EDITORIAL-STANDARD |
| **Version** | 1.1.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Govern what the AFRA Bible may assert, how it argues, and what it must never claim. |
| **Scope** | All 12 books and 36 chapters. Excludes physical production ([BIBLE_PRODUCTION_SPEC.md](BIBLE_PRODUCTION_SPEC.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 9, Appendix B |
| **Owner** | Editorial Director |
| **Assurance** | Research Lead; Legal Counsel for Appendix B |
| **Generated** | 2026-09-08 |

---

## 1. THE PROBLEM THIS STANDARD SOLVES

The AFRA Bible is the programme's doctrinal text. It is the document most likely
to be read by someone who reads nothing else, quoted without its surrounding
argument, and treated as authoritative long after the conditions it described
have changed.

It is also called a *Bible*, and that word carries an implication of settled and
revealed truth. The document is neither. It is a reasoned statement of intent by
a programme whose delivery is not established by the supplied design documents.
The Charter's pre-operational drafting posture is not an independent inventory
proving that no activity, institution or source record exists elsewhere.

Every rule below follows from that gap.

---

## 2. WHAT THE BIBLE IS AND IS NOT

| It is | It is not |
|---|---|
| A statement of intent and reasoning | A record of achievement |
| A description of a designed system | Evidence the system works |
| A doctrinal text, open to revision | A revealed or settled text |
| Argument the reader may reject | Instruction the reader must accept |
| Owned, dated and attributed | Anonymous or timeless |

### 2.1 The tense rule

**Proposed delivery uses a clearly normative or conditional voice. Source facts
are attributed to the document and provision that establishes them.** Verb tense
alone is not an evidence test: a verified historical fact could use the past
tense, while an unsupported present-tense assertion is still defective.

| Permitted | Prohibited |
|---|---|
| "AFRA is designed to…" | "AFRA has delivered…" |
| "The model would allocate…" | "The model allocated…" |
| "On the assumptions in Article 4…" | "Experience shows…" |

A proposed example is labelled at its introduction and must not acquire invented
dates, quantities, quotations or named participants. A source requirement is not
evidence that the requirement operates. Missing evidence means unknown for the
specified question, not proof of absence or wrongdoing.

---

## 3. EVIDENCE

| ID | Rule |
|---|---|
| E-1 | Every material factual claim identifies a supplied source, relevant provision and evidence class; hypothetical argument cannot stand in for a factual claim |
| E-2 | Quantitative assumptions cite their Charter identifier and approved basis; proposed qualitative examples add no parameter values or operational powers |
| E-3 | An unsourced number is removed, not softened |
| E-4 | Where sources conflict, both are given; the conflict is not resolved |
| E-5 | No regulatory, licensing, endorsement or partnership claim without scoped independent supporting evidence; this edition establishes none |
| E-6 | Use original language; any third-party quotation needs source, attribution and actual-use rights review without assuming clearance |

### 3.1 On E-3

Softening an unsourced figure — "approximately", "in the region of", "some" —
preserves its persuasive force while removing the ability to check it. That is
worse than the original claim. The figure comes out.

---

## 4. THE APPENDIX B CONSTRAINT

Charter Appendix B lists assertions the programme may not make. They apply to the
Bible with **no exception for rhetorical or doctrinal register**.

The temptation is specific and predictable: doctrinal writing reaches for the
absolute, and the absolute is exactly what Appendix B forbids. A sentence that
would be unremarkable in a sermon can be a regulatory misstatement in a document
that also describes a financial mechanism.

The [validator](../_tooling/validate.py) includes a limited subject-anchored
assertion scan. A passing scan cannot establish truth, completeness, legal
adequacy or publication clearance. Editorial review must also check unsupported
generalisations, source precedence, missing-data inferences and statements whose
wording falls outside that automated scan.

---

## 5. VOICE

| ID | Rule |
|---|---|
| V-1 | Plain language. If a sentence needs a glossary, rewrite the sentence |
| V-2 | The reader is an intelligent adult who has not agreed with us yet |
| V-3 | Argument, not exhortation. The reader may put the book down |
| V-4 | No unearned "we" — name who is speaking and on what authority |
| V-5 | Rhetoric may carry an argument; it may not substitute for one |
| V-6 | The strongest objection is stated in its strongest form, then answered |

### 5.1 On V-6

A doctrinal text that answers only weak objections tells the reader it has not
looked. Each book states the best case against its own position before answering
it, and where the objection has not been answered, says so.

---

## 6. WHAT THE BIBLE MUST DISCLOSE

Each book has a compact evidence-and-assumptions note covering its chapters:

1. The Charter's **pre-operational design posture**, distinguished from an unsupported finding of universal absence.
2. The supplied sources, relevant provisions and unresolved inputs; no empirical figures or forecasts are invented for this edition.
3. The **unresolved** mandate divergence at Charter Article 2.4.
4. No offer, solicitation, investment or legal advice; clinical chapters additionally give no medical advice.
5. The dated, revisable draft status and proposed nature of examples and recommendations.

The note supplies shared context without repeating a warning in every paragraph.
Material chapter claims still identify the relevant provision or nearby source.
Evidence classification distinguishes verified external facts, INTERNAL document
requirements, proposed ASSUMPTION, UNSET inputs and unresolved source conflicts.

### 6.1 Publication depth and structure

Preserve the exact twelve `# BOOK <Roman numeral> — <title>` headings and the
thirty-six `## <number>. <title>` headings in the manuscript: the
[publication exporter](../_tooling/export_publication.py) uses these as its
book and chapter contract. Each book retains three chapters in sequence. Do not
introduce numbered level-two appendix headings that can be mistaken for chapters.

The editorial design target is 12,000–18,000 manuscript words, not a funding,
impact or delivery target. Extent should arise from developed reasoning: several
paragraphs per chapter, a distinct thesis, an explicitly proposed operational
situation, the strongest relevant objection, a reasoned response and a useful
connection to the programme architecture. Length alone cannot establish quality.
Avoid repeating an interchangeable governance essay under different titles.

Do not describe education access as demonstrated learning, attrition as a proven
cause of success, or a credential's acceptance as universal. Do not infer safety
or detection failure from zero concerns alone. Describe constitutional amendment
and dissolution only within the actual source clauses; do not invent absolute
immutability or a priority for participant claims. No essay amends the Charter.

---

## 7. REVISION

| ID | Rule |
|---|---|
| R-1 | Versioned, dated, attributed. No silent amendment |
| R-2 | A superseded passage is recorded as superseded, not deleted |
| R-3 | Substantive change requires Owner approval |
| R-4 | A changed assumption forces review of every passage relying on it |

A doctrinal text that changes without a record invites the accusation that it
always said whatever is convenient. The revision history is the defence.

---

## 8. WHAT WOULD BREACH THIS STANDARD

1. An unevidenced claim of delivery in any tense.
2. An unsourced figure, softened or otherwise.
3. Any Appendix B assertion, however phrased.
4. An implied regulatory status, licence or endorsement.
5. A resolved conflict between sources.
6. An objection answered only in its weak form.
7. An amendment without a revision entry.
8. Disclosure confined to front matter.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Charter Articles 3, 9, Appendix B | [Charter](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) |
| Assumption identifiers | [../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) |
| Prohibited-assertion check | [Validator](../_tooling/validate.py), limited automated screening plus human review |
| Physical production | [BIBLE_PRODUCTION_SPEC.md](BIBLE_PRODUCTION_SPEC.md) |

## REFERENCES

1. [AFRA_BIBLE.md](AFRA_BIBLE.md)
2. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
3. [../33_Research/RESEARCH_ETHICS.md](../33_Research/RESEARCH_ETHICS.md)
4. [../03_WhitePaper/WHITEPAPER_EVIDENCE_REGISTER.md](../03_WhitePaper/WHITEPAPER_EVIDENCE_REGISTER.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Editorial Director | — | PENDING | — |
| Legal Counsel | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Initial standard |
| 1.1.0 | 2026-09-08 | GitHub Copilot, editorial drafting | Supersedes blanket tense and absence assertions; specifies source-scoped evidence, chapter depth, parser preservation and limits of automated checks. Approval remains pending. |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [AFRA_BIBLE.md](AFRA_BIBLE.md) | Governed by this standard |
| [BIBLE_PRODUCTION_SPEC.md](BIBLE_PRODUCTION_SPEC.md) | Physical counterpart |
| [../31_Legal/README.md](../31_Legal/README.md) | Owns Appendix B |

## APPENDIX A — THE TITLE

"Bible" was chosen for weight, and weight is precisely the risk. The word invites
the reader to treat the text as settled, revealed and beyond argument. It is none
of those.

Two options were open: change the title, or write against it. The programme chose
the second — the title stands, and the text works continuously to undercut the
authority the title borrows. Section 2's tense rule, section 5's insistence that
the reader may disagree, and section 7's revision record all exist to say the same
thing: *this is argument, and it can be wrong.*

If the tension between the title and the text is ever resolved in favour of the
title, this standard has failed.
