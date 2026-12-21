---
title: KN-X-DLT-BAS -- Instructor Guide
credential: KN-X-DLT-BAS
document-ref: KN-CM-DLT-BAS-X-001
classification: Faculty Restricted
version: 1.0
---

# KoreChain-DLT Bridge and Atomic Swap Architect -- Instructor Guide

**Credential:** KN-X-DLT-BAS | **Document ref:** KN-CM-DLT-BAS-X-001 | **Classification:** Faculty Restricted

---

## Abstract

This Instructor Guide is the primary reference for faculty delivering the KN-X-DLT-BAS credential programme: KoreChain-DLT Bridge and Atomic Swap Architect. It establishes faculty entitlements, the 10-week delivery calendar, week-by-week facilitation notes, assessment administration procedures, rubric calibration guidance, Bond of Honour escalation procedures, and guest practitioner governance.

This document is classified Faculty Restricted. It must not be shared with candidates or with any person who has not signed the KN-X-DLT-BAS Bond of Honour faculty declaration. All holders are subject to the Bond of Honour obligation: continuous and absolute.

---

## Sovereign Pillars

The following doctrinal constants govern all delivery, assessment, and governance activities associated with this credential. No faculty member has authority to vary these constants. Any variation requires a ratified Architecture Decision Record and Board of Examiners approval.

| Constant | Value |
|---|---|
| Credential identifier | KN-X-DLT-BAS |
| Document reference | KN-CM-DLT-BAS-X-001 |
| Bond of Honour | Continuous and absolute |
| KoreChain anchoring cadence | Every 15 minutes |
| LICK floor | HMAC-SHA256 |
| LICK sovereign ceiling | RSA-4096 HSM |
| Write SLO | 90 seconds |
| Batch compaction SLO | 300 seconds |
| SovereignIntervention SLO | 30 seconds |
| BridgeCustodyKey threshold | 3-of-5 SSS |
| WitnessCommittee standard quorum | 3-of-5 |
| SovereignIntervention quorum | 4-of-5 |
| ClaimProofWindow minimum | 1,800 seconds |
| ClaimProofWindow maximum | 604,800 seconds |
| Evidence retention | 7 years |
| BridgeInventory drift alert | 0.01% |
| PartialFillBuffer alert | 80% capacity |
| SwapState machine terminals | COMPLETED; REFUNDED |

---

## Faculty Entitlements

| Role | Access rights | Bond of Honour declaration |
|---|---|---|
| Lead Faculty | All credential artefacts including answer keys; cohort enrolment records; marking and moderation records | Required before first cohort assignment |
| Sovereign Auditor | All credential artefacts; Bond of Honour escalation records; regulatory notification records; all marking and moderation records | Required before appointment |
| WitnessCommittee Representative | Governance artefacts; BridgeAttestation records; SovereignIntervention records | Required before appointment |
| Guest Practitioner | Designated session materials only; no access to answer keys; no access to candidate records | Required before each engagement; retained 7 years |
| Teaching Assistant | Session materials as designated by Lead Faculty; no access to answer keys | Required before first session |

Faculty entitlements are granted by the Lead Faculty in writing. Entitlements may be suspended at any time by the Sovereign Auditor on grounds of Bond of Honour concern. Suspended faculty members must not deliver sessions until the Bond Court has reviewed the matter.

---

## 10-Week Delivery Calendar

The KN-X-DLT-BAS programme is delivered over 10 weeks. The following calendar specifies the topic, prerequisite artefacts, and approximate contact hours per week.

