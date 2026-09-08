# Economic Development — QUALITY STANDARD

| Field | Value |
|---|---|
| **Title** | Economic Development — QUALITY STANDARD |
| **Document ID** | AFRA-12-QUALITY_STANDARD |
| **Version** | 1.0.0 |
| **Purpose** | Define acceptance criteria for work in this directory. |
| **Scope** | Directory `12_Economic_Development` |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 3, 5.1, 6.1, 7, 8.2 |
| **Owner** | Economic Development Director |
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

### Specific to Economic Development

7. UBI paid only from yield; reduces or pauses rather than touching corpus (UBI-01/02)
8. No participant pays to receive a benefit and none is rewarded for recruiting (P3, P4)
9. Every payment carries a correlation ID and reconciles end to end (UBI-07)
10. No lending or deposit-taking without the licence that requires (S6)

## Review process

| Stage | Reviewer | Checks |
|---|---|---|
| Draft | Economic Development Director | Completeness, structure, scope |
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
