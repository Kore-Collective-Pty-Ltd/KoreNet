$path = 'C:\Code\KoreNet\KoreNet\docs\whitepapers\courses\role-family\governance\orientation\06-instructor-guide.md'
$content = @'
# Role Family — Governance Family — Orientation (KN-RF-GOV) — Instructor Guide

## 1. Abstract

This instructor guide supports the delivery of the Orientation credential (`KN-RF-GOV`, reference `KN-CM-RF-GOV-ORI-001`) within the Kore Nation Academy role-family programme. It is restricted to faculty principals who hold a valid `RoleClaim (GOV)` at Instructor tier or above. Candidates are not permitted access to this guide before or during the credential sitting.

The guide covers: faculty entitlements; the 10-week delivery calendar; per-week faculty preparation notes; assessment staging and mark return timelines; rubric calibration instructions; escalation paths for misconduct or Bond of Honour concerns; and the guest practitioner policy.

## 2. Faculty Entitlements

Only principals with the following entitlement profile may access the live corridor during delivery:

| Entitlement | Scope | Actions Permitted |
|---|---|---|
| `RoleClaim (GOV)` — Instructor | corridor:academy:governance:orientation | Read-only on live records; write on training records |
| `DoctrineEnvelope` authoring | corridor:academy:governance:orientation | Draft and submit for ratification within the training namespace |
| `GovernanceBallot` facilitation | corridor:academy:governance:orientation | Open, close, and query training ballots |
| `AppealDossier` review | corridor:academy:governance:orientation | Read and annotate appeal dossiers in the training namespace |
| `BondOfHonour` countersignature | corridor:academy:governance:orientation | Countersign candidate bonds during W-02 issuance ceremony |
| Sentinel case resolution | corridor:academy:governance:orientation | Resolve CASE_OPEN and CASE_ELEVATED in the training namespace |
| Evidence bundle review | corridor:academy:governance:orientation | Read and annotate candidate evidence bundles for all Active Cases |

Faculty do not have write access to the live production corridor. Any write to production requires escalation to the Governance Lead. Faculty must hold a current (not more than 12 months elapsed) `EthicsCommitteeManifest` renewal.

## 3. Ten-Week Delivery Calendar

| Week | Theme | Sovereign Pillar Focus | Key Activities |
|---|---|---|---|
| W-01 | Orientation and Doctrinal Foundations | Pillar 1: Sovereign doctrine authoring and ratification | Induction; Bond of Honour briefing; Pillar 1 lecture |
| W-02 | Bond of Honour Issuance | Pillar 2: Bond of Honour issuance, retention, and revocation | Issuance ceremony; L-01 and L-02 labs; case C-01 assigned |
| W-03 | Quorum Architecture | Pillar 3: Quorum maths for sovereign approvals | Quorum maths workshop; L-03 and L-04 labs; case C-02 assigned |
| W-04 | Appeals and Bond Court | Pillar 4: Appeals and Bond Court procedure | Bond Court simulation; L-05 lab; cases C-03 and C-04 assigned |
| W-05 | Treaty Architecture | Pillar 5: Treaty making with external sovereign partners | Treaty framework lecture; L-06 lab; case C-05 assigned |
| W-06 | Governance Transparency | Pillar 6: Governance transparency and public ledger posture | Transparency posture workshop; L-07 and L-08 labs; case C-06 assigned |
| W-07 | Attributability and Conduct | Pillar 7: Role conduct attributable under Bond of Honour | Attributability lecture; L-09 and L-10 labs; cases C-07, C-08 assigned |
| W-08 | Advanced Cases and Synthesis | All pillars | Active case workshop C-09 and C-10; peer review; mock essay |
| W-09 | Mock Examination | All pillars (examination rehearsal) | Full mock sitting; invigilated; model answer distribution afterwards |
| W-10 | Review and Credential Sitting | All pillars | Mock debrief; individual oral review; credential sitting |

## 4. Per-Week Faculty Preparation Notes

### W-01 — Orientation and Doctrinal Foundations

Faculty preparation for W-01 requires the following actions at least 5 business days before the session. The training corridor must be active and all candidate KoreID credentials must have been pre-provisioned with `RoleClaim (GOV)` at the Orientation tier. Faculty must confirm the `EthicsCommitteeManifest` for the training corridor is current and the corridor's `SanctionedActionsLedger` is empty and in a clean state.

The doctrinal foundations lecture covers the seven sovereign pillars in full, the credential scope, the regulatory anchors (all five), the named concepts overview, and the Bond of Honour introduction. Faculty must not teach the Bond of Honour as a formality; they must communicate its absolute character clearly. Candidates who indicate they do not understand that the Bond is absolute, or who treat it as a ritual, must be individually followed up before W-02.

The induction session confirms that every candidate has read the handbook (02-handbook.md) and the lab runbook (03-lab-runbook.md). Faculty should conduct a brief verbal quiz on three to five named concepts to confirm reading. Candidates who have not read the materials must complete reading before W-02 or they will be unable to participate in the bond issuance ceremony.

---

### W-02 — Bond of Honour Issuance

Faculty preparation for W-02 requires pre-staging the Bond of Honour template records in the training namespace and confirming the KoreChain anchor service is operational. The anchor SLO test (L-02) depends on a live anchor path; if the anchor service is unavailable, faculty must prepare a contingency that uses a simulated anchor hash and notes this in the session record.

The bond issuance ceremony is a formal doctrinal moment. Faculty countersign each candidate's `BondOfHonour` record individually. Faculty must not bulk-countersign bonds; each countersignature is a personal commitment. Faculty must confirm the RSA-4096 signature on each bond before countersigning, using the LICK verification step detailed in L-01. A bond with a null RSA-4096 signature must not be countersigned; the candidate must re-submit the bond with a valid signature.

After the ceremony, faculty must confirm that all bonds have `anchor_pending=false` before closing the session. Any bond with `anchor_pending=true` at session close must be flagged in the training corridor incident log. The retention obligation of seven years applies to all bonds issued in the training corridor, even where the corridor is a sandbox environment.

Case C-01 is assigned at the end of W-02. Faculty must brief candidates on the evidence bundle requirement and confirm the submission deadline (end of W-03 unless faculty sets a later date). Faculty must remind candidates that the evidence bundle is submitted under Bond of Honour.

---

### W-03 — Quorum Architecture

Faculty preparation for W-03 requires verifying the `SovereignQuorum` configuration in the training namespace for all four categories (Standard, Constitutional, Emergency, Bond Court). The quorum maths workshop uses these configurations as live examples; incorrect configurations create confusion and must be corrected before the session.

The quorum maths workshop must include worked examples for at least three of the four categories, using the training namespace's actual eligible member count. The workshop must demonstrate the round-up rule explicitly, because it is the most common source of candidate error in examination settings. Faculty must walk through at least two borderline scenarios where the round-up changes the outcome.

Labs L-03 and L-04 require candidates to submit and close `GovernanceBallot` records in the training namespace. Faculty must monitor ballot `state_code` transitions in real time and intervene if any candidate closes a ballot below threshold. Candidates who attempt to close below threshold must be corrected immediately; the correction is itself a teaching moment on the sovereign consequence of a VOID ballot.

Case C-02 is assigned at the end of W-03. Faculty must confirm that candidates understand the relationship between `SovereignQuorum`, `GovernanceBallot`, and the `RatificationLedger`.

---

### W-04 — Appeals and Bond Court

Faculty preparation for W-04 requires staging a Bond Court simulation scenario with a pre-written `AppealDossier` that contains intentional evidentiary gaps. Candidates must identify the gaps and argue for or against admissibility. The simulation requires at least one faculty member to play the role of Bond Court panellist and one to play the appellant's representative.

The Bond Court simulation is the most challenging facilitated activity in the programme. Faculty must ensure that the scenario is realistic enough to test genuine reasoning but not so complex that candidates are overwhelmed in their first encounter. The scenario provided in case C-04 (Appeal Without Evidentiary Chain) may be used as the basis for the simulation. Faculty must not use a scenario that involves a sitting faculty member as a subject.

Lab L-05 walks candidates through the `AppealDossier` submission API and the `SovereignJudgement` record structure. Faculty must demo the LICK signing step for the dossier before candidates begin the lab independently. A common error is submitting the dossier with a MAC but without the RSA-4096 envelope signature; faculty must pre-empt this.

Cases C-03 and C-04 are assigned at the end of W-04. Faculty must confirm that candidates understand the distinction between procedural admissibility and substantive merit.

---

### W-05 — Treaty Architecture

Faculty preparation for W-05 requires preparing a `TreatyInstrument` draft in the training namespace with a simulated external counterparty. The counterparty's countersignature is simulated by a second faculty member holding a guest-credential in the training namespace. Faculty must not use a real external party's credentials.

The treaty framework lecture covers the full `TreatyInstrument` lifecycle: draft, submission, counterparty review, countersignature, ratification, lapse conditions, and void state. Faculty must explain the 30-day lapse window and its sovereign consequence clearly. Candidates who ask whether a lapsed treaty can be revived should be told: a new instrument must be filed; the lapsed instrument's filing date does not carry over.

Lab L-06 requires candidates to submit a `TreatyInstrument`, simulate the counterparty countersignature step, and confirm the `RatificationLedger` entry. Faculty must monitor the lab and confirm that no candidate is using a real external corridor endpoint.

Case C-05 is assigned at the end of W-05. Faculty must confirm that candidates understand what a `GovernanceTransparencyReport` discloses when a treaty lapses.

---

### W-06 — Governance Transparency

Faculty preparation for W-06 requires ensuring the training corridor's `GovernanceTransparencyReport` schedule is configured and that at least one report submission is pending, so candidates can observe a live submission workflow. Faculty must also confirm the `EthicsCommitteeManifest` is in place with a valid renewal date and that the `PublicRecordBundle` feed is operational.

The transparency posture workshop covers the six disclosure obligations of the governance transparency pillar: (1) quarterly transparency report; (2) `EthicsCommitteeManifest` currency; (3) `PublicRecordBundle` completeness; (4) `RatificationLedger` subscriber feed; (5) `GovernanceBallot` outcomes disclosure; and (6) sealed versus unsealed `SovereignJudgement` handling. Faculty must address the sealed vs. unsealed distinction carefully, as this is a common source of inadvertent disclosure.

Labs L-07 and L-08 walk candidates through the `GovernanceTransparencyReport` submission API and the `PublicRecordBundle` assembly workflow. Faculty must confirm that candidates understand the difference between a complete and an incomplete bundle, specifically the requirement for `GovernanceBallot` outcomes, `TreatyInstrument` headlines, and unsealed `SovereignJudgement` references.

Case C-06 is assigned at the end of W-06. Faculty must confirm that candidates understand the escalation path when the `GovernanceTransparencyReport` is overdue.

---

### W-07 — Attributability and Conduct

Faculty preparation for W-07 requires staging two scenarios in the training namespace: one where a `RevocationDecree` is submitted without a `SovereignJudgement` reference (mirroring case C-07), and one where an `EthicsCommitteeManifest` LICK signature mismatch is detected (mirroring case C-08). These scenarios are live in the training corridor and candidates interact with real API calls.

The attributability lecture covers the sovereign pillar "Role conduct remains attributable under Bond of Honour discipline" in detail. Faculty must explain that the Bond of Honour does not expire; that the seven-year retention period applies to all artefacts including training records; and that a finding against a candidate in the training corridor can be referenced in a Bond Court proceeding if the conduct was serious enough to constitute a breach of the Bond.

Faculty must not suggest to candidates that the training corridor is a consequence-free environment. The Bond of Honour applies to conduct in the training corridor. Any deliberate falsification, tampering, or LICK bypass in the training corridor is a Bond of Honour breach and must be escalated.

