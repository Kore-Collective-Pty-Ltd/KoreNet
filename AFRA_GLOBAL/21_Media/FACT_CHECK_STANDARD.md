# Fact-Check Standard

| Field | Value |
|---|---|
| Title | AFRA Global Claim-Level Editorial Verification |
| Document ID | AFRA-21-FACT-CHECK-STANDARD |
| Version | 1.0.0 |
| Status | DRAFT - proposed verification procedure |
| Purpose | Decide whether each explicit or implied external claim is supportable. |
| Scope | Words, numbers, visual claims, quotations, translations and captions. |
| Inherits | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 3 and Appendix B |
| Owner | Communications Director |
| Assurance | The Jurist |
| Prepared | 2026-09-08 |

## PURPOSE

Make approval depend on evidence for the exact wording, not the reputation of its
author. A published source, a working endpoint and a licence label answer different
questions; none alone establishes a programme claim or permission to publish it.

## SCOPE

### Claim extraction and decisions

Break compound sentences into separately testable claims. Include what the image,
heading, logo placement and juxtaposition imply. Assign an ID and record the exact
candidate wording before searching the supplied evidence.

| Classification | Editorial decision |
|---|---|
| VERIFIED | Inspect the independent issuing artefact and verify that its scope supports the wording |
| INTERNAL | Attribute explicitly to the programme record; do not upgrade because it was signed internally |
| ASSUMPTION | State parameter, rationale and review trigger; keep outside actual-results totals |
| UNSET | Remove the unsupported assertion or state inability to determine |
| DISPUTED | Present the conflict and its sources; withhold a conclusion that chooses one without grounds |

### Discriminating checks

| Claim type | Check needed |
|---|---|
| Count or rate | Reproducible SQL/Python, inclusion rules, denominator, period and independent recalculation |
| Funding or holdings | Applicable counterparty-issued record, currency, date and restrictions; no pledge/receipt conflation |
| Accreditation or legal status | Issuing body, entity, jurisdiction, activity, validity and exact documentary scope |
| Relationship | Counterparty-issued acceptance for the claimed relationship; source credit is not partnership |
| Quotation | Actual recording or authorised written statement; draft speech is not a quote |
| Map or coverage | Boundary/indicator provenance, vintage, dispute and missingness treatment |
| Absence | Declared searched sources, query, date and exclusions; no estate-wide claim from a limited search |

Dates, amounts and source wording remain unchanged. Normalisation for comparison
must be disclosed and preserve the original. A numerical result with failed
independent validation is not publishable. A model result must remain labelled as
projection even when its arithmetic is correct.

### Documentary conflicts and rights

The retained Data records report acquisition and terms while the Charter retains
standing gaps. Record that conflict as an `INTERNAL` documentary issue; do not
rewrite upstream files or declare gaps closed. Historical endpoint tests establish
only their tested request and date. Do not repeat broad legal conclusions from a
source register as counsel's approval of the actual proposed publication.

Rights review records the actual asset, licence version, intended use and decision.
Non-commercial, adaptation, ShareAlike, logo and privacy questions require
use-specific review. They are not resolved by populating a metadata field.

### Release and failure handling

Independent reviewer marks each claim pass, revise, remove or unresolved with a
reason. Counsel reviews Appendix B and distribution; Owner approves final content.
A changed candidate invalidates affected claim checks. Keep a safe audit trail of
rejected language to support corrections, without republishing sensitive evidence.
Material unsupported claims found after release trigger withdrawal or correction
and downstream impact review.

## DEPENDENCIES

- [MEDIA_POLICY.md](MEDIA_POLICY.md): publication responsibilities.
- [../34_Data/DATA_CATALOGUE.md](../34_Data/DATA_CATALOGUE.md): historical inventory, with query limitations.

## REFERENCES

- [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md), Article 3.3/3.4: `INTERNAL` classification and evidence gate.
- [../34_Data/SOURCE_LICENSING.md](../34_Data/SOURCE_LICENSING.md), section 5: recorded pending decision.
- [../34_Data/EXTENDED_SOURCE_REGISTER.md](../34_Data/EXTENDED_SOURCE_REGISTER.md): historical source and terms observations.

## APPROVALS

| Role | Decision | Evidence/date |
|---|---|---|
| Communications Director | PENDING editorial procedure | Not recorded in this draft |
| The Jurist / Lex | PENDING independent and legal review | Not recorded in this draft |
| Programme Owner | PENDING publication | Not recorded in this draft |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | GitHub Copilot | Claim-level tests, conflicting records and rights separation. |

## CROSS REFERENCES

- [../19_GIS/BOUNDARY_SOURCE_POLICY.md](../19_GIS/BOUNDARY_SOURCE_POLICY.md): disputed spatial claims.
- [SPOKESPERSON_PROTOCOL.md](SPOKESPERSON_PROTOCOL.md): spoken and attributed claims.

## APPENDICES

### Appendix A - Article 3.4 claim worksheet

Record finding; exact candidate text; classification; supporting source;
record/row/field; calculation or "not applicable - qualitative statement";
confidence with rationale; limitations; rights decision; independent validation;
reviewer and final disposition. Confidence is not a substitute for evidence.