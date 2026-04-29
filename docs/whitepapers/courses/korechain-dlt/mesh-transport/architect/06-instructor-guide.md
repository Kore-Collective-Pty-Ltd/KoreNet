# KoreChain-DLT Mesh & Transport Architect â€” Instructor Guide

**Credential:** `KN-X-DLT-MT`  
**Reference:** `KN-CM-DLT-MT-X-001`  
**Document class:** Instructor Guide (Faculty Restricted)  

---

## Preamble

This instructor guide is restricted to authorised faculty members of the `KN-X-DLT-MT` credential programme. It must not be distributed to candidates. It provides the 10-week teaching calendar, faculty notes for each week, assessment preparation guidance, rubric calibration standards, and escalation paths for candidate performance concerns.

Faculty members are expected to have held the `KN-X-DLT-MT` credential for at least 12 months before delivering this programme. Faculty who identify gaps in their own understanding of the programme content are obligated to consult with the Lead Faculty before the relevant session.

---

## Part 1: 10-Week Teaching Calendar

### Week 1 â€” Sovereign Architecture Foundations

**Session type:** Lecture + discussion (3 hours)  
**Assigned reading:** 02-handbook.md Sections 1â€“3; 01-syllabus.md  
**Lab preparation:** Verify sandbox corridor connectivity; confirm all candidates have valid LICK keys  

**Topics covered:**

- The seven Sovereign Pillars and their relationship to corridor design.
- The role of LICK signing in sovereign evidence chains.
- KoreChain anchoring mechanics and the evidence SLO.
- Introduction to `KoreMesh`, `KoreChain.Validators (transport)`, and `KoreBridge (mesh transport)`.
- Bond of Honour obligations at the Architect tier.

**Faculty notes.** Week 1 establishes the sovereign doctrine foundations that underpin all subsequent technical content. Faculty should spend at least 45 minutes on the Bond of Honour discussion, as candidates often underestimate the weight of the Architect tier obligations relative to Operator tier. Common misconception: candidates sometimes conflate the 90-second write SLO with the 300-second compaction SLO. Clarify early that these are separate windows for separate event classes. Faculty should draw a clear distinction between evidence records (LICK-signed, written to the evidence store) and KoreChain anchors (on-chain proofs of existence); candidates often conflate the two, thinking that a LICK signature is itself the anchor. Emphasise that the KoreChain anchor is the sovereign proof; the LICK signature is the integrity mechanism for the evidence record itself. The design principle to reinforce is that no component of the evidence chain can be substituted â€” both LICK signing and KoreChain anchoring are mandatory; neither alone is sufficient.

**Assessment alignment.** Q-A-06, Q-A-08, and Q-D-01 in the mock exam directly test Week 1 content.

---

### Week 2 â€” PeerGraph, Gossip Protocol, and Peer Scoring

**Session type:** Lecture + lab preparation (3 hours)  
**Assigned reading:** 02-handbook.md Sections 4â€“5; case scenarios C-01, C-03  
**Lab exercises:** L-01, L-02  

**Topics covered:**

- `PeerGraph` structure, Merkle root construction, and consistency verification.
- `GossipProtocol` rate parameters: fanout, TTL, anti-amplification.
- `PeerScoreRubric` dimensions and composite score calculation.
- `EvictionPolicy` design and ADR-MT-003 parameters.

**Faculty notes.** Week 2 introduces the core mesh dynamics. The `PeerGraph` Merkle root explanation often confuses candidates who are unfamiliar with Merkle tree construction. Faculty should use a worked example with a small peer set (4â€“5 peers) to illustrate how a single record change propagates to the root. The anti-amplification filter discussion should include a concrete calculation: with fanout of 6 and 8 peers, a single source can generate 6^8 theoretical messages in 8 hops â€” this is why the filter is mandatory. Candidates should leave Week 2 able to explain why a composite score that looks healthy on two dimensions can still be below the eviction threshold if the honesty score is very low; the honesty dimension receives a non-linear penalty for scores below 0.50. This non-linearity is not documented in the public ADR-MT-003; faculty must provide it from the private ADR supplement. The most common candidate error in lab exercises L-01 and L-02 is failing to capture the `evidence_id` from the command response. Remind candidates before the lab to capture the full JSON response from every command.

**Assessment alignment.** Q-A-03, Q-A-04, Q-A-05, Q-A-14, Scenario B-02, Artefact C-01, and Cases C-01, C-03, C-06 test Week 2 content.

---

### Week 3 â€” mTLS, Trust Anchors, and Session Resumption

**Session type:** Lecture + lab preparation (3 hours)  
**Assigned reading:** 02-handbook.md Sections 6 and 14; 05-case-scenarios.md C-04, C-11, C-17  
**Lab exercises:** L-03, L-04  

**Topics covered:**

- TLS 1.3 (RFC 8446) requirements for sovereign corridors.
- Trust anchor hierarchy: Root CA, Intermediate CA, leaf certificates.
- `MTLSHandshake` component and cipher suite requirements.
- `SessionResumptionCache`: purpose, TTL, and security constraints.
- Certificate lifecycle management: issuance, renewal, revocation.

**Faculty notes.** The cipher suite requirement (`TLS_AES_256_GCM_SHA384`) must be stated explicitly and candidates must be able to recall it in the examination without reference materials. Faculty should spend time on the distinction between TLS 1.2 (RFC 5246) and TLS 1.3 (RFC 8446) â€” both are cited in regulatory anchors but TLS 1.2 is not permitted for new corridor deployments; it is mentioned in RFC 5246 only as a historical context reference. The `SessionResumptionCache` security constraint is often overlooked: cache entries for revoked certificates must be invalidated immediately upon CRL update, not at cache TTL expiry. This is a common failure mode in lab exercise L-04. Faculty should confirm that candidates understand the dual-anchor acceptance ceremony before Week 4; it is a prerequisite for the trust anchor rotation exercises in Week 7.

**Assessment alignment.** Q-A-01, Q-A-04, Q-A-18, Artefact C-01 (certificate expiry), and Cases C-04, C-11, C-17 test Week 3 content.

---

### Week 4 â€” NAT Traversal, Edge Ingress, and CorridorSdn

**Session type:** Lecture + lab preparation (3 hours)  
**Assigned reading:** 02-handbook.md Sections 7 and 9; 05-case-scenarios.md C-02, C-05, C-10  
**Lab exercises:** L-05, L-06  

**Topics covered:**

- `NATTraversalKit`: STUN address discovery and TURN relay.
- `CorridorSdn`: flow table management and fail-closed behaviour.
- Sovereign edge ingress design and `IngressThrottle`.
- Evidence lifecycle instrumentation (the full L-06 procedure).

**Faculty notes.** The `CorridorSdn` fail-closed behaviour is the most important design principle in Week 4 and is frequently misunderstood. Fail-closed means that when the controller is unreachable, the `KoreBridge` nodes honour the last known flow table and reject new connections that cannot be verified. This is the correct sovereign security behaviour: an open-fail model (accepting all connections when the controller is unreachable) would allow unauthorised participants to join the corridor during a control-plane failure. Candidates who propose open-fail as an availability improvement should be challenged directly: sovereign evidence integrity requires that the corridor knows who is in it at all times. The L-06 evidence lifecycle timing exercise often reveals that candidates have not read the capacity planning worksheet (Section 15 of the handbook). Faculty should require candidates to complete the handbook reading before the Week 4 lab. Case C-05 (failing RouteTable update) is a good vehicle for discussing the difference between a controller that is unreachable (fail-closed triggers) and a controller that is reachable but returning empty responses (a different failure mode that requires diagnosis before fail-closed).

**Assessment alignment.** Q-A-07, Q-A-09, Scenario B-01 (DR design), and Cases C-02, C-05, C-10 test Week 4 content.

---

### Week 5 â€” DDoS Posture, IngressThrottle, and KorePulse

**Session type:** Lecture + lab preparation (3 hours)  
**Assigned reading:** 02-handbook.md Sections 8 and 13; 05-case-scenarios.md C-07  
**Lab exercises:** L-07  

**Topics covered:**

- `DDoSShield` proof-of-work challenge mechanism.
- `IngressThrottle` design and `KorePulse` signal integration.
- DDoS threat modelling using ISO/IEC 27033 framework.
- Alert definitions for Pillar 6.

**Faculty notes.** The DDoS threat modelling exercise in L-07 is the most open-ended exercise in the programme and often produces the widest range of candidate responses. Faculty should provide a worked example of a DDoS threat model structure (threat actor, attack surface, mitigation controls, residual risk) before the lab, using a non-corridor example to avoid anchoring candidates on a specific approach. The KorePulse integration discussion must include the concept of signal failure: a KorePulse signal that does not arrive is an operational failure that must be detected and escalated (Case C-07 is built around exactly this scenario). The mandatory alert definitions in Section 13 of the handbook should be reviewed with candidates; many candidates underestimate the number of mandatory alerts and design monitoring configurations with gaps. Faculty should emphasise that every alert in the mandatory table must be configured â€” it is not optional. The `ddos_challenge_spike` alert (10x baseline over 60 seconds) is a designed-in threshold; candidates should understand why 10x is the threshold and what the rationale is (below 10x is attributable to normal load variation; above 10x indicates a qualitative change in traffic pattern).

**Assessment alignment.** Q-A-16, Artefact C-02 (gossip statistics), and Case C-07 test Week 5 content.

---

### Week 6 â€” Transport Observability, Forensics, and Evidence Anchoring

**Session type:** Lecture + lab preparation (3 hours)  
**Assigned reading:** 02-handbook.md Sections 10 and 13; 05-case-scenarios.md C-08, C-09  
**Lab exercises:** L-08, L-09, L-10  

**Topics covered:**

- `MeshTelemetry`: mandatory metrics and retention policy.
- `MeshForensicsKit`: trace replay and evidence bundle production.
- `TransportAttestation`: content, frequency, and anchoring.
- Correlation of telemetry with KoreChain anchors.
- Evidence bundle production for sovereign auditors.

**Faculty notes.** Week 6 is the most evidence-intensive week of the programme and candidates should arrive having completed labs L-01 through L-07. Faculty should not proceed with Week 6 labs for candidates who have not completed the earlier exercises, as L-08 through L-10 build directly on skills from L-01 to L-06. The L-10 evidence bundle exercise is the closest analogue to what a real sovereign audit would require. Faculty should simulate a sovereign auditor challenge during the review of L-10 deliverables: ask candidates to explain the provenance of each evidence record and verify each `anchor_tx_id` on the spot. This live verification exercise is more effective than written feedback at reinforcing the importance of evidence integrity. Case C-09 (auditor evidence demand with partial data loss) is scheduled for Week 6 because candidates have now seen the full evidence pipeline and can appreciate the consequences of trace store loss. Faculty should use this case to reinforce the principle that KoreChain-anchored records survive trace store loss, but the loss of forensic trace context is still a sovereign evidence failure.

**Assessment alignment.** Q-A-12, Q-A-13, Q-A-17, Artefact C-03, Scenario B-03, Q-D-01, and Cases C-09, C-13 test Week 6 content.

---

### Week 7 â€” Capacity Planning and Architecture Design

**Session type:** Workshop (4 hours)  
**Assigned reading:** 02-handbook.md Sections 4 through 10 and 15; Advanced exercise A-01  
**Lab exercises:** A-01 (commenced)  

**Topics covered:**

- Capacity planning formulas: KoreMesh node sizing, evidence pipeline latency budget.
- ADR-MT-001, ADR-MT-002, ADR-MT-003: decision records and their design implications.
- Topology selection: full mesh, hub-spoke, zone-sharded, hierarchical, hybrid.
- SLO compliance analysis for a given capacity model.

**Faculty notes.** Week 7 is a 4-hour workshop format rather than the standard 3-hour session because capacity planning requires extended structured work time. Faculty should provide the capacity planning worksheet template (Section 15 of the handbook) at the start of the workshop and walk through a worked example before candidates attempt A-01. The most common candidate error in A-01 is using sandbox performance parameters (relaxed SLOs, higher anchor latency) instead of production parameters. Faculty should explicitly warn candidates about this before the exercise. The ADR discussion should emphasise that ADRs are not post-hoc rationalisation documents; they must be written before the design decision is finalised, and must include rejected alternatives with their disqualification rationale. Candidates who produce ADRs that only describe the chosen option and omit rejected alternatives should be marked down.

**Assessment alignment.** Scenario B-01, Advanced exercise A-01, Q-A-15 test Week 7 content.

---

### Week 8 â€” Trust Anchor Management and DR Design

**Session type:** Workshop (4 hours)  
**Assigned reading:** 02-handbook.md Sections 14 and 16; Advanced exercise A-02  
**Lab exercises:** A-02 (commenced)  

**Topics covered:**

- Trust anchor hierarchy: Root CA, Intermediate CA, leaf certificates.
- Trust anchor rotation ceremony: procedure, evidence obligations, rollback.
- DR design: zone failure, region failure, corridor failover.
- Post-incident review obligations.

**Faculty notes.** The trust anchor rotation ceremony is one of the highest-stakes operations a `KN-X-DLT-MT` holder will perform in production, and Week 8 treats it with the gravity it deserves. Faculty should use a real-time simulation of the ceremony (using the sandbox corridor) rather than a purely theoretical discussion. The rollback procedure is equally important as the forward procedure; candidates often practise the forward procedure and neglect the rollback. Faculty should explicitly ask: "At which step in the ceremony can you no longer roll back, and what do you do if a failure occurs at that point?" The answer (after CRL publication revokes the old intermediate CA, rollback requires a new emergency rotation) is the insight that drives candidates to design thorough pre-ceremony testing procedures. For the DR design component, faculty should reinforce that DR is not just about recovery time â€” it is about evidence continuity during recovery. A DR procedure that restores the corridor but produces an evidence gap is not sovereign-compliant.

**Assessment alignment.** Scenario B-02 (eviction), Q-A-18 (dual-anchor ceremony), Advanced exercise A-02 test Week 8 content.

---

### Week 9 â€” Examination Preparation and Mock Assessment

**Session type:** Structured preparation session + mock examination (5 hours)  
**Assigned reading:** Full review of 02-handbook.md; 04-mock-exam.md  
**Assessment:** Mock examination (completed under examination conditions)  

**Topics covered:**

- Mock examination under examination conditions (4 hours).
- Group debrief on Section A question technique (30 minutes).
- Individual feedback on Section D essay draft (30 minutes).

**Faculty notes.** Week 9 is the mock examination week. The mock examination must be administered under closed-book conditions exactly replicating the actual examination environment. Faculty must enforce the time limit (4 hours) without exception; candidates who have not finished at the end of 4 hours submit whatever they have. The debrief after the mock examination is critical: faculty should focus on Section A answers where candidates cited irrelevant regulatory anchors, missed the correct RFC, or used informal language. Candidates who use first-person voice in their mock examination answers must be counselled to adopt the required formal third-person style before the real examination. The Section D essay debrief should be conducted individually (not in a group setting) to prevent candidates from receiving a model answer that they can memorise for the real examination.

**Assessment alignment.** All sections of the real examination.

---

### Week 10 â€” Advanced Scenarios, Incident Response, and Final Preparation

**Session type:** Facilitated case workshop + Q&A (3 hours)  
**Assigned reading:** 05-case-scenarios.md C-07 through C-10; 02-handbook.md Section 16; Advanced exercise A-03  
**Lab exercises:** A-03  

**Topics covered:**

- Advanced incident response scenarios (C-07, C-09, C-10).
- Advanced exercise A-03 completion and review.
- Final Q&A and examination logistics briefing.

**Faculty notes.** Week 10 is the final session before the formal examination. Faculty should use the facilitated case workshop to surface any remaining conceptual gaps before the examination. The most common gaps identified in prior cohorts at this stage are: (a) candidates who confuse the `IngressThrottle` levels with the DDoS challenge difficulty parameters; (b) candidates who are unable to recall the mandatory alert definitions without reference materials; and (c) candidates who underestimate the evidence obligations during an incident response. For A-03 (gossip storm incident response), faculty should specifically probe whether candidates have designed the incident response to maintain evidence integrity throughout â€” not just to resolve the operational issue. The examination logistics briefing must confirm: examination date, time, and location; closed-book conditions; permitted materials (none); marking turnaround (5 business days); and appeals process.

**Assessment alignment.** Scenario B-03, Advanced exercise A-03, Cases C-07, C-09, C-10 test Week 10 content.

---

## Part 2: Assessment Preparation

### Assessment schedule

| Assessment component | Week | Marks | Weight |
|---|---:|---:|---:|
| Laboratory exercises L-01 â€” L-10 | Weeks 2â€“6 | 100 | 40% |
| Advanced exercises A-01 â€” A-03 | Weeks 7â€“10 | 75 | 30% |
| Formal examination | Week 11 | 200 | 30% (normalised) |
| **Total** | | **375** | **100%** |

Note: The formal examination carries 200 raw marks, normalised to 30% of the total assessment weight. The normalisation formula is: `exam_contribution = (raw_exam_score / 200) * 30`.

### Pass threshold

Candidates must achieve an overall weighted score of 70% to pass the programme and receive the `KN-X-DLT-MT` credential. In addition, candidates must achieve a score of at least 60% in the formal examination independently of the laboratory score. A candidate who achieves 90% in the laboratory but only 55% in the formal examination fails the programme.

---

## Part 3: Rubric Calibration

### Calibration principles

All faculty members must apply the rubric consistently. Before each marking period, Lead Faculty convenes a calibration session where faculty mark the same sample answer and compare scores. Any faculty member whose mark diverges by more than 10 percentage points from the median on three or more questions is required to recalibrate before marking their cohort's scripts.

### Common marking errors

The following marking errors have been identified in prior cohorts and faculty must actively guard against them.

**Rewarding effort over accuracy.** A candidate who writes 800 words but cites the wrong RFC or the wrong ADR should not receive higher marks than a candidate who writes 400 words and cites correctly. The rubric rewards accuracy; length is only a threshold condition.

**Penalising unconventional structure.** Candidates may structure their answers in any order provided all required elements are present. Faculty must not penalise a candidate for covering elements in a different sequence from the model answer.

**Over-rewarding command execution.** In laboratory exercises, the command execution dimension is only 25% of the total marks. Faculty who focus exclusively on whether the commands are correct risk under-rewarding the written analysis.