| Week | Topic | Prerequisite | Contact hours |
|---|---|---|---:|
| 1 | Programme orientation; Bond of Honour; sovereign doctrine introduction | None | 3 |
| 2 | Module 1: KoreBridge architecture; SwapState machine; HTLC fundamentals | None | 4 |
| 3 | Module 2: KoreVault custody model; BridgeCustodyKey; SSS threshold signing | Week 2 | 4 |
| 4 | Module 3: KoreChain anchoring; LICK signature hierarchy; BridgeAttestation | Week 3 | 4 |
| 5 | Module 3 continued: KoreNation compliance gateway; ISO 20022; FATF Rec 16 | Week 4 | 4 |
| 6 | Module 4: Security threat model; STRIDE analysis; ReentrancyGuard; pre-image security | Week 5 | 4 |
| 7 | Module 4 continued: WitnessCommittee governance; SovereignIntervention procedure | Week 6 | 4 |
| 8 | Module 5: Regulatory frameworks (MiCAR; MAS PS-N02; UK JMLSG); incident reporting | Week 7 | 4 |
| 9 | Active case assessment sessions (C-01 to C-10); mock examination sitting | Week 8 | 5 |
| 10 | Self-study case discussions (C-11 to C-20); cohort review; credential confirmation | Week 9 | 3 |

Total contact hours: 39. Self-directed study is expected at a ratio of approximately 2 hours per contact hour.

---

## Week-by-Week Faculty Notes

### Week 1 -- Programme Orientation

The primary objective of Week 1 is to establish the Bond of Honour as the governing obligation of the programme and to confirm that all candidates have read and signed the Bond of Honour declaration before any credential material is shared.

Faculty should open the first session by reading the Bond of Honour declaration aloud and inviting candidates to confirm their understanding. The declaration is not a formality; it is the foundational governance instrument of the credential.

The sovereign doctrine constants table should be introduced in Week 1 and candidates should be advised that these constants will appear verbatim in every artefact and examination. Deviation from a constant -- even by rephrasing -- is penalised in examination marking.

Week 1 is also the appropriate time to introduce the credential suite structure: syllabus, handbook, lab runbook, mock examination, case scenarios, and instructor guide (this document, Faculty Restricted). Candidates should understand the purpose of each artefact before beginning substantive study.

### Week 2 -- Module 1: KoreBridge Architecture

Module 1 introduces the fundamental architecture of KoreBridge and the SwapState machine. The key learning outcomes are:

- The candidate can enumerate the four SwapState values (PENDING, TIMELOCKED, COMPLETED, REFUNDED) and identify which are terminal.
- The candidate can describe the HTLC mechanism, including the role of the SHA-256 pre-image hash and the ClaimProofWindow.
- The candidate can explain why the ClaimProofWindow bounds [1,800 s, 604,800 s] are doctrinal constants.

Common misconceptions to address in Week 2:

- Some candidates believe that COMPLETED swaps can be reversed by SovereignIntervention. They cannot; COMPLETED is a terminal state.
- Some candidates conflate the ClaimProofWindow with the HTLC time-lock at the external chain level. These are distinct; the ClaimProofWindow is the KoreBridge-enforced window; the external chain time-lock is negotiated separately.

Faculty should use the SwapState transition table from the 05-case-scenarios.md appendix as a teaching aid. Do not share the active case answer keys.

### Week 3 -- Module 2: KoreVault Custody Model

Module 2 introduces the BridgeCustodyKey and the 3-of-5 SSS threshold scheme. The key learning outcomes are:

- The candidate can explain what Shamir's Secret Sharing achieves in the context of the BridgeCustodyKey.
- The candidate can describe the key ceremony procedure and the governance controls that surround it.
- The candidate understands that reconstructing the BridgeCustodyKey from fewer than 3 shares is computationally infeasible and that the 3-of-5 threshold cannot be reduced below 3 without a ratified ADR.

The BridgeInventory drift alert (0.01%) should be introduced in this week. Candidates should understand that BridgeInventory reconciliation is a continuous operational obligation and that any drift exceeding 0.01% triggers a mandatory BridgeIncidentDossier.

### Week 4 -- Module 3: KoreChain Anchoring

Module 3 Part 1 covers KoreChain anchoring and the LICK signature hierarchy. The key learning outcomes are:

- The candidate understands the 15-minute KoreChain anchoring cadence and can explain what happens when an anchor is missed.
- The candidate can explain the LICK hierarchy: HMAC-SHA256 is the mandatory floor; RSA-4096 HSM is the sovereign ceiling required for terminal state records and dossiers.
- The candidate understands that BridgeAttestation compaction occurs every 15 minutes with 3-of-5 WitnessCommittee quorum.

The CASE_OPEN (60 s) and CASE_ELEVATED (300 s) alert thresholds for BridgeAttestation gaps are introduced here. Faculty should walk through a gap scenario step by step.

### Week 5 -- Module 3: KoreNation Compliance Gateway

Module 3 Part 2 covers the KoreNation compliance gateway, ISO 20022 pacs.008 message validation, and the FATF Rec 16 Travel Rule payload. The key learning outcomes are:

- The candidate can explain the ISO 20022 pacs.008 schema elements required for a valid SwapProposal.
- The candidate can describe the FATF Rec 16 originator information requirements and identify the specific fields that KoreNation validates against the CorridorWhitelist.
- The candidate understands that a SwapProposal with an invalid or missing FATF Rec 16 payload is rejected at PENDING state and transitions directly to REFUNDED.

Faculty should conduct a worked example of a pacs.008 payload validation exercise using a sample SwapProposal. The CorridorWhitelist onboarding process should be described in full.

### Week 6 -- Module 4: Security Threat Model

Module 4 Part 1 covers the security threat model for KoreBridge and the named primitives that mitigate identified threats. The key learning outcomes are:

- The candidate can apply the STRIDE model to a cross-chain bridge scenario.
- The candidate can identify which named primitive mitigates each threat in the STRIDE analysis.
- The candidate understands the pre-image reuse attack vector and can explain how the ReentrancyGuard prevents it on the refund path.

Faculty should introduce all named primitives in this week: ReentrancyGuard, PartialFillBuffer, BridgeCustodyKey, FeeRouter, CorridorWhitelist, BridgeAttestation, BridgeAuditBundle, BridgeIncidentDossier, SwapProposal, SovereignIntervention. Candidates should be able to describe the function of each primitive from memory.

### Week 7 -- Module 4: WitnessCommittee Governance

Module 4 Part 2 covers WitnessCommittee governance and the SovereignIntervention procedure. The key learning outcomes are:

- The candidate understands the distinction between standard WitnessCommittee quorum (3-of-5) and SovereignIntervention quorum (4-of-5).
- The candidate can describe the step-by-step SovereignIntervention procedure: quorum assembly; intervention record signing; KoreChain anchor within 30 s SLO; BridgeIncidentDossier.
- The candidate understands that SovereignIntervention can only transition a swap to REFUNDED, not to COMPLETED.

This week is also the appropriate time to introduce the BridgeAttestation retrospective attestation procedure for quorum failure scenarios.

### Week 8 -- Module 5: Regulatory Frameworks

Module 5 covers the full regulatory anchor set: ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG. The key learning outcomes are:

- The candidate can state the specific operational obligation created by each regulatory anchor.
- The candidate can identify which artefact satisfies each regulatory anchor in the context of a KoreBridge incident.
- The candidate understands the MAS PS-N02 two-stage reporting structure (24-hour notification; 14-day full report) and the MiCAR competent authority notification obligation.

Faculty should work through at least two full regulatory notification scenarios in Week 8. Candidates frequently underestimate the specificity required in regulatory anchor citation and benefit from drill-style exercises.

### Week 9 -- Active Case Assessment

Week 9 is the primary assessment week. Active cases are assigned from the pool in 05-case-scenarios.md according to module prerequisites. The mock examination sitting also occurs in Week 9.

Faculty must ensure that:

- Each candidate has completed the prerequisite modules for the cases assigned to them.
- The submission portal is open and LICK-signed submissions are accepted.
- Answer keys are secured and have not been shared with candidates.
- The Faculty Pre-Delivery Attestation (as defined in 05-case-scenarios.md) has been signed and submitted to the Sovereign Auditor.

### Week 10 -- Self-Study Case Discussions

Week 10 is the reflective practice and credential confirmation week. The cohort discusses self-study cases C-11 through C-20 in facilitated sessions. The capstone case C-20 is recommended as a full-group exercise.

Faculty should conduct the final cohort review by comparing the cohort's actual performance against the marks distribution summary in 05-case-scenarios.md. Systemic gaps (e.g., consistently low scores in the regulatory anchor category) should be documented in the cohort report submitted to the Board of Examiners.

---

## Assessment Preparation Procedures

### Mock Examination Administration

The mock examination (04-mock-exam.md) is administered under invigilation in a single 4-hour sitting. Faculty must:

- Distribute printed copies of the examination paper or provide access to the portal submission interface. Do not distribute the answer key.
- Announce time warnings at 3 hours, 3 hours 30 minutes, and 3 hours 50 minutes.
- Collect all submissions at the 4-hour mark. Late submissions are not accepted.
- Mark Section A against the answer key before distributing Section B, C, and D marks to second markers.

Section A (MCQ) is marked by the Lead Faculty. Sections B, C, and D may be distributed to Teaching Assistants who have completed Bond of Honour declaration, subject to Lead Faculty oversight.

### Case Scenario Submission Administration

Active case submissions are received via the secured faculty portal. The portal records the LICK signature of each submission, the submission timestamp, and the candidate identifier. Faculty must verify LICK signature validity before accepting a submission.

Submissions that are not LICK-signed are invalid and must be returned to the candidate for re-submission. The re-submission does not reset the late penalty clock.

---

## Rubric Calibration Guidance

### Section B Scenarios (Mock Examination)

Section B scenarios are marked against a structured rubric with defined elements. The following calibration principles apply:

- **Element independence.** Each rubric element is marked independently. Strong performance on one element does not compensate for zero marks on another element where a doctrinal constant was violated.
- **Partial credit.** Within a rubric element, partial credit is awarded on a proportional basis. An answer that correctly identifies 3 of 4 required components in a 10-mark element receives 7 or 8 marks, at the examiner's discretion, with a rationale note.
- **Bond of Honour deduction.** Applied after all elements are scored. The 10-mark deduction reduces the total score; it does not reduce any individual element score.

### Section C Artefact Inspections (Mock Examination)

Section C artefact inspections have answer keys with 10 named findings per inspection (1 mark each). Partial credit is not available within a finding; either the candidate identified the finding correctly or did not.

Examiners should apply the principle of equivalent identification: if the candidate describes a finding in terms that are unambiguously equivalent to the answer key finding (e.g., different phrasing but the same defect), full credit is awarded with an examiner annotation.

### Section D Essay (Mock Examination)

Section D is marked against the 5-element rubric in 04-mock-exam.md. The elements are: conceptual analysis of threshold schemes (8 marks); doctrinal constants application (8 marks); failure mode identification (8 marks); regulatory compliance (8 marks); sovereign doctrine alignment (6 marks).

Faculty calibrating Section D marks should meet as a moderation panel before distributing individual marks to ensure consistent application of the rubric. At least 3 second-marked scripts should be discussed in the moderation panel before independent marking proceeds.

---

## Bond of Honour Escalation Procedure

### Suspected Violation by a Candidate

If a faculty member suspects that a candidate has committed a Bond of Honour violation during assessment or preparation, the following procedure applies:

1. Document the suspected violation in a written note, signed and dated, within 24 hours of identification.
2. Notify the Lead Faculty and the Sovereign Auditor in writing within 24 hours.
3. Do not share the concern with other candidates or with the suspected candidate until the Sovereign Auditor has made an initial assessment.
4. Preserve all evidence: submission artefacts, portal access logs, LICK signature records.
5. The Sovereign Auditor conducts an initial assessment within 5 working days. If the Sovereign Auditor finds prima facie grounds for a Bond Court referral, the matter is referred within 10 working days.
6. The candidate is notified of the referral in writing. The candidate's access to credential artefacts and assessment activities is suspended pending Bond Court outcome.
7. The Bond Court process takes a minimum of 30 working days. The Bond Court's decision is final and is documented in the credential governance record.

### Suspected Violation by a Faculty Member

If a faculty member believes that another faculty member has committed a Bond of Honour violation, the matter must be reported directly to the Sovereign Auditor. The Sovereign Auditor has authority to suspend the faculty member's entitlements pending investigation.

The Lead Faculty may not investigate allegations against themselves. If the Lead Faculty is the subject of a Bond of Honour allegation, the Sovereign Auditor assumes the Lead Faculty role for the duration of the investigation.

---

## Guest Practitioner Policy

Guest practitioners may be invited to deliver specialist sessions within the KN-X-DLT-BAS programme. The following conditions are mandatory.

### Eligibility

A guest practitioner must:

- Hold a current professional credential in an area relevant to the session topic (e.g., a DLT architecture credential, a regulatory compliance qualification, or equivalent demonstrated professional expertise).
- Not be a current or recent candidate for KN-X-DLT-BAS or any related credential in the same cohort cycle.
- Not hold a financial interest in the outcome of any candidate's assessment.

### Bond of Honour Briefing

Before a guest practitioner receives access to any session material, the Lead Faculty must:

1. Provide the guest practitioner with a copy of the Bond of Honour declaration.
2. Explain the sovereign doctrinal constants and the prohibition on sharing or referencing answer keys.
3. Obtain a signed Bond of Honour declaration from the guest practitioner.
4. Retain the signed declaration for 7 years in the credential governance record.

### Content Restrictions

Guest practitioners must not:

- Reference or quote from active case answer keys.
- Suggest to candidates which doctrine areas are likely to be examined.
- Vary sovereign doctrinal constants (e.g., suggesting that the 3-of-5 BridgeCustodyKey threshold is a 'typical' configuration rather than an immutable constant).
- Share session materials outside the programme without Lead Faculty approval.

A guest practitioner who breaches any content restriction must be removed from the session immediately. The breach must be documented and reported to the Sovereign Auditor within 24 hours.

---

## Cohort Reporting Obligations

At the conclusion of each cohort, the Lead Faculty must prepare and submit to the Board of Examiners a cohort report containing the following:

- Cohort size and completion rate.
- Pass rate for each active case (C-01 to C-10) and the mock examination.
- Bond of Honour deduction incidence and Bond of Honour fail incidence.
- Systemic gaps identified in cohort performance (by doctrine category).
- Recommendations for credential artefact amendments, if any.
- Confirmation that all evidence records, LICK-signed submissions, and faculty attestations have been archived for 7-year retention.

The cohort report must be countersigned by the Sovereign Auditor before submission to the Board of Examiners.

---

---

## Doctrinal Constant Delivery Notes

The following notes assist faculty in presenting each sovereign doctrinal constant with appropriate context and precision.

**Bond of Honour -- continuous and absolute.** Faculty should emphasise at the start of every session that the Bond of Honour is not a statement of good intentions; it is an enforceable governance obligation. The phrase 'continuous and absolute' means it operates without interruption and without exception. Candidates who ask whether there are circumstances in which it may be suspended should be told that it cannot be suspended by the holder; only the Bond Court has authority to act on an alleged violation, and that process does not suspend the obligation -- it adjudicates on whether it was honoured.

**KoreChain anchoring cadence -- every 15 minutes.** This constant has both operational and audit implications. Operationally, it establishes the maximum acceptable staleness of on-chain evidence. Candidates frequently ask why 15 minutes was chosen rather than a shorter or longer interval. The answer is that the 15-minute cadence balances chain throughput, evidence freshness, and the WitnessCommittee quorum assembly time. The constant is ratified by the Board of Examiners and is not subject to per-deployment adjustment.

**LICK hierarchy -- HMAC-SHA256 floor; RSA-4096 HSM ceiling.** Faculty should explain the rationale for having two levels: the HMAC-SHA256 floor ensures that every record has a machine-verifiable integrity seal even in low-resource environments; the RSA-4096 HSM ceiling ensures that terminal state records and incident dossiers are signed with a cryptographic standard that satisfies the most demanding regulatory environments (MAS PS-N02; MiCAR). A record signed only to HMAC-SHA256 level is a valid operational record but is not sufficient for regulatory submission.

**SLO bounds.** Faculty should be prepared to explain the origin of each SLO bound. The 90-second write SLO reflects the sum of: KoreBridge processing time; KoreNation validation time; KoreChain submission latency; and a margin for peak load. The 300-second compaction SLO reflects the WitnessCommittee quorum assembly time plus KoreChain propagation time. The 30-second SovereignIntervention SLO is the most demanding and reflects the urgency of a governance override operation.

**SSS 3-of-5 threshold.** Faculty should be prepared to explain why 3-of-5 was chosen over simpler schemes (2-of-3, single custodian). The answer is: 2-of-3 does not provide sufficient loss tolerance if two holders are incapacitated simultaneously; a single custodian is incompatible with the Bond of Honour governance model, which requires distributed accountability. 3-of-5 provides a balance of loss tolerance (2 holders may be unavailable) and security (2 compromised holders cannot reconstruct the key).

---

## Pre-Cohort Preparation Checklist

The Lead Faculty should complete the following checklist before the first session of each cohort delivery.

| Item | Action required | Responsible |
|---|---|---|
| Bond of Honour declarations | Collect signed declarations from all faculty and guest practitioners before sharing any materials | Lead Faculty |
| Credential artefact version check | Confirm that all artefacts carry document ref KN-CM-DLT-BAS-X-001 and match the current ratified version | Lead Faculty |
| Answer key custody | Confirm that active case answer keys are stored in secured faculty portal; verify access controls | Lead Faculty and Sovereign Auditor |
| Cohort enrolment | Verify candidate enrolment records and module prerequisite completions | Lead Faculty |
| Guest practitioner briefing | Complete Bond of Honour briefing for any guest practitioners; obtain signed declaration | Lead Faculty |
| Submission portal | Verify that the LICK-signed submission portal is operational and accepting test submissions | Lead Faculty |
| Sovereign Auditor availability | Confirm Sovereign Auditor availability for Weeks 9 and 10 and for any Bond of Honour escalation during delivery | Lead Faculty and Sovereign Auditor |

---

## Session Delivery Standards

Faculty delivering KN-X-DLT-BAS sessions must observe the following standards in every session:

- Sovereign doctrinal constants must be stated verbatim. Do not paraphrase (e.g., 'roughly every quarter hour' instead of 'every 15 minutes'). Candidates learn the constants through repetition, and imprecise delivery leads to imprecise examination answers.
- Named primitives must be introduced with their full identifier. 'The guard' is not sufficient; 'ReentrancyGuard' is the required identifier.
- Regulatory anchors must be cited by their full designation. 'The FATF rule' is not sufficient; 'FATF Rec 16' is the required designation.
- Where a faculty member is uncertain about a doctrinal constant, they must not speculate. The correct response is to note the question, consult the 02-handbook.md, and provide a confirmed answer at the next session.
- Faculty must not solicit or receive input from candidates about answer directions for active cases during sessions in which those cases are open for submission.

---

## Post-Session Documentation Obligations

After each delivery session, the Lead Faculty must produce and retain a session record containing:

- Date and duration of session.
- Topics covered and artefact sections referenced.
- Attendance record.
- Any questions raised that required deferred answers; and the confirmed answers provided.
- Any Bond of Honour concerns identified; and the action taken.

Session records must be LICK-signed and retained for 7 years alongside the cohort record.

---

## Examiner Independence Requirements

The following requirements apply to all persons involved in marking active case submissions and mock examination papers:

- Examiners must not have a personal or commercial relationship with any candidate whose work they mark.
- Examiners must declare any potential conflict of interest to the Lead Faculty before marking assignments are made.
- A conflict of interest that is not declared before marking but is subsequently identified constitutes a Bond of Honour violation.
- If a conflict is identified after marking but before marks are confirmed to candidates, the work must be re-marked by an independent examiner. The original mark is voided.

