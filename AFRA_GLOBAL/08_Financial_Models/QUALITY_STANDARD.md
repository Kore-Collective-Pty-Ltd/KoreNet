# Financial Models — QUALITY STANDARD

| Field | Value |
|---|---|
| **Title** | Financial Models — QUALITY STANDARD |
| **Document ID** | AFRA-08-QUALITY_STANDARD |
| **Version** | 1.0.0 |
| **Purpose** | Define acceptance criteria for work in this directory. |
| **Scope** | Directory `08_Financial_Models` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6, 4.7, 8 |
| **Owner** | Finance Director |
| **Assurance** | Audit Branch |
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

### Specific to Financial Models

7. No model runs on an invented return - INV-01 must be set (Article 4.2)
8. Every input traces to a parameter ID; no hard-coded numbers
9. Downside and failure scenarios modelled with equal rigour to base case
10. Exact decimal arithmetic for money; never floating point (CUR-04)
11. Distribution never modelled from corpus or from new contributions (UBI-01/02)

## Review process

| Stage | Reviewer | Checks |
|---|---|---|
| Draft | Finance Director | Completeness, structure, scope |
| Evidence review | Audit Branch | Every claim traced to source |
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
Audit Branch, approved, indexed in `INDEX.md`, and recorded in
`GENERATION_LOG.md`.