**Ignoring evidence SLO citations.** Answers that propose architectural actions without citing the evidence SLO obligations should be marked down under the "Evidence obligation design" dimension, even if the operational recommendation is otherwise correct.

### Distinction boundary guidance

The distinction boundary is â‰¥ 85% overall with no individual exercise below 70%. Faculty should apply the following guidance when a candidate's score is between 83% and 87%:

- If the boundary uncertainty is in the formal examination, re-read the Section D essay with the question "Would a sovereign auditor find this explanation sufficient?" If yes, award the distinction; if not, place the candidate at Pass.
- If the boundary uncertainty is in the laboratory, verify all cited `anchor_tx_id` values. If any are invalid, the evidence integrity dimension is scored at 0, which typically moves the candidate below distinction.

---

## Part 4: Escalation Paths

### Academic misconduct

If faculty have reasonable grounds to believe that a candidate has submitted work that is not their own (including AI-generated content submitted without attribution, copied lab outputs, or fabricated `anchor_tx_id` values), the following steps apply:

1. Preserve the suspected work without marking it.
2. Notify the Lead Faculty immediately.
3. Do not discuss the suspicion with the candidate.
4. The Lead Faculty convenes a panel review within 5 business days.
5. If the panel finds evidence of misconduct, the candidate is failed and referred to the Kore Nation Credential Board.

### Bond of Honour concerns