Labs L-09 and L-10 cover `RevocationDecree` drafting and `EthicsCommitteeManifest` LICK verification respectively. Faculty must confirm that every candidate can perform a LICK HMAC-SHA256 verification command correctly before L-10 is assessed.

Cases C-07 and C-08 are assigned at the end of W-07. These are the most technically challenging Active Cases; faculty should allocate additional office hours in the W-07 to W-08 window.

---

### W-08 — Advanced Cases and Synthesis

Faculty preparation for W-08 requires reviewing the evidence bundles submitted for cases C-01 through C-06 and preparing written feedback for each candidate. Feedback must be returned before the W-08 session so candidates can incorporate it into their W-08 work. Late feedback is a faculty obligation breach.

The advanced case workshop runs C-09 and C-10 in structured facilitation. For C-09, faculty must have prepared the `SovereignQuorum` configuration gap scenario in the training namespace. For C-10, faculty must have prepared the full Bond Court artefact set: `SovereignJudgement` draft, `RevocationDecree` template, and `SanctionedActionsLedger` extract. Candidates complete the final steps under faculty supervision.

The peer review component requires each candidate to review one peer's evidence bundle from C-05 or C-06 against the published rubric. Peer review comments are not marked but are submitted as a reflection exercise. Faculty must confirm that peer reviewers are not reviewing their own work.

The mock essay session requires candidates to write a 400-word response to a doctrinal essay prompt under timed conditions. Faculty may use one of the following prompts or one of their own devising: (a) the essay question reproduced in the mock exam (D.01); or (b) a prompt on the relationship between `RatificationLedger` integrity and ISO 37001 compliance.

---

### W-09 — Mock Examination

The mock examination replicates the credential sitting in full: closed-book, three hours, four sections (A 60 marks, B 70 marks, C 30 marks, D 40 marks), Section B gate (35 of 70 minimum). Faculty must:

- Confirm invigilator availability at least 3 business days before the session.
- Confirm the examination room is secure and free from unauthorised materials.
- Confirm every candidate has a valid KoreID persona active for the sitting.
- Distribute examination papers only at the start of the sitting.
- Not provide any clarification during the sitting beyond clarifying an evident typographic error.
- Collect all materials at the close of the sitting.

After the sitting, faculty distribute model answers and conduct a plenary debrief. The debrief covers: common errors in Section A; the Section B gate and why it exists; the artefact inspection methodology for Section C; and essay structure expectations for Section D.

Faculty must mark mock papers within 5 business days of the mock sitting and return written feedback to each candidate. The mock mark is not a credential mark but must be computed in full to give candidates an accurate formative signal.

---

### W-10 — Review and Credential Sitting

Faculty preparation for W-10 requires: confirming all Active Case evidence bundles (C-01 through C-10) have been submitted; completing all case bundle marking; preparing the individual oral review questions for each candidate; and confirming the credential sitting infrastructure is operational.

The individual oral review is 15 minutes per candidate. Faculty selects three questions from the candidate's evidence bundles — one where the candidate performed well, one where the candidate made a notable error, and one open question on a concept not directly addressed in the candidate's bundles. The oral review does not carry a separate mark but faculty may use it to adjust the border zone (58%–62% aggregate) by one mark band upward or downward.

The credential sitting follows the same format as the mock. Faculty must ensure invigilators are briefed and the corridor is in its clean credential-sitting state. After the sitting, faculty have 10 business days to return marks to the Academy Mark Registry. Marks must be submitted with all moderation evidence.

## 5. Assessment Staging and Mark Return Timelines

| Component | Weight | Submission Deadline | Faculty Return Deadline |
|---|---|---|---|
| Active Cases C-01—C-10 | 30% (150 marks) | End of W-08 | W-09 briefing session |
| Mock Examination (formative only) | Formative | End of W-09 session | W-10 day 1 |
| Credential Examination (Sections A–D) | 70% (if Active Cases weighted differently, adjust) | End of W-10 session | 10 business days post-sitting |
| Oral Review (border adjustment only) | Nil separate mark | W-10 session | Immediate |

