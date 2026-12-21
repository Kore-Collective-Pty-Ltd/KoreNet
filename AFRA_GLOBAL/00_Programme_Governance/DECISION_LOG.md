# Programme Decision Log

| Field | Value |
|---|---|
| Title | Programme Decision Log |
| Document ID | AFRA-00-DECISION-LOG |
| Version | 1.0.0 |
| Status | INTERNAL DRAFT - procedure proposed, pending adoption |
| Prepared | 2026-09-08 |
| Owner | Programme Owner |
| Assurance | Audit Branch; review pending |
| Inherits | [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md), all Articles |

## PURPOSE

Preserve the question, evidence, alternatives, rationale, dissent and authority behind each programme decision. A recorded proposal is not an approval; a recorded approval is not evidence of implementation. This document inherits the Charter without amending it or changing any AI authority.

## SCOPE

Programme assumptions, document adoption, dependency impacts and escalation decisions. This is a register design and operating procedure, not an execution ledger. Financial approvals, legal opinions and operational actions retain their own controls under Charter Articles 2.4 and 2.5.

`INTERNAL`: the Charter is active as a drafting standard but records its governance ratification as pending. `UNSET`: no verified entries supplied for this decision register. This is an evidence limitation, not a statement that decisions have never occurred. No prior decisions are inferred from document dates, repository activity or the existence of a named institution.

## DEPENDENCIES

| Dependency | Requirement before reliance |
|---|---|
| Charter Articles 0, 2.5 and 10 | Identify the actual decision-maker and applicable precedence |
| Decision evidence | Original instruction, meeting record or signed instrument with capacity evidence |
| Independent review | Reviewer distinct from proposer; conflicts disclosed |
| Document custodian | Named appointment and access to retained originals; appointment not asserted here |

## REFERENCES

- [Charter of Assumptions](CHARTER_OF_ASSUMPTIONS.md): Articles 3.3, 3.4, 9.3 and 10 govern evidence, revision and amendment.
- [SCOPE.md](SCOPE.md): programme-level decision boundary.
- [QUALITY_STANDARD.md](QUALITY_STANDARD.md): rationale and approval evidence requirements.

## APPROVALS

| Role | Decision required | Evidence/status |
|---|---|---|
| Programme Owner | Adopt register procedure | PENDING; no approval supplied |
| Audit Branch | Review completeness and traceability | PENDING; no attestation supplied |
| Legal reviewer | Review a decision with legal consequences | Required where applicable; no opinion supplied |

Approval of this format does not approve any row subsequently entered into it.

## REVISION HISTORY

| Version | Date | Change | Authority |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Initial authored register design and decision forms | Draft only |

## CROSS REFERENCES

The [Charter](CHARTER_OF_ASSUMPTIONS.md) remains the source of authority; this log records evidence of its exercise. [QUALITY_STANDARD.md](QUALITY_STANDARD.md) defines acceptance rather than an automatic completion status.

## APPENDICES

### A. Register Schema and Validation

The following schema is a proposed design pending adoption. Store sensitive originals in a controlled evidence repository; publish references and redacted summaries here, not personal identifiers or signatures.

| Field | Type and validation | Purpose |
|---|---|---|
| decision_id | Unique immutable text identifier | Stable citation across revisions |
| subject, requested_outcome | Non-empty text | Distinguish question from decision |
| proposer_ref, accountable_owner | Controlled role/person references | Accountability and separation |
| recorded_at, decided_at, effective_at | ISO 8601 timestamps; undecided dates null | Prevent retrospective effective-date claims |
| state | PROPOSED / REVIEWED / DECIDED / IMPLEMENTATION_VERIFIED / WITHDRAWN / SUPERSEDED | Evidence-backed lifecycle |
| decision_type | Document / parameter / programme amendment / escalation | Determine required authority |
| affected_clauses, affected_documents | Exact IDs and existing evidence references | Dependency review scope |
| options, rationale, dissent | Text; rationale mandatory even for rejection | Preserve alternatives and disagreement |
| evidence_items | Source, record/field, issuer, vintage, classification, confidence, limitation | Charter 3.4 claim support |
| authority_basis, decision_original_ref | Original instrument and capacity reference | An approval cannot rest on a name alone |
| conflicts, recusals, independent_reviewer | References and dispositions | Avoid self-approval |
| conditions, expiry, review_trigger | Testable conditions; explicit not-applicable rationale | Detect stale or conditional decisions |
| implementation_ref, verified_by | Separate evidence and reviewer | Verify effect without executing it |
| supersedes_id, revision_reason | Prior immutable ID and reason | Retain history rather than overwrite |

Register contents: **no verified entries supplied**. The schema is not a set of live records. An empty register must not be used to certify that no decisions, conflicts or obligations exist.

### B. Intake and Decision Workflow

1. Custodian receives a proposed decision and preserves its original source, receipt time and scope. Reject duplicate IDs; link repeat requests to the existing case without deleting either source.
2. Proposer supplies at least the considered alternatives, including deferral, and explains evidence gaps, cost basis, reversibility and affected clauses. An alternative need not have invented financial estimates to be considered.
3. Reviewer checks source classification and conflicts. DISPUTED evidence remains disputed; UNSET controlling evidence returns the request for sourcing. Silence is not approval.
4. Route Charter changes to the Owner under Article 10. Entrenched-clause changes require explicit Owner instruction naming the clause. This form creates no additional or delegated authority.
5. Record the decision verbatim by reference, plus rationale, dissent, conditions and authority evidence. If the rationale is absent, mark the record incomplete and request it; do not supply an inferred motive.
6. Notify affected document custodians and request acknowledgement. Decisions changing assumptions require the Owner's Charter amendment before downstream assertion.
7. Independently verify documentary implementation against the decision. Keep financial execution evidence separate. Close conditions only on evidence and retain superseded records.

### C. Decision Submission Form

| Prompt | Required response |
|---|---|
| What decision is requested, and why now? | Precise action, scope and timing basis |
| Which clauses govern it? | Clause IDs, precedence and any entrenched-clause impact |
| What alternatives were considered? | Benefits, disadvantages, uncertainties and deferral consequence |
| What is actually known? | Charter 3.4 evidence block for each material finding |
| What remains unknown? | Missing input, responsible sourcing role and proposed review date |
| Who is conflicted? | Declaration, recusal and replacement reviewer evidence |
| What would disconfirm the recommendation? | A test or specific evidence that changes the decision |
| How will implementation be checked? | Acceptance evidence, independent checker and affected document list |

### D. Periodic Control Review

At each proposed register review, compare every DECIDED record with its original approval, every implementation claim with separate completion evidence, and every superseded record with its successor. List missing originals, expired conditions, unresolved dissent and unacknowledged dependency changes. Record the review date and reviewer; the review frequency requires Owner adoption and is not supplied as an established timetable.

Release a register extract only after a second reviewer confirms completeness of the selected scope and redaction. An inability to verify a decision is reported as UNSET, not as a negative decision or proof of misconduct.