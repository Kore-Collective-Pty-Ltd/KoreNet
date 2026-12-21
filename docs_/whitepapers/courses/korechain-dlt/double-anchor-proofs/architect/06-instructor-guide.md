# KoreChain-DLT — Double Anchor & Proofs — Architect (KN-X-DLT-DAP) — Instructor Guide

## 1. Abstract

This guide is the sovereign operational manual for faculty delivering the KoreChain-DLT Double Anchor & Proofs Architect credential (`KN-X-DLT-DAP`). It is restricted to faculty holding the `entitlement:faculty:double-anchor-proofs:x` entitlement. Candidates do not receive this document.

The guide covers: faculty entitlements and obligations, the 18-week delivery calendar with detailed faculty notes, weekly preparation requirements, assessment preparation, rubric calibration, cohort management, escalation paths, and the Bond of Honour obligations that govern faculty conduct.

Faculty are addressed as Lead Faculty, Associate Faculty, or Invigilator depending on their assigned role. All faculty are on Bond throughout all cohort activities. The guide adopts sovereign institutional prose: third-person, formal present tense, British English.

## 2. Faculty Roles and Entitlements

### 2.1 Lead Faculty

The Lead Faculty holds the highest institutional authority within the cohort. Responsibilities:

- Ratification of all candidate-submitted ADRs (within 5 working days of submission).
- Final grade determination for all assessments.
- Escalation authority for Bond infractions (referring to the Board of Examiners where required).
- Approval of cohort-level exceptions (extension requests, medical deferrals).
- Delivery of all Week 1, Week 9, and Week 18 sessions personally.
- Signature on all credential issuance records.

Entitlement required: `entitlement:faculty:double-anchor-proofs:x:lead`.

### 2.2 Associate Faculty

Associate Faculty deliver sessions under the direction of the Lead Faculty. Responsibilities:

- Delivery of assigned weekly sessions (Weeks 2–8 and 10–17).
- Marking of Section A (structured knowledge) and Section C (artefact inspection) in the live examination.
- ADR first-review (handing off to Lead Faculty for ratification).
- Laboratory session supervision (in the invigilator role if no separate invigilator is assigned).

Entitlement required: `entitlement:faculty:double-anchor-proofs:x:associate`.

### 2.3 Invigilator

The Invigilator supervises laboratory sessions and examination sittings. Responsibilities:

- Pre-flight checklist confirmation (signing the candidate's session log).
- Bond compliance monitoring throughout laboratory and examination sessions.
- Evidence archive management: ensuring all submitted artefacts are stored in the ADR Registry.
- Escalation of suspected Bond infractions to Lead Faculty within 15 minutes.

Entitlement required: `entitlement:faculty:double-anchor-proofs:x:invigilator`.

### 2.4 Faculty Bond obligations

All faculty are on Bond throughout all cohort activities. Faculty Bond obligations include:

- No disclosure of live examination content to candidates.
- No modification of candidate-submitted artefacts after submission.
- No coaching of candidates on specific answer content during assessments.
- Immediate escalation of any suspected Bond infraction by a candidate or by a fellow faculty member.
- Sovereign doctrine governs faculty conduct in all institutional proceedings.

## 3. Delivery Calendar — Faculty Notes

The programme runs for 18 weeks. Weeks 1–14 are contact weeks; Weeks 15–17 are self-directed revision and preparation; Week 18 is the examination week. The following section provides faculty notes for each week.

---

### Week 1 — Sovereign Foundations

**Delivered by.** Lead Faculty (mandatory).

**Session objectives.** Establish the sovereign doctrinal context; introduce the credential structure; confirm all pre-flight obligations are met; issue candidate handles and LICK key families.

**Preparation requirements.** Lead Faculty must confirm the following before the session:
- All candidate handles provisioned in the sandbox corridor.
- All LICK key families issued and confirmed via the `korecli` entitlement check.
- Cohort manifest version recorded.

**Faculty notes.** Week 1 is the only session in which the Bond of Honour is introduced formally. The Lead Faculty reads the Bond aloud and each candidate acknowledges in writing. This acknowledgement is the foundation of all subsequent assessment activity; a candidate who does not acknowledge the Bond in Week 1 is not permitted to continue in the cohort.

The pre-flight checklist (Section 4 of the Laboratory Runbook) must be completed in this session. The invigilator witnesses and counter-signs each item. Do not proceed to Week 2 if any candidate has not completed the pre-flight.

The session introduces the five sovereign pillars and the five regulatory anchors. Faculty should not attempt to cover all Handbook material in Week 1; the objective is orientation, not comprehension. Deep reading is self-study.

---

### Week 2 — Double Anchor Architecture

**Delivered by.** Lead Faculty or Senior Associate Faculty.

**Session objectives.** Establish deep comprehension of `DoubleAnchorReceipt`, the four topology options, and the SLO architecture.

**Preparation requirements.** Faculty must be able to derive, from first principles, the write-path SLO arithmetic (the interaction between leaf accumulation rate, root commit interval, and the 90-second SLO window). Candidates may challenge any SLO calculation in real time; faculty must respond without consulting notes.

**Faculty notes.** The topology options (A, B, C, D) are the most frequently examined topic in Section A of the live examination. Faculty must cover all four options with distinct failure mode analysis. A common candidate error is to describe Topology D (saga) as identical to Topology C (async queue); faculty must explicitly distinguish the two by their compensating transaction semantics.

A discussion of which topology is "best" should be steered firmly towards: it depends on the corridor requirements. There is no universally correct topology; the correct answer is always justified by the specific constraints.

---

### Week 3 — Merkle Tree Design and Root Commit Architecture

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of SHA-256 domain separation, binary Merkle tree construction, and `RootCommitSchedule` ADR production.

**Preparation requirements.** Faculty should prepare a worked example: given a leaf set of N events, construct the Merkle tree by hand (up to N=8) and produce an `InclusionProof` path for a specified leaf. This worked example is the anchor for the session.

**Faculty notes.** Candidates frequently confuse domain separation with message separation. Domain separation is the byte prefix (0x00 for leaves, 0x01 for interior nodes); message separation is the use of distinct key contexts. These are distinct mechanisms; both are required.

RFC 6962 is introduced in this week. Faculty should reference the specific sections of RFC 6962 that govern `InclusionProof` construction and make clear that the proof path format follows the RFC 6962 specification exactly.

---

### Week 4 — ChainWitness Quorum Design

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of quorum classification, availability zone distribution, and the deferred co-signature protocol.

**Preparation requirements.** Faculty should prepare a failure scenario for each quorum classification (Minimum, Standard, Elevated, Maximum) and be ready to walk through the quorum degradation behaviour on the fly.

**Faculty notes.** The separation-of-duties invariant (validators and chain nodes on separate infrastructure) is frequently under-emphasised by candidates. Faculty must make clear that "separate process on the same host" does not satisfy the invariant; "separate infrastructure" means separate physical or virtual hosts with separate network paths.

The quorum-at-threshold scenario (exactly meeting the minimum threshold) should be explored carefully: is it valid? Yes, it is. But it requires immediate escalation because the failure of one more node drops below quorum. Faculty should use this as a teaching moment about threshold versus buffer.

---

### Week 5 — AnchorCompactor Capacity Planning

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of compactor configuration, scale trigger design, and the capacity planning arithmetic.

**Preparation requirements.** Faculty must be able to calculate the minimum batch size for a given throughput and interval from first principles. Prepare at least three worked examples at different throughput levels.

**Faculty notes.** Candidates frequently confuse the compaction SLO (300 seconds) with the write-path SLO (90 seconds). Faculty must keep these distinct. The compaction SLO is the time from the start of a compaction cycle to the issuance of all `AuditBundleEnvelope` records; the write-path SLO is the time from event submission to `DoubleAnchorReceipt` issuance. They are measured independently.

The `AuditBundleEnvelope` ADR Registry submission deadline (30 minutes after compaction) is a separate deadline from the SLO and should be introduced in this week.

---

### Week 6 — ProofRetentionPolicy and Storage Tier Architecture

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of retention schedule design, storage tier transition, and the `HashChainLedger` partition plan.

**Preparation requirements.** Faculty should review ADR-004 and ADR-005 and be ready to justify both decisions against the sovereign pillars.

**Faculty notes.** The seven-year retention minimum is a hard floor for Basel Committee corridors; it is not advisory. Candidates sometimes conflate the seven-year minimum with a maximum; faculty must clarify: the minimum is seven years, and the corridor configuration may specify longer. The seven-year minimum is the compliance floor; anything shorter is a compliance gap.

The cold archive tier is frequently an afterthought in candidate designs. Faculty should emphasise that cold archive accessibility must be annually tested (not assumed): a cold archive that cannot be retrieved within a defined window is not a functioning archive. This is an ISO/IEC 27037 digital evidence preservation obligation.

---

### Week 7 — HashChainLedger Integrity Architecture

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of chain integrity verification, the integrity check cadence, and the DR procedure for a hash-chain break.

**Preparation requirements.** Faculty should prepare a worked hash-chain break scenario with a specific row sequence and a specific re-derivation procedure, so candidates can follow the `ForensicReplayKit` invocation step by step.

**Faculty notes.** NIST SP 800-107 is the governing standard for SHA-256 use in this context. Faculty must introduce the NIST SP 800-107 section that governs hash function security parameters and make clear that SHA-256 is the mandated function specifically because it satisfies the NIST second pre-image resistance requirement at the prescribed security level.

The `ForensicReplayKit` is introduced formally in this week. Its three mandatory invocation scenarios (disputed proof, hash-chain break, regional DR) must be memorised by candidates; they appear in Section A of the live examination.

---

### Week 8 — Compliance Architecture Framework

**Delivered by.** Lead Faculty or Senior Associate Faculty.

**Session objectives.** Establish mastery of the five-anchor compliance framework, obligation enumeration, and gap analysis methodology.

**Preparation requirements.** Faculty must be able to cite the specific obligation number for each regulatory anchor's primary architecture obligation. See Handbook Section 7 for the full obligation table.

**Faculty notes.** Week 8 is the compliance deep-dive. Faculty should dedicate the entire session to the five regulatory anchors, reviewing each obligation in Handbook Section 7 in detail. Candidates who cannot cite obligations by standard name and section number in the live examination will lose marks on every Section B and Section C question.

The gap analysis methodology (introduced for L-07) should be previewed in this session: five-field format (anchor ID, gap, remedy, evidence artefact, severity). Candidates should practice producing gap entries for hypothetical scenarios.

---

### Week 9 — Mid-Programme Architecture Review

**Delivered by.** Lead Faculty (mandatory).

**Session objectives.** Review the architecture principles from Weeks 1–8 at a synthesis level; candidates present a short (10-minute) architecture overview of their L-01 design and receive panel feedback.

**Preparation requirements.** Lead Faculty schedules 10-minute slots for each candidate; all faculty attend and participate in the feedback panel.

**Faculty notes.** Week 9 is the formative assessment point. No marks are awarded, but the panel feedback is the most important signal the candidate receives before the examination. Faculty must be specific in their feedback: generic comments ("good design, needs more detail") are not useful. Point to specific Handbook sections, specific missing ADR fields, or specific compliance gaps.

---

### Week 10 — Disaster Recovery Architecture

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of the five DR principles, RPO/RTO declaration, and the DR execution procedure.

**Faculty notes.** The distinction between RPO and RTO is critical and frequently confused in examinations. RPO is the data loss tolerance (expressed as a time window of unrecoverable data); RTO is the recovery time tolerance (expressed as the time from failure detection to service restoration). Faculty must reinforce this distinction with concrete examples.

---

### Week 11 — Cross-Module Integration Patterns

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of the three-module integration architecture and the six integration checks from the Laboratory Runbook (L-09).

**Faculty notes.** The separation-of-duties invariant recurs in this week in the context of the integration architecture. Faculty should use the L-09 integration checks as a checklist structure for this session.

---

### Week 12 — ProofPortal and AuditBundleEnvelope Architecture

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of the `ProofPortal` three query types, the pre-materialised proof cache, and the `AuditBundleEnvelope` publication process.

**Faculty notes.** The audit-tier `ProofPortal` design (from Section B, Q3 of the mock exam) should be introduced as a design pattern in this week. Candidates should understand why read-path decoupling is critical for availability SLO maintenance during high-contention audit windows.

---

### Week 13 — ProofRevocation and WitnessLedger Architecture

**Delivered by.** Associate Faculty.

**Session objectives.** Establish mastery of `ProofRevocation` semantics, the `WitnessLedger` append-only invariant, and the two revocation conditions.

**Faculty notes.** The append-only invariant is one of the most important architectural properties of the `WitnessLedger`. Faculty must make absolutely clear that revocation appends a record; it does not modify or delete the original. Any design that modifies the original receipt or envelope on revocation is architecturally incorrect.

---

### Week 14 — Architecture Decision Record Mastery

**Delivered by.** Lead Faculty or Senior Associate Faculty.

**Session objectives.** Establish mastery of ADR production at ratification quality; candidates produce and peer-review one complete ADR.

**Faculty notes.** Week 14 is the final contact week before self-study. The ADR mastery session should be run as a workshop: candidates produce an ADR in real time, exchange with a peer, and receive written feedback from the peer. Faculty circulate and provide formative feedback. This week directly prepares for L-10 and for Section B of the live examination.

---

### Weeks 15–17 — Self-Directed Study

**Faculty obligations.** No scheduled sessions. Faculty hold office hours (minimum 2 hours per week) for candidate questions. Office hours must be on Bond; no assessment content is disclosed.

---

### Week 18 — Examination Week

**Delivered by.** Lead Faculty and Invigilator.

**Day 1 (Laboratory Advanced Exercises).** Candidates complete the best two of three advanced exercises (AL-01, AL-02, AL-03). The invigilator confirms the pre-flight checklist and supervises the session. Lead Faculty is available for Bond escalation but does not provide academic support.

**Day 2 (Live Examination).** Candidates sit the 4-hour 30-minute live examination. The invigilator supervises. Lead Faculty confirms the examination content is sealed before distribution. Post-examination: Lead Faculty and Associate Faculty mark the examination within 5 working days.

**Day 3 (Viva for Borderline Cases).** Candidates within 5 marks of the pass threshold or the distinction threshold are called for a 20-minute viva before the Board of Examiners. The Lead Faculty chairs the viva.

---

## 4. Assessment Preparation

### 4.1 Marking preparation

Before the live examination, all faculty must complete a calibration exercise: each faculty member marks the same set of three mock Section B responses (provided by the Lead Faculty from the previous cohort's anonymised submissions) and compares marks. If two faculty members' marks for the same response differ by more than 10%, the Lead Faculty arbitrates and records the correct interpretation in the marking notes.

### 4.2 Common marking errors

- **Section A**: awarding full marks for correct values without the required standard citation. Only award full marks if the regulatory anchor or Handbook section is correctly cited.
- **Section B**: awarding full marks for a technically correct design that uses assertion rather than architecture. A correct design must be justified; an unjustified design receives 60% of the available marks at most.
- **Section C**: accepting a generic remedy ("improve the retention policy") as a pass criterion. The remedy must name the specific architectural change (e.g., "update `retention_years` to 7 in the `ProofRetentionPolicy` configuration for all Basel-classified event types").
- **Section D**: penalising correct formal prose that is also technically correct, on stylistic grounds. Section D marks are awarded for technical depth, regulatory reference accuracy, and architectural coherence, not for stylistic preferences.

## 5. Rubric Calibration

The following calibration standards apply to all marked assessments.

**Distinction (86.2% and above):** The candidate demonstrates synthesis, not just recall. Answers reference sovereign pillars and regulatory anchors in combination with the specific scenario constraints. Design decisions are justified with explicit trade-off reasoning. All ADRs are ratifiable without revision. The candidate anticipates Board objections and addresses them proactively.

**Pass (69.2% to 86.1%):** The candidate demonstrates accurate knowledge and correct application of the sovereign architecture. Design decisions are justified. Regulatory anchors are cited by name. ADRs follow the canonical format. Some trade-off reasoning may be absent or superficial.

**Borderline Pass (64% to 69.1%):** The candidate demonstrates accurate knowledge but applies it inconsistently. Some design decisions are justified, others are not. Regulatory anchor citations may be incomplete. Viva required.

**Fail (below 64%):** The candidate demonstrates significant knowledge gaps or makes systematic architectural errors. Any response that proposes a design that violates a sovereign invariant (e.g., unsigned receipts, co-located validator and chain, quorum below regulatory minimum) is awarded zero for that question.

## 6. Escalation Paths

### 6.1 Bond infraction by a candidate

1. Invigilator observes and records the infraction in the session log with timestamp.
2. Invigilator escalates to Lead Faculty within 15 minutes.
3. Lead Faculty assesses the infraction against the Bond of Honour.
4. If substantiated: the candidate is removed from the session; the Board of Examiners is notified within 24 hours; the cohort record is updated.
5. If unsubstantiated: the record of the escalation is retained; no action is taken against the candidate.

### 6.2 Bond infraction by a faculty member

1. The observing faculty member records the infraction in writing and submits to the Lead Faculty or, if the Lead Faculty is the subject, directly to the Board of Examiners.
2. The Board of Examiners investigates within 5 working days.
3. Faculty entitlements may be suspended pending investigation.

### 6.3 Cohort-wide technical failure

A cohort-wide technical failure (sandbox corridor unavailable, ADR Registry unavailable) during a laboratory session or examination:

1. Invigilator records the failure time and opens a Sentinel case.
2. Lead Faculty declares a session pause and records the pause time.
3. The session resumes when the failure is resolved, with the paused time added to the session budget.
4. If the failure cannot be resolved within 90 minutes, the session is rescheduled. Rescheduled sessions are held within 5 working days.

### 6.4 Grade dispute

A candidate who wishes to dispute their grade must submit a written dispute to the Lead Faculty within 10 working days of grade publication. The dispute must identify the specific question(s) disputed, the marking criterion at issue, and the candidate's proposed alternative mark with justification. The Lead Faculty reviews and responds within 10 working days. If unresolved, the dispute escalates to the Board of Examiners.

## 7. Credential Issuance

The credential `KN-X-DLT-DAP` is issued to candidates who achieve the pass mark (225/325) across all assessment components. The Lead Faculty signs the issuance record. The credential is valid for 24 months from the date of issuance. Renewal requires either a reassessment or a continuing education attestation approved by the Lead Faculty.

The credential identifier is `KN-CM-DLT-DAP-X-001`. The credential is recorded in the KoreNet sovereign credential registry with the candidate's LICK-signed identity hash, the cohort identifier, the issuance date, and the expiry date.

Distinction credentials carry the notation `KN-X-DLT-DAP-DIST` and are issued to candidates achieving 280/325 or above.

---

## 8. Assessment Marking Guide

### 8.1 Section A marking notes

Section A comprises twenty structured knowledge questions at five marks each. Marks are awarded according to the following schedule:

| Mark | Criterion |
|---|---|
| 5 | Answer is accurate, specific, and references the Handbook section or ADR that governs the point. |
| 4 | Answer is accurate and specific but does not reference a Handbook section or ADR. |
| 3 | Answer is accurate but generic; no evidence of Handbook engagement. |
| 2 | Answer is partially correct; one or more significant errors. |
| 1 | Answer is largely incorrect but demonstrates some understanding of the domain. |
| 0 | Answer is absent, wholly incorrect, or is a Bond infraction. |

Common marking pitfalls:

1. Do not award full marks for answers that state the correct value without the correct unit or the correct standard reference. For example, an answer to A-02 that states "90 seconds" without attributing it to the write-path SLO is awarded three marks, not five.

2. Do not penalise answers that use alternative acceptable terminology (for example, "chain-side anchor" in place of `KoreChain anchor`) provided the meaning is unambiguous.

3. Do penalise answers that confuse InclusionProof with ExclusionProof; these are distinct concepts with distinct regulatory use cases. A transposition is a marking failure for the specific question but does not attract additional penalty.

### 8.2 Section B marking notes

Section B comprises three system-design scenarios at twenty-five marks each. Each scenario is marked against a four-point rubric:

| Rubric Point | Mark Range | Criterion |
|---|---|---|
| Topology selection and justification | 0–7 | Correct topology named; selection criterion applied correctly to the scenario; justification in formal prose |
| Quorum configuration and zone distribution | 0–7 | Correct quorum class named; zone distribution specified; degraded quorum scenario addressed |
| Capacity plan and SLO compliance | 0–6 | Batch size and interval arithmetically valid; scale triggers specified; SLO compliance confirmed |
| Regulatory compliance and ADR obligations | 0–5 | Minimum four regulatory anchors referenced; relevant ADR obligations identified |

Marking notes for Section B:

1. Candidates who address only three of the four rubric points receive a maximum of 20 marks (the sum of the three highest rubric points). Partial credit within a rubric point is awarded at the faculty's discretion.

2. Candidates who present a correct design using bullet points rather than formal prose are penalised two marks per scenario for failure to follow the format instruction.

3. Candidates who select an incorrect topology but produce a coherent and internally consistent design around that topology may receive partial marks for the capacity and compliance rubric points, at faculty discretion.

### 8.3 Section C marking notes

Section C comprises three artefact inspection questions at twenty marks each. Each question is marked against the number of correctly identified and correctly described issues:

| Issues Identified and Described | Marks Awarded |
|---|---|
| All issues, correctly described | 20 |
| All issues identified, one description incorrect | 17 |
| All issues identified, two descriptions incorrect | 14 |
| One issue missed, remaining correctly described | 15 |
| Two issues missed, remaining correctly described | 10 |
| Three or more issues missed | Proportional; minimum 0 |

For each identified issue, the candidate must state: the issue description, the rule or standard violated, and the required correction. An issue that is named without a correction is awarded half marks for that issue.

### 8.4 Section D marking notes

Section D comprises one extended design essay at thirty marks. The essay is marked against five criteria:

| Criterion | Mark Range | Criterion Description |
|---|---|---|
| Depth of architectural reasoning | 0–8 | Designs are co-dependent, not independently specified; constraints interact; trade-offs articulated |
| Regulatory anchor coverage | 0–6 | Minimum four of five anchors correctly referenced; obligations named |
| Formal prose quality | 0–6 | Continuous formal prose; no bullet substitutions; British English; third person |
| DR architecture correctness | 0–5 | RTO declared and calculated; replay sequence stated; post-recovery verification included |
| ADR corpus identification | 0–5 | At least three relevant ADRs named; design decisions traced to ADRs |

The minimum word count for a passing Section D essay is 800 words. Essays below 800 words are awarded a maximum of 20 marks regardless of content quality.

---

## 9. Faculty Calibration Notes

### 9.1 Viva calibration

The live examination includes a ten-minute viva conducted by the Lead Faculty after the written examination. The viva is not a re-examination; it is a calibration instrument used to confirm that the written answers reflect genuine understanding rather than rote reproduction. The viva does not add marks but may reduce marks if the Lead Faculty determines that a written answer cannot be defended by the candidate.

Viva questions are drawn from the candidate's own written answers. The Lead Faculty selects three answers from the Section B and Section D responses and asks the candidate to clarify or extend a specific claim. A candidate who cannot extend their own written answer is considered to have reproduced without comprehension; the relevant section mark is reduced by up to 30%.

### 9.2 Cohort benchmarking

After marking, the Lead Faculty runs the cohort benchmark report by executing the following command:

```powershell
$cohort = "KN-X-DLT-DAP-2026-C01"
python .venv/Scripts/python.exe docs/whitepapers/build/courses/report_cohort.py --cohort $cohort
```

The report outputs: mean score, standard deviation, pass rate, distinction rate, and the three most commonly missed Section A questions. If the pass rate is below 70%, the Lead Faculty reviews the marking for systematic bias before results are confirmed. If the distinction rate is above 40%, the Lead Faculty reviews the Section D marking for grade inflation.

### 9.3 Post-cohort review obligations

| Obligation | Responsible Party | Deadline |
|---|---|---|
| Cohort benchmark report filed in ADR Registry | Lead Faculty | Within 3 working days of marking completion |
| Section A common errors documented for next cohort | Associate Faculty | Within 5 working days |
| Candidate feedback letters issued | Lead Faculty | Within 10 working days |
| Credential issuance records signed and filed | Lead Faculty | On cohort pass list confirmation |
| Faculty Bond compliance review | Lead Faculty | Annual; after each cohort |

*End of Instructor Guide.*
