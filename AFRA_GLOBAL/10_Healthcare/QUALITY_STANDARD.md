# Healthcare — QUALITY STANDARD

| Field | Value |
|---|---|
| **Title** | Healthcare — QUALITY STANDARD |
| **Document ID** | AFRA-10-QUALITY_STANDARD |
| **Version** | 1.0.0 |
| **Purpose** | Define acceptance criteria for work in this directory. |
| **Scope** | Directory `10_Healthcare` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 6.2, 7, 8.2 |
| **Owner** | Health Director |
| **Assurance** | Clinical Governance Committee |
| **Generated** | 2026-09-08 |

---

## Acceptance criteria

Work in this directory is accepted only when **every** criterion below is met and
evidenced. These are pass/fail, not aspirational.

### Programme-wide (inherited from the Charter)

1. **Evidence.** Every material claim carries an Article 3.3 classification and
   cites its source. Unsourced figures are a defect, not a draft (Article 3.1).
2. **No prohibited assertions.** Nothing in Charter Appendix B is asserted
   without a cited, counterparty-issued artefact.
3. **No Charter contradiction.** A document contradicting the Charter is
   defective and is withdrawn or corrected — never reconciled (DOC-04).
4. **Document structure.** Title, Version, Purpose, Scope, Dependencies,
   References, Approvals, Revision History, Cross References, Appendices (DOC-00).
5. **Standards.** ISO 8601 dates, ISO 4217 currency, ISO 3166 countries (DOC-03).
6. **Hallucination check.** Article 3.4 block completable for every material
   finding. If any field cannot be filled, the finding is not published.

### Specific to Healthcare

7. Every practitioner holds current national registration, verified not asserted (HLTH-01)
8. No treatment or protocol promoted without regulatory approval in that jurisdiction
9. Adverse events reported to the national regulator and Audit Branch
10. No health outcome published without cited evidence (HLTH-06)
11. Care free at the point of delivery (HLTH-07)

## Review process

| Stage | Reviewer | Checks |
|---|---|---|
| Draft | Health Director | Completeness, structure, scope |
| Evidence review | Clinical Governance Committee | Every claim traced to source |
| Legal review (external-facing only) | The Jurist / Lex | Appendix B, jurisdiction, misrepresentation |
| Approval | Programme Owner | Final |

## Automatic rejection

Work is rejected without further review if it:

- states a figure with no cited source;
- presents `INTERNAL` evidence as `VERIFIED`;
- presents a projection as an outcome (REP-07);
- asserts recognition, licensing, insurance or audit that gaps E1–E6 leave open;
- renders missing data as zero (ATL-08);
- uses a third-party mark without written permission (BR-04);
- proposes funding distributions from corpus or from new contributions (UBI-02).

## Definition of done

A deliverable is done when it is authored, evidence-classified, reviewed by
Clinical Governance Committee, approved, indexed in `INDEX.md`, and recorded in
`GENERATION_LOG.md`.