All marks are submitted to the Academy Mark Registry via the governance corridor API. Marks must be LICK HMAC-SHA256 signed by the lead faculty principal before submission. A mark submitted without a valid LICK signature is rejected by the registry.

## 6. Rubric Calibration Instructions

Faculty must conduct a calibration session at the start of W-08 before returning case marks. Calibration requires at least two faculty markers to mark the same three evidence bundles independently, then reconcile to within 10% of each other. Bundles where the two marks differ by more than 10% require a third marker before any mark is released.

The following calibration anchors apply to all case rubrics:

- A candidate who cites the correct subsystem and concept but applies the wrong regulatory anchor receives 60% of the marks available for that dimension.
- A candidate who cites the correct subsystem but the wrong concept receives 50% of the marks available for that dimension.
- A candidate who produces no evidence artefact where one is required receives 0 marks for the evidence dimension.
- A candidate whose escalation record is incomplete (missing recipient, missing timestamp, or missing LICK signature) receives 50% of the escalation dimension marks.
- A candidate who cites all five regulatory anchors correctly for C-10 receives the full 2-mark bonus even if their analysis of one anchor is weak.

Faculty must retain calibration worksheets for seven years alongside candidate evidence bundles.

## 7. Escalation Paths for Misconduct and Bond of Honour Concerns

Faculty who observe or suspect a Bond of Honour breach during delivery must:

1. Immediately preserve all relevant evidence artefacts without alerting the candidate.
2. Suspend the candidate's write access to the training corridor pending investigation.
3. Escalate to the Academy Governance Lead via the sovereign escalation channel within 2 hours.
4. Create a Sentinel case in the training namespace and populate it with the evidence artefacts.
5. Not communicate the escalation to other candidates or faculty outside the direct chain.
6. Prepare a candidate misconduct report for the Academy Governance Lead within 24 hours.

Faculty who are themselves subject to a Bond of Honour concern during delivery must stand down from the assessment of affected candidates and notify the Academy Governance Lead. Faculty may not self-investigate. The Academy Governance Lead escalates to the Sovereign Auditor if the concern is substantiated.

## 8. Guest Practitioner Policy

The Academy welcomes guest practitioners from sovereign governance practice to deliver guest sessions during the programme. Guest practitioners must:

| Requirement | Detail |
|---|---|
| `RoleClaim (GOV)` | Minimum: read-only on the training corridor |
| Bond of Honour | Must hold a current Bond of Honour issued by the Academy |
| Regulatory disclosure | Must disclose any current regulatory investigation before the session |
| Confidentiality | Must be briefed on candidate confidentiality obligations |
| Content approval | Guest lecture content must be approved by lead faculty at least 5 business days before delivery |
| Evidence artefacts | Guest practitioners do not assess candidates; they do not access evidence bundles |

A guest practitioner who holds a Bond of Honour from a different sovereign corridor must have that bond accepted by the Academy Governance Lead before they participate. The acceptance record is stored in the training corridor and retained for seven years.

## 9. References

- `KN-CM-RF-GOV-ORI-001` — Orientation Credential Specification
- `01-syllabus.md` — Sovereign Pillars, Learning Outcomes, Assessment Architecture
- `02-handbook.md` — Doctrinal Deep-Dives, Named Concept Definitions
- `03-lab-runbook.md` — Pre-flight Checklist, Lab Exercises L-01—L-10
- `04-mock-exam.md` — Section A–D Model Answers
- `05-case-scenarios.md` — Active Cases C-01—C-10, Self-Study C-11—C-20
- OECD Principles of Corporate Governance
- Basel Committee — Corporate governance principles for banks
- ISO 37001 (Anti-bribery management)
- ISO 37301 (Compliance management)
- UN Convention against Corruption
'@
Set-Content -Path $path -Value $content -Encoding UTF8
Write-Host "06 lines: $((Get-Content $path).Count)"
