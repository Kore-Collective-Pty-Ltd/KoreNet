# Digital Transformation — QUALITY STANDARD

| Field | Value |
|---|---|
| **Title** | Digital Transformation — QUALITY STANDARD |
| **Document ID** | AFRA-16-QUALITY_STANDARD |
| **Version** | 1.0.0 |
| **Purpose** | Define acceptance criteria for work in this directory. |
| **Scope** | Directory `16_Digital_Transformation` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 5.2, 6.1 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Security and Audit |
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

### Specific to Digital Transformation

7. Identity data collected on a minimum-necessary basis and never sold (P5)
8. Data residency follows national law; no export without lawful basis (S4)
9. Payments run on licensed, regulated rails with end-to-end reconciliation
10. Security controls fail closed where state is unknown (RISK-07)
11. Digital access is never a precondition of receiving a benefit

## Review process

| Stage | Reviewer | Checks |
|---|---|---|
| Draft | Chief Technology Officer | Completeness, structure, scope |
| Evidence review | Security and Audit | Every claim traced to source |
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
Security and Audit, approved, indexed in `INDEX.md`, and recorded in
`GENERATION_LOG.md`.
