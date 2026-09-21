# Legal — QUALITY STANDARD

| Field | Value |
|---|---|
| **Title** | Legal — QUALITY STANDARD |
| **Document ID** | AFRA-31-QUALITY_STANDARD |
| **Version** | 1.0.0 |
| **Purpose** | Define acceptance criteria for work in this directory. |
| **Scope** | Directory `31_Legal` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2.4, 3.5, 5.2, App B |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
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

### Specific to Legal

7. Entity register reconciles to registry extracts, closing gaps E1-E3
8. No instrument asserts status the programme does not hold (L1, L4)
9. Legal opinions are advisory and confer no execution authority
10. Governing law and dispute forum named in every contract

## Review process

| Stage | Reviewer | Checks |
|---|---|---|
| Draft | The Jurist | Completeness, structure, scope |
| Evidence review | Programme Owner | Every claim traced to source |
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
Programme Owner, approved, indexed in `INDEX.md`, and recorded in
`GENERATION_LOG.md`.