If a candidate demonstrates behaviour during the programme that raises a Bond of Honour concern (for example, attempting to access another candidate's sandbox environment, submitting fabricated evidence records, or making false statements to faculty), the concern must be escalated to the Lead Faculty within 24 hours. Bond of Honour violations are not handled through the academic misconduct procedure; they are referred directly to the Corridor Chamber.

### Performance concerns

If a candidate's performance in the first six weeks indicates that they are unlikely to reach the pass threshold, faculty must schedule a structured support conversation by Week 7. The conversation must be documented. If the candidate elects not to engage with the support process, that decision must also be documented. Candidates who withdraw from the programme in Weeks 8â€“10 after a support conversation has been offered may be eligible for a deferred examination; candidates who withdraw after the formal examination without compelling justification are not eligible for a deferred examination.

### Faculty self-escalation

A faculty member who identifies that they cannot objectively assess a candidate's work (due to a personal relationship, a prior professional conflict, or any other conflict of interest) must self-escalate to the Lead Faculty immediately. The Lead Faculty will arrange for an alternative faculty member to mark the affected work.

---

*End of KoreChain-DLT Mesh & Transport Architect Instructor Guide (`KN-CM-DLT-MT-X-001`) â€” Faculty Restricted.*


---

## Part 5: Supplementary Teaching Resources

### The Non-Linear Honesty Penalty â€” Worked Example for Faculty

Faculty must be able to explain the non-linear honesty penalty formula fluently because it appears in Q-A-03 and is not fully documented in the public handbook. The formula used in the mock exam answer guidance is:

**Standard weighted score:** S = (w_h * h) + (w_r * r) + (w_a * a)

Where: h = honesty score, r = reliability score, a = availability score, w_h = 0.40, w_r = 0.35, w_a = 0.25.

**Non-linear penalty when h < 0.50:** The honesty deficit (1 - h) receives a doubled effective contribution to the penalty, calculated as:

Penalty = (w_h * 2) * (1 - h) - (w_h * (1 - h))
        = w_h * (1 - h)

This effectively doubles the weight applied to the honesty shortfall. The penalised composite score is:

P = S - w_h * (1 - h)

For the mock exam example: h = 0.40, r = 0.85, a = 0.80.
S = 0.16 + 0.2975 + 0.20 = 0.6575
Penalty = 0.40 * (1 - 0.40) = 0.40 * 0.60 = 0.24
P = 0.6575 - 0.24 = 0.4175

Note: the mock exam model answer guidance uses a slightly different penalty formulation to challenge candidates to reason through the formula rather than memorise it. Faculty should accept any answer that correctly identifies a composite score below 0.40.

---

### Frequently Asked Questions from Candidates

**Q: Is the 90-second evidence write SLO a hard limit or a target?**

A: It is a hard SLO for sovereign evidence integrity. Exceeding it for any record is a reportable event. The 300-second compaction SLO is also hard. Both are defined in the corridor Service Level Agreement and referenced in the Bond of Honour obligations at the Architect tier.

**Q: Can the KoreChain anchor be used as a substitute for the LICK signature if the LICK signing cluster fails?**

A: No. The LICK signature and the KoreChain anchor serve different purposes. The LICK signature provides integrity assurance for the evidence record itself (it detects tampering). The KoreChain anchor provides proof of existence (it records that the record existed at a point in time). Neither can substitute for the other. If the LICK signing cluster fails, evidence records must queue; they must not be written unsigned and then anchored.

**Q: Can a peer's eviction be reversed if it was performed in error?**

A: Yes, under specific conditions. If an erroneous eviction is identified before the `EvictionPolicy` ban entry is written (i.e., before the `eviction_count` threshold is reached), the eviction can be reversed by readmitting the peer through the standard join procedure. If the ban entry has been written, readmission requires a formal Corridor Chamber review. In all cases, the evidence records for the erroneous eviction and the subsequent correction must be produced and anchored.

**Q: What is the difference between a sovereign evidence failure and a Bond of Honour violation?**

A: A sovereign evidence failure is a technical non-compliance with the evidence SLO, integrity requirements, or anchoring requirements. A Bond of Honour violation occurs when a `KN-X-DLT-MT` holder takes an action (or fails to take an action) that breaches the professional obligations of the credential, which may or may not coincide with a technical failure. For example, performing an undocumented configuration change that causes an evidence failure is both a sovereign evidence failure and a Bond of Honour violation. An evidence pipeline failure caused by a cloud provider infrastructure event is a sovereign evidence failure but may not be a Bond of Honour violation, provided the holder responded correctly and disclosed as required.

**Q: Is the formal examination really closed-book?**

A: Yes. No reference materials, notes, or digital devices are permitted. Candidates who have not memorised the mandatory alert definitions, cipher suite requirement, eviction threshold, and other key parameters will find the examination extremely challenging. Faculty should communicate this clearly from Week 1.

---

### Assessment Calibration Table

The following table provides the mark allocation for each question type to assist faculty in applying marks consistently.

| Section | Component | Dimension | Max marks |
|---|---|---|---:|
| A | Q-A-01 to Q-A-18 | Factual accuracy | 60% of question marks |
| A | Q-A-01 to Q-A-18 | Regulatory reference citation | 25% of question marks |
| A | Q-A-01 to Q-A-18 | Professional register and clarity | 15% of question marks |
| B | Scenario B-01, B-02 | Architecture completeness | 40% of scenario marks |
| B | Scenario B-01, B-02 | Sovereign evidence design | 35% of scenario marks |
| B | Scenario B-01, B-02 | ADR/Bond of Honour awareness | 25% of scenario marks |
| C | Artefact C-01, C-02, C-03 | Technical analysis accuracy | 50% of artefact marks |
| C | Artefact C-01, C-02, C-03 | Remediation recommendation | 30% of artefact marks |
| C | Artefact C-01, C-02, C-03 | Evidence obligation identification | 20% of artefact marks |
| D | Essay D-01 | Sovereign pillar analysis | 30% of essay marks |
| D | Essay D-01 | Root-cause and ADR reasoning | 30% of essay marks |
| D | Essay D-01 | Bond of Honour obligations | 25% of essay marks |
| D | Essay D-01 | Formal register and structure | 15% of essay marks |

Faculty must apply marks within each dimension and record the dimension breakdown in the marking record. Aggregated marks without dimension breakdown are not accepted.

---

### Guidance on Case Scenario Facilitation

Case scenarios in the programme (05-case-scenarios.md) are designed for facilitated discussion, not just written analysis. The following facilitation guidance applies:

**For Cases C-01 through C-05 (operational failures):** Begin the discussion by asking candidates to identify the most urgent action (the immediate response). Then ask them to identify the sovereign evidence obligation that was triggered. This sequence models the professional decision-making framework: operational response first, then evidence integrity second â€” but never at the expense of evidence integrity.

**For Cases C-08 and C-09 (evidence integrity disputes):** These cases are designed to surface the emotional and professional challenge of disclosing to a sovereign auditor that the evidence is incomplete or compromised. Faculty should simulate the auditor's response to candidate disclosure proposals, pushing back on incomplete disclosures to test candidate resilience and thoroughness.

**For Case C-10 (controller compromise):** This case involves a security breach that also affects evidence integrity. Faculty should explicitly ask candidates to separate the security incident response (which follows the corridor's incident response procedure) from the sovereign evidence integrity obligations (which require disclosure to the Corridor Chamber, not just the security operations team). These are parallel obligations that must both be satisfied.

---

### Prior Cohort Performance Analysis

The following patterns have been identified in prior cohort assessments and inform faculty focus areas:

**Strongest areas across cohorts:** mTLS cipher suite and RFC identification; `EvictionPolicy` threshold recall; operational response sequencing in scenario exercises.

**Weakest areas across cohorts:** Non-linear honesty penalty calculation (Q-A-03); evidence bundle completeness requirements (Artefact C-03); Bond of Honour disclosure timelines in essay responses. Faculty should dedicate additional time to these three areas in Weeks 5â€“8.

**Essay quality observations.** The most common reason for Section D failure is inadequate Bond of Honour analysis. Candidates who write technically strong architecture analysis but omit or superficially address the Bond of Honour obligations score in the 45â€“55% range for the essay, which is below pass. Faculty should review candidate Section D drafts in Week 9 specifically for Bond of Honour depth.

---
## Section 9 — Marking Standardisation Procedures

### 9.1 Inter-Rater Reliability Requirements

All examination marking must meet a minimum inter-rater reliability threshold before marks are released to candidates.

**Double-blind marking.** All Section B, C, and D responses must be marked by two examiners independently before marks are compared. Examiners must not communicate their provisional marks until independent marking is complete.

**Variance threshold.** For any individual question where the two examiner marks differ by more than 10% of the available marks, the response must be escalated to the Lead Examiner for a binding decision.

**Section A.** Section A responses may be single-marked, as the mark scheme for short-answer questions admits limited interpretive variation. Any Q-A response that receives a mark of zero must be confirmed by a second examiner before the mark is recorded.

**Marking standardisation meeting.** Before any candidate mark is released, the marking team must convene a standardisation meeting to review at least 10% of responses, chosen to include examples from each mark band. The meeting ensures consistent interpretation of the mark scheme across examiners.

### 9.2 Appeals Process

**Stage 1 — Informal Query.** A candidate who believes their mark is incorrect may submit an informal query within 5 working days of receiving their result. The query must specify the question(s) in dispute and the candidate's grounds for dispute. The Lead Examiner will review the response and the original mark and provide a written response within 10 working days.

**Stage 2 — Formal Appeal.** If the candidate is not satisfied with the Stage 1 response, they may submit a formal appeal to the Credential Programme Board within 10 working days. The formal appeal will be reviewed by an Appeal Panel consisting of the Programme Director and two examiners not involved in the original marking.

**Acceptable grounds for appeal.** (a) The mark awarded is inconsistent with the published mark scheme. (b) The examiner applied a different standard to this candidate than to comparable responses. (c) A procedural irregularity occurred during marking. Disagreement with the published mark scheme is not an acceptable ground for appeal.

**Outcome.** The Appeal Panel may increase, decrease, or confirm the mark. The candidate is notified in writing within 20 working days of the formal appeal submission.

### 9.3 Candidate Feedback Standards

Faculty must provide written feedback to candidates who request it within 15 working days. Feedback must be specific: a generic statement that the answer was "insufficient in depth" is not adequate. Feedback must reference the specific mark scheme criteria and identify the specific content that was missing or incorrect.

---

## Section 10 — Credential Maintenance Requirements

### 10.1 Post-Award Obligations

Holders of the `KN-X-DLT-MT` credential are subject to the following post-award obligations. Faculty must communicate these obligations clearly in Week 10 and ensure candidates acknowledge them in writing before the credential is issued.

**Annual compliance attestation.** Each credential holder must submit an annual compliance attestation to the Corridor Chamber confirming compliance with Bond of Honour obligations and completion of CPD requirements.

**CPD requirement.** A minimum of 20 hours of continuing professional development per calendar year, relevant to sovereign evidence architecture, distributed ledger technology, or mesh transport security. CPD records are subject to audit by the Corridor Chamber.

**Credential renewal.** The credential is valid for three years from the date of award. Renewal requires a CPD record covering the validity period and completion of a 60-minute technical renewal review with the Lead Examiner.

**Bond of Honour breach.** A confirmed Bond of Honour breach results in immediate credential suspension pending a formal review. The credential may be withdrawn permanently following the review procedure.

### 10.2 Faculty Obligations

Faculty must maintain their own 20-hour-per-annum CPD requirement, not share examination materials or mark schemes with candidates in advance of the examination, report suspected academic misconduct to the Programme Director within 2 working days, maintain confidentiality of candidate records, and disclose any conflict of interest in relation to marking or assessment.

---

## Section 11 — Laboratory Environment Setup Requirements

Faculty responsible for the Week 4 and Week 6 laboratory sessions must ensure the following environment is provisioned before the session begins.

**Kubernetes cluster.** A minimum three-node cluster (version 1.28+) with at least 16 GB RAM and 8 vCPU available for workload scheduling. All KoreNet platform components relevant to the lab exercises must be deployed and operational.

**Certificate infrastructure.** The `kore-root-ca`, `kore-intermediate-ca`, and at least 10 leaf certificates must be provisioned with a validity period of at least 30 days from the session date. Faculty must check certificate expiry no later than 7 days before each session.

**Evidence store.** The `MeshForensicsKit` evidence store must be operational with at least 100 synthetic evidence records pre-seeded.

**LICK signing cluster.** Must be operational with signing capacity of at least 200 signatures per minute.

**Pre-session verification checklist (30 minutes before session start):**

1. `kubectl get nodes` returns all nodes in `Ready` state.
2. LICK signing health endpoint returns HTTP 200.
3. `MeshForensicsKit` query interface returns a non-empty bundle for the test corridor ID.
4. No leaf certificate expiring within 7 days.
5. `PeerGraph` has at least 6 connected nodes.
6. A test gossip event propagates to all nodes within 30 seconds.

If any item fails, the corresponding laboratory exercise must be deferred or replaced with a simulation exercise. Faculty must not proceed with a live exercise against a non-functional environment.

**Post-session cleanup.** Faculty must remove all test evidence records from the evidence store, reset all `PeerScoreRubric` scores to baseline, restore all certificates to their pre-session state, and produce a session completion record documenting participants, exercises completed, exercises skipped, and cleanup actions performed.

---
## Section 12 — Guest and Practitioner Session Guidance

The programme incorporates a practitioner perspective in Week 8. Faculty responsible for arranging and facilitating this session should observe the following guidance.

**Practitioner selection criteria.** The invited practitioner should hold a relevant sovereign infrastructure credential or have verifiable operational experience with distributed ledger technology or mesh transport architectures in a sovereign or regulated environment. Faculty must not invite practitioners whose affiliation creates a conflict of interest with the programme content.

**Briefing the practitioner.** Faculty must brief the practitioner in advance of the session on: the programme's content, the candidate's current stage of learning (Week 8 is immediately post the evidence pipeline deep-dive), the topics most relevant to the session (operational failure scenarios, evidence obligation management, and professional practice under pressure), and the Bond of Honour framework.

**Session structure.** The practitioner session is 90 minutes. The recommended structure is: 30 minutes of practitioner-led presentation on an anonymised operational scenario; 45 minutes of facilitated discussion with candidates; 15 minutes of programme faculty synthesis connecting the practitioner's scenario to the course content. Faculty must not allow the session to drift into generic technology discussion — it must connect to sovereign evidence obligations.

**Confidentiality.** The practitioner session is not recorded. Candidates must be reminded that the practitioner may share commercially sensitive or professionally sensitive material under the understanding that it will not be shared outside the session. This expectation must be communicated clearly to all participants before the session begins.

**Post-session debrief.** Faculty must conduct a 30-minute debrief with the practitioner after the session and record any programme feedback. Feedback should be documented and submitted to the Programme Director for use in future cohort planning.

---

## Section 13 — Cohort Communication Standards

Faculty must maintain consistent standards of communication with candidates throughout the programme.

**Assignment feedback turnaround.** All formative assignment feedback must be returned to candidates within 10 working days of submission. Delays beyond 10 working days must be communicated to the candidate in advance with a revised timeline.

**Office hours.** Each faculty member delivering the programme must maintain a minimum of 2 hours per week of scheduled office hours during the 10-week programme period. Office hours must be notified to candidates in Week 1 and maintained consistently.

**Announcements.** All programme announcements must be made through the official programme communication channel. Faculty must not use personal communication channels for programme announcements. Announcements must be dated and retained for the record.

**Examination notices.** Notices regarding the formal examination (date, format, any adjustments) must be communicated to candidates no later than 4 weeks before the examination date.

**Absence and deferred assessment.** Candidates who are unable to attend the scheduled examination must notify the Programme Director at least 48 hours in advance wherever possible. Deferred assessment requests require supporting documentation. Deferred candidates sit a separate examination with a different question paper but equivalent content scope and difficulty.

**Academic integrity.** Any suspected academic integrity violation observed during the examination or during marking must be reported to the Programme Director immediately. Marking must be suspended for the affected response until the Programme Director has assessed the situation and issued guidance. Faculty must not attempt to investigate or adjudicate an academic integrity matter independently.

**Record retention.** Candidate examination scripts, mark sheets, and result records must be retained for a minimum of 7 years following the examination date. Personal data within those records is processed under applicable data protection legislation. Faculty must not retain personal copies of candidate scripts beyond the close of the appeals window without written authorisation from the Programme Director.

**Annual programme review.** Faculty are required to contribute to the annual programme review process. This includes reviewing the current question bank, flagging any questions that have become technically outdated due to changes in the underlying KoreChain-DLT specification, and recommending revisions to the case scenario library to reflect operational experience from the prior cohort. Faculty observations regarding candidate performance on specific topics must be submitted in writing to the Programme Director no later than 6 weeks after the close of the annual examination window.

---

*End of 06-instructor-guide.md â€” Faculty Restricted.*