---

## Credential Confirmation Procedure

At the conclusion of Week 10, the Lead Faculty confirms to the Sovereign Auditor the list of candidates who have met all credential requirements. The credential confirmation requires:

- All active case marks confirmed (minimum 65% per case; no Bond of Honour fail outstanding).
- Mock examination mark confirmed (minimum 65%; no Bond of Honour fail outstanding).
- Bond of Honour declaration on file.
- No outstanding Bond Court matters.

The Sovereign Auditor countersigns the confirmation list. The credential issuance record is anchored on KoreChain within one KoreChain anchor cycle (15 minutes) of the Sovereign Auditor countersignature. The credential record is retained for 7 years.

---

---

## Frequently Asked Faculty Questions

The following questions arise repeatedly in faculty preparation sessions. The responses are authoritative for delivery purposes.

**Q: May a candidate use the 02-handbook.md during an active case submission?**
A: Yes. Active case submissions are open-book with respect to the credential artefact suite. Candidates may consult the 02-handbook.md, the 03-lab-runbook.md, and the 04-mock-exam.md. They may not use external sources not authorised by the Lead Faculty, and they may not consult other candidates.

**Q: If a candidate's answer contains a Bond of Honour deduction trigger but also demonstrates strong operational analysis, can the examiner exercise discretion on the deduction?**
A: No. The Bond of Honour deduction is mandatory and non-discretionary. An examiner who declines to apply the deduction is themselves in breach of the Bond of Honour marking obligation. The deduction must be applied and annotated in the marking record.

**Q: A candidate has asked whether the 15-minute anchoring cadence applies to test corridor environments. Does it?**
A: The anchoring cadence is a sovereign doctrinal constant that applies to all production corridor environments. Test environments are not bound by production SLO constants. Faculty should clarify to the candidate that examination answers referencing test or development environments are assessed against the production sovereign doctrine.

**Q: A guest practitioner has suggested that a corridor could use ECDSA rather than RSA-4096 for the LICK sovereign ceiling. Is this permissible?**
A: No. RSA-4096 HSM is the sovereign ceiling. ECDSA is not an accepted substitute at the ceiling level. The guest practitioner must be corrected immediately. If the guest practitioner persists, the session must be paused and the matter reported to the Sovereign Auditor. The guest practitioner's Bond of Honour declaration should be reviewed.

**Q: Can a candidate re-attempt a Bond of Honour fail case in the same cohort cycle?**
A: Not until the Bond Court has reviewed the matter and issued a finding. The Bond Court minimum process is 30 working days. If the cohort cycle ends before the Bond Court process is complete, the candidate must wait for the next cohort cycle.

**Q: What is the Lead Faculty's obligation if a candidate's submission contains material that may constitute a regulatory breach (e.g., a recommendation that would violate FATF Rec 16 in a real deployment)?**
A: The material appears in a controlled academic assessment context and does not itself constitute a regulatory breach. The faculty obligation is to mark the answer against the rubric (the answer will score zero on the regulatory element) and annotate the marking record. No external regulatory notification is required.

---

## Annual Credential Review Obligations

The KN-X-DLT-BAS credential body of knowledge is subject to annual review by the Board of Examiners. The Lead Faculty must contribute to the annual review by submitting:

- Cohort performance data for the preceding 12 months.
- Any proposed amendments to sovereign doctrinal constants, with supporting rationale and proposed ADR reference.
- Any proposed amendments to the active case pool or self-study case pool.
- Any amendments to the regulatory anchor set arising from changes in FATF, MiCAR, MAS, or UK JMLSG guidance.

Amendments approved by the Board of Examiners are incorporated into the credential artefact suite and issued as a new version carrying an updated document control metadata block. All prior versions are deprecated 90 days after the new version is issued.

Faculty must ensure that candidates are assessed against the artefact version current at the time of their enrolment, not a later version issued during their cohort cycle.

---

## Emergency Delivery Continuity

If the Lead Faculty is unable to continue delivery due to illness or an irresolvable Bond of Honour matter, the following continuity procedure applies:

1. The Sovereign Auditor assumes the Lead Faculty function immediately.
2. If the Sovereign Auditor is also unavailable, delivery is suspended until a qualified replacement can be identified. The Board of Examiners is notified within 24 hours.
3. Candidates are notified of the suspension and the expected resumption timeline within 24 hours.
4. All open active case submission windows are extended by the number of calendar days lost to the suspension.
5. The cohort record is annotated with the continuity event and the actions taken.

---

---

## Cross-Reference to Credential Artefact Suite

This Instructor Guide is one of six artefacts in the KN-X-DLT-BAS credential suite. The following table provides the authoritative cross-reference for faculty.

| Artefact | Reference | Classification | Purpose |
|---|---|---|---|
| 01-syllabus.md | KN-CM-DLT-BAS-X-001 | Public | Programme learning outcomes, module structure, prerequisite map |
| 02-handbook.md | KN-CM-DLT-BAS-X-001 | Public | Full body of knowledge; all doctrinal constants; reference tables |
| 03-lab-runbook.md | KN-CM-DLT-BAS-X-001 | Public | Lab exercises; CLI procedures; verification steps |
| 04-mock-exam.md | KN-CM-DLT-BAS-X-001 | Public | Four-section mock examination; Section A answer key Faculty Restricted |
| 05-case-scenarios.md | KN-CM-DLT-BAS-X-001 | Public (case text); Faculty Restricted (answer keys) | Active and self-study cases; 40-mark rubrics; regulatory matrices |
| 06-instructor-guide.md | KN-CM-DLT-BAS-X-001 | Faculty Restricted | Delivery calendar; week notes; escalation procedures; this document |

Faculty should confirm that all six artefacts are at the same version before beginning a cohort delivery. If any artefact is at a different version, delivery must be paused until the inconsistency is resolved with the Board of Examiners.

---

## Candidate Readiness Assessment

Before assigning active cases in Week 9, the Lead Faculty should conduct an informal candidate readiness assessment. This is not a formal examination; it is a diagnostic to ensure that candidates are prepared to demonstrate competency in the assessed cases. The assessment may be conducted as a group Q&A session and should address:

- Can the candidate state all four SwapState values and identify the terminal states?
- Can the candidate describe the HTLC ClaimProofWindow bounds from memory?
- Can the candidate explain the 3-of-5 BridgeCustodyKey threshold and its governance rationale?
- Can the candidate cite the three LICK levels and their governance context?
- Can the candidate identify all five regulatory anchors and state the primary obligation of each?

A candidate who cannot answer these baseline questions should be advised to undertake additional directed study before the active case assessment. The Lead Faculty may, at their discretion, defer a candidate's active case assessment by one week without Board of Examiners approval. A deferral longer than one week requires Board of Examiners notification.

---

---

## Doctrinal Attestation Obligations for Faculty

Before the first session of each cohort, the Lead Faculty must sign and submit to the Sovereign Auditor a Faculty Pre-Delivery Attestation confirming:

- All sovereign doctrinal constants in this guide have been reviewed and are understood.
- No doctrinal constant has been varied or will be varied in delivery without a ratified ADR.
- The Bond of Honour obligation is acknowledged as continuous and absolute for the duration of the cohort.
- All guest practitioners and Teaching Assistants have signed the Bond of Honour declaration and the signed declarations are on file.
- The credential artefact suite is confirmed to be at the correct ratified version.

The Faculty Pre-Delivery Attestation must be LICK-signed (minimum HMAC-SHA256). The Sovereign Auditor retains the attestation for 7 years.

---

## Amendment Record

| Version | Author | Changes | Date |
|---|---|---|---|
| 1.0 | KoreNet Academy | Initial issue | 2025-01-01 |

---
*Document class: KN-X-DLT-BAS Instructor Guide | Classification: Faculty Restricted | KN-CM-DLT-BAS-X-001*
