# KoreChain-DLT -- Validator Operations -- Architect (KN-X-DLT-VO) -- Instructor Guide

## 1. Abstract

This guide governs the delivery of the Architect tier of the KoreChain-DLT Validator Operations
track (`KN-X-DLT-VO`, reference `KN-CM-DLT-VO-X-001`). It is restricted to faculty holding the
`KN-FACULTY-DLT-VO-ARCH` entitlement. Excerpts must not be shared with enrolled candidates.

The Architect tier is the credential's highest tier. It produces practitioners capable of designing,
assessing, and governing sovereign validator infrastructure against multiple simultaneous regulatory
obligations. Candidates at this tier are expected to reason at Bloom level 5 (Evaluate) and level 6
(Create) throughout the programme, to operate under the Bond of Honour at all times, and to be held
to the full range of sovereign evidence obligations in every session.

---

## 2. Faculty Entitlements

| Role | Credential required | Permitted activities |
|---|---|---|
| Lead Faculty | `KN-X-DLT-VO` (holder) + `KN-FACULTY-DLT-VO-ARCH` | All: facilitate, assess, sign ADR counter-reviews, invoke emergency procedures |
| Subject-Matter Faculty | `KN-X-DLT-VO` + `KN-FACULTY-DLT-VO` | Facilitate sessions, co-facilitate ADR reviews |
| Guest Lecturer | `KN-X-DLT` (any tier) | Lecture only; must not facilitate Bond sessions or sign reviews |
| External Examiner | `KN-X-DLT-VO` (external body) | Review assessed work; Board of Examiners attendance |

Only the Lead Faculty may:
- Sign the sovereign compaction-lag waiver on behalf of the programme.
- Approve emergency procedures invoked by candidates in case scenarios.
- Submit the programme's annual compliance certificate to the Board.

---

## 3. Ten-Week Programme Calendar

| Week | Theme | Sessions | Assessment milestone |
|---|---:|---|---|
| 1 | Sovereign doctrine and pillar overview | 2 Ã— 3 h | None (orientation week) |
| 2 | `GenesisPipeline` and `ValidatorDossier` deep-dive | 2 Ã— 3 h | Pillar card submission |
| 3 | BFT quorum maths and topology design | 2 Ã— 3 h | Quorum design exercise (formative) |
| 4 | Epoch rotation and key hygiene | 2 Ã— 3 h | ADR-1 draft submission |
| 5 | Slashing conditions and `BondSlashSchedule` | 2 Ã— 3 h | ADR-1 peer review |
| 6 | Validator observability (`DriftScore`, `QuestLedger`) | 2 Ã— 3 h | Lab runbook exercise |
| 7 | Disaster recovery and `ConsensusReplay` | 2 Ã— 3 h | ADR-2 draft submission |
| 8 | Evidence doctrine and regulatory anchors | 2 Ã— 3 h | ADR-2 peer review |
| 9 | Case scenario facilitation -- Active cases C-01 to C-05 | 1 Ã— 5 h facilitated | Case scenario oral (summative 30%) |
| 10 | Case scenario facilitation -- Active cases C-06 to C-10 | 1 Ã— 5 h facilitated | Written examination (summative 70%) |

---

## 4. Detailed Faculty Notes -- By Week

### Week 1: Sovereign Doctrine and Pillar Overview

**Objectives.** Ensure all candidates can recite the Seven Sovereign Pillars without reference and
can explain the regulatory basis for each pillar.

**Faculty notes.**
- Open every session with the Bond of Honour recitation. This is mandatory and non-negotiable.
  Any candidate who declines must be referred to the Lead Faculty.
- The orientation session must establish the tone: this is not a conceptual overview programme.
  Candidates are expected to operate as sovereign Architects from session one.
- Dedicate one hour to the regulatory anchor framework. Candidates must be able to map each pillar
  to at least one regulatory anchor before the end of Week 1.
- The pillar card exercise: candidates receive a blank card and must fill in all seven pillars from
  memory. Any card submitted with placeholders (e.g., "TBD") is returned with a Bond notation.
- Emphasise: Bond of Honour applies to pillar card submission. A card submitted with errors is a
  Bond infraction of the MINOR grade.

**Common errors.**
- Candidates conflate the 90-second write SLO and the 300-second batch SLO. Spend 20 minutes on
  the distinction in the first session.
- Candidates mistake the KoreChain 15-minute anchor cadence for an SLO ceiling. Clarify that the
  cadence is a minimum frequency, not a maximum latency.

---

### Week 2: GenesisPipeline and ValidatorDossier Deep-Dive

**Objectives.** Candidates can walk through all five stages of `GenesisPipeline`; explain the
`ValidatorDossier` compliance obligations; and identify the consequences of stage failure.

**Faculty notes.**
- Walk through the five-stage gate model in sequence. For each stage, ask one candidate to explain
  what the stage requires and what evidence it produces.
- MAS Notice PSN02 Section 4.3 is the primary anchor. Have candidates locate the specific section
  and read the relevant obligation aloud in the session.
- Emphasise: the `ValidatorDossier` annual review deadline is absolute. There is no automatic
  extension. Faculty should test this with the C-04 self-study scenario (stale dossier) as a
  formative exercise.
- ADR submission exercise: faculty should circulate a defective ADR for the `GenesisPipeline` design
  and require candidates to identify the defects. Good defects to plant: missing regulatory anchor;
  no evidence obligation statement; missing quorum countersignature requirement.

**Common errors.**
- Candidates omit the `ValidatorDossier` review from their `GenesisPipeline` Stage 2 description.
  Correct immediately.
- Candidates describe Stage 5 as "optional" if the corridor has no existing validators (which is
  the genesis corridor case). Clarify: for the genesis corridor (first validator activation), Stage 5
  is satisfied by a threshold-signature approval from the governance authority, not by existing
  validators (because there are none). But for any subsequent validator activation, Stage 5 requires
  countersignature from at least two existing active validators.

---

### Week 3: BFT Quorum Maths and Topology Design

**Objectives.** Candidates can compute N, threshold, and fault-domain placement for any given
tolerance requirement; can compute t_agg; and can demonstrate single-site-loss tolerance.

**Faculty notes.**
- Begin with the three threshold formulas on the board. Require candidates to derive the BFT
  threshold formula from first principles (not simply memorise it).
- The key derivation: if threshold T and N validators, we need no two disjoint sets of T validators.
  With â‰¤ f Byzantine validators, we need T > N/2 + f, which with f < N/3 yields T â‰¥ âŒˆ2N/3âŒ‰+1.
- Fault-domain placement exercise: give candidates N=10, three domains, and ask them to find all
  placements that satisfy single-site-loss tolerance. Only the 2+2+2+2+2 (five domains) or specific
  placements work. Run candidates through the verification: for each placement, show that the
  largest domain holds â‰¤ âŒŠN/3âŒ‹ validators.
- t_agg calculation: t_agg = t_gossip Ã— âŒˆlogâ‚‚(N)âŒ‰ + 0.5 Ã— (N - threshold + 1). Require candidates
  to apply this formula for N=7, 10, 13 with t_gossip=70ms.

**Common errors.**
- Candidates use âŒˆ2N/3âŒ‰ without the +1. This is the most common error. Run a specific drill on
  the +1 and its origin (ties must not be possible at exactly the threshold).
- Candidates believe single-site-loss tolerance is satisfied if each domain holds fewer than half
  the validators. This is wrong. The correct bound is âŒŠN/3âŒ‹ per domain.

---

### Week 4: Epoch Rotation and Key Hygiene

**Objectives.** Candidates can describe the full key-rotation ceremony, cite the FIPS 140-2 Level 3
requirement, and design the pre-distribution window timing.

**Faculty notes.**
- Tier hierarchy walkthrough: Operational â†’ Epoch â†’ Root. Each tier has a different custody model.
  Spend 45 minutes on the specific HSM requirements for each tier.
- Ceremony simulation: run a 30-minute table-top key rotation ceremony. Assign roles: presiding
  Architect, epoch HSM operator, two custodians. Walk through each step, producing mock evidence
  records as you go.
- Emphasise: the `GenesisPipeline` feature-flag gate arms the key rotation at the epoch boundary.
  Candidates must understand the timing: the flag is deployed at epoch N-2, confirmed at epoch N-1,
  and activated at epoch N. Any failure at epoch N-1 confirmation must trigger a ceremony abort.
- Pre-distribution window: opens at T-54 minutes before the epoch boundary; closes at T-8 minutes.
  All validators must acknowledge receipt within this window. Faculty should stress the C-02 scenario
  (missing epoch key) as the failure mode.

**Common errors.**
- Candidates confuse the pre-distribution window open time (T-54 min) with the epoch duration (1 hour).
  These are different parameters; the window is 46 minutes wide, not 60.
- Candidates omit the epoch key revocation step when describing a key compromise response. Revocation
  must precede replacement in every scenario.

---

### Week 5: Slashing Conditions and BondSlashSchedule

**Objectives.** Candidates can identify each tier of slash event; apply the correct penalty and
grace window; produce a `SlashingLedger` entry; and analyse a proposed `BondSlashSchedule` for defects.

**Faculty notes.**
- Walk through all three tiers:
  - Tier 1: `ValidatorUptimeSLO` breach (< 99.95%), 0.5% stake, 2-epoch grace.
  - Tier 2: Equivocation, 5% stake, no grace.
  - Tier 3: Double-sign on finalised block (finality attack), 100% stake, no grace.
- Emphasise the distinction between Tier 2 and Tier 3: Tier 2 is equivocation (two conflicting
  attestations for the same height, neither finalised); Tier 3 is a finality attack (one fork was
  already finalised when the second signature was produced). The Architect must check the
  `CheckpointManifest` to determine whether Tier 2 or Tier 3 applies.
- The B-03 mock exam question (defective `BondSlashSchedule`) should be used as a facilitated
  exercise in this week's session. Have candidates identify the three defects independently, then
  debrief.
- Emphasise: the `BondSlashSchedule` version identifier must appear in every `SlashingLedger` entry.
  Any entry lacking the version identifier is invalid and must be reprocessed.

**Common errors.**
- Candidates believe the grace window applies to Tier 2. It does not. Tier 2 and Tier 3 have no
  grace window.
- Candidates fail to distinguish between the slash percentage (applied to bonded stake) and a flat
  penalty. The slash is always proportional to bonded stake.

---

### Week 6: Validator Observability -- DriftScore and QuestLedger

**Objectives.** Candidates can describe the `DriftScore` calculation; identify the `ValidatorUptimeSLO`
alert threshold; query the `QuestLedger`; and produce a compliant observability report.

**Faculty notes.**
- `DriftScore` is the rolling 24-epoch moving average of a validator's block-signing success rate.
  A `DriftScore` of 1.0 is perfect; alert at 0.9995 (corresponding to the 99.95% uptime SLO).
- The `QuestLedger` records: epoch number, block-signing rate, `DriftScore`, alert status, and
  any `ValidatorUptimeSLO` breach events. It is the primary evidence source for Tier 1 slash
  eligibility.
- Lab exercise: generate a synthetic `QuestLedger` dataset (provided in the lab environment) with
  one validator showing a declining `DriftScore` over five epochs. Require candidates to identify
  the grace window exhaustion point and produce the `SlashingLedger` entry.
- Emphasise: a candidate who misreads the `DriftScore` trend and fails to identify the grace window
  exhaustion has made a Bond infraction (incorrect evidence assertion). Flag this in the session.

**Common errors.**
- Candidates confuse `DriftScore` (rolling average) with the single-epoch block-signing rate. The
  `DriftScore` smooths over time; a single low epoch may not breach the 99.95% average threshold.
- Candidates omit the `QuestLedger` reference in the `SlashingLedger` entry. The entry must cite
  both the evidence reference (`evidence_ref`) and the `QuestLedger` epoch range.

---

### Week 7: Disaster Recovery and ConsensusReplay

**Objectives.** Candidates can plan and execute a `ConsensusReplay`; produce the hash-verified DR
test evidence record; and explain the regulatory basis for quarterly DR testing.

**Faculty notes.**
- The DR test sequence: quorum halt (controlled) â†’ checkpoint identify â†’ `ConsensusReplay` invoke
  â†’ hash compare â†’ evidence record produce.
- Emphasise: the maximum checkpoint interval is 24 epochs. Any corridor with a checkpoint interval
  > 24 epochs has a DR risk that must be documented in an ADR.
- DR command walkthrough: run the `korecli validator-operations consensus-replay` command in the
  lab environment with a synthetic dataset. Require candidates to verify the hash output manually.
- Table-top DR test: assign roles (Architect, DR operator, evidence officer). Walk through the C-08
  case scenario as a facilitated exercise.
- The quarterly DR cadence is a sovereign doctrine requirement; it does not relax under any
  circumstance. Faculty must confirm the last DR test date for any corridor used in practical
  exercises.

**Common errors.**
- Candidates believe `ConsensusReplay` reconstructs state from scratch using raw transaction logs.
  It reconstructs from the last `CheckpointManifest` forward, requiring only the `EpochRetroAttestation`
  records for the epochs since the last checkpoint.
- Candidates omit the hash comparison step in the DR test pass criteria. The hash comparison is
  mandatory; elapsed time alone does not constitute a pass.

---

### Week 8: Evidence Doctrine and Regulatory Anchors

**Objectives.** Candidates can map every sovereign evidence obligation to a regulatory anchor;
produce a compliant evidence record; and describe the seven-year retention scope.

**Faculty notes.**
- LICK scheme drill: HMAC-SHA256 for the body hash, RSA-4096 for the envelope signature. Spend 30
  minutes on the generation and verification procedure. Candidates must be able to generate a LICK
  token in the lab environment.
- Regulatory anchor mapping exercise: give candidates a list of 10 design decisions and require them
  to map each to the correct anchor. Include at least one design decision per anchor.
- Seven-year retention: emphasise that retention applies to ALL fields of ALL records. No partial
  retention is permitted. The evidence store must be air-gapped from the operational environment.
- API headers drill: require candidates to write, from memory, the correct `Authorization` and
  `X-Kore-Corridor` header values for a given scenario. Any candidate who writes an incorrect header
  format receives a formative correction.

**Common errors.**
- Candidates assign MAS PSN02 to quorum design. MAS PSN02 governs key custody and KYC/KYB; quorum
  design is governed by BIS Principles.
- Candidates omit the `X-Kore-Corridor` header from API calls. Stress that both headers are required
  unconditionally on every request.

---

### Week 9: Case Scenario Facilitation -- Active Cases C-01 to C-05

**Faculty notes.**
- Each case is allocated 50 minutes: 5 minutes to read, 20 minutes for individual written defence,
  15 minutes for facilitated panel discussion, 10 minutes for mark-scheme debrief.
- Candidates must submit a written defence before the panel discussion begins. Any written defence
  submitted after the discussion commences receives a Bond notation.
- The panel discussion uses the panel questions in the case scenario document. Faculty should not
  reveal the model defence path until the debrief.
- Assessment: each case scenario contributes to the oral summative assessment (30% of the total
  credential). The oral summative is assessed by the Lead Faculty using the 15-mark rubric.
- Common errors in Case C-01: candidates immediately recommend N=7 without verifying that 3-2-2
  placement satisfies single-site-loss tolerance. It does not. The correct minimum for this corridor
  is N=10.
- Common errors in Case C-03: candidates classify a network-partition equivocation as non-slashable.
  It is slashable at Tier 2. The network partition does not provide a defence.

---

### Week 10: Case Scenario Facilitation -- Active Cases C-06 to C-10 and Written Examination

**Faculty notes.**
- Cases C-06 to C-10 follow the same 50-minute structure as Week 9.
- The written examination commences at the end of the case scenario session (Week 10 afternoon,
  or as scheduled). Faculty must not reveal examination papers before distribution.
- Examination administration: 240 minutes; closed book except for the sovereign Pillars card (one
  side); scripts collected and held securely by the Lead Faculty.
- Marking: Section A is objective (mark scheme in examination paper); Sections B, C, D require
  Architect-qualified marking. External examiner must review all Section D essays and all Section B
  scripts where the candidate score differs from the first marker by more than 5 marks.
- Return of scripts: within 15 business days of the examination. Written feedback must accompany
  every script.

---

## 5. Assessment Preparation and Calibration

### ADR Assessment

Each candidate submits two ADRs (ADR-1 in Week 4, ADR-2 in Week 7). Each ADR is assessed on:

| Criterion | Marks |
|---|---:|
| Correct identification of the design decision | 5 |
| Correct quorum or key-hygiene calculation (where applicable) | 5 |
| All relevant regulatory anchors cited and mapped | 5 |
| Evidence obligations stated (artefacts, SLOs, retention) | 5 |
| Bond attestation and LICK-signing procedure correct | 5 |
| Countersignature process described correctly | 5 |

Maximum: 30 marks per ADR. ADRs form a formative component and do not count towards the final
credential score. However, a candidate who submits an ADR with Bond infraction indicators (fabricated
evidence, missing attestations, incorrect regulatory claims) is referred to the Lead Faculty for
review.

### Mock Examination Calibration

Section A MCQ marking is objective; use the key in Section 2 of `04-mock-exam.md`.

Section B calibration guidance for panel markers:
- Award full marks for the quorum specification only if the candidate demonstrates single-site-loss
  tolerance explicitly (not merely states it).
- Award full marks for the regulatory mapping only if each anchor is correctly named (not a
  generic reference to "regulation").
- Do not award partial credit for an incorrect t_agg formula; correct arithmetic on an incorrect
  formula scores zero.

Section D essay calibration:
- Essays that fail to name six track concepts from the fifteen receive a maximum of 12/20.
- Essays that cite fewer than three regulatory anchors receive a maximum of 14/20.
- Essays that do not acknowledge evidence obligations receive a maximum of 16/20.

### External Examiner Obligations

The external examiner must:
1. Review all Section D essays independently and submit scores to the Lead Faculty before the
   moderation meeting.
2. Attend the moderation meeting (virtual or in-person).
3. Submit a written examiner report to the Board of Examiners within 10 business days of the
   moderation meeting.

---

## 6. Rubric Calibration Standards

### Calibration Case

The following calibration case is used for first-time markers in Section B and D:

**Calibration sample (B-01 quorum section, 10 marks).**

*Candidate response (sample A):* "N=10 gives a threshold of 7. Place validators in four data centres
with 2-3-3-2 distribution. Losing the largest centre (3 validators) leaves 7, which equals the
threshold. BIS Principles apply."

*Faculty score: 7/10.* Deduction: "equals the threshold" is incorrect; threshold must be strictly
less than or equal to the active count, but the statement suggests the design is marginal. Should
state: "Leaving 7 validators, which meets the threshold of 7 (7 â‰¥ 7). BIS Principles Principle 17
specifically governs this requirement." The candidate should also demonstrate the single-site-loss
tolerance mathematically (âŒŠ10/3âŒ‹=3; largest domain holds 3; 3 â‰¤ âŒŠ10/3âŒ‹; satisfied).

*Candidate response (sample B):* "N=7 with threshold 5 in three domains (3-2-2). Losing domain 1
(3 validators) leaves 4, below threshold 5. Design does not satisfy BIS requirements. Recommend N=10
with five domains (2-2-2-2-2)."

*Faculty score: 9/10.* The candidate correctly identifies that N=7 in a 3-2-2 placement fails and
proposes the correct N=10. Deduction: does not compute threshold for N=10 (âŒˆ2*10/3âŒ‰+1=7). Full
marks would require the threshold calculation.

---

## 7. Escalation Paths

### Bond Infraction During a Session

1. Faculty notes the infraction in the session log (LICK-signed).
2. Faculty informs the candidate immediately: "A Bond notation has been made. You will receive
   written confirmation within 24 hours."
3. Lead Faculty reviews the notation within 24 hours and classifies: MINOR (no credential impact,
   recorded), MODERATE (performance improvement plan required), or MAJOR (Board of Examiners
   referral).
4. Candidate receives written notification with the infraction details and classification.
5. MAJOR infractions are escalated to the Board of Examiners unconditionally; the Board determines
   whether the credential process is suspended.

### Candidate Failure to Meet Assessment Milestone

1. Faculty notes the missed milestone in the session log.
2. Lead Faculty contacts the candidate within 48 hours to agree a revised submission date.
3. The revised date may be extended by no more than 5 business days. No further extensions.
4. Failure to submit by the revised date results in the assessment milestone being marked as
   non-submission (zero marks).
5. A non-submission on a summative component triggers a Board of Examiners review.

### Faculty Bond Infraction

Faculty are held to the same Bond standard as candidates. A faculty member who makes a materially
incorrect statement in a session (e.g., a wrong regulatory anchor, an incorrect quorum formula)
must correct the record in the same session and submit a correction notice to the Lead Faculty.
Failure to correct constitutes a faculty Bond infraction and is escalated to the Board.

---

## 8. Programme Governance

The programme's annual compliance certificate must be submitted to the Board of Examiners by the
Lead Faculty within 30 days of the programme's final session of the annual cycle. The certificate
must attest:

1. All sessions were delivered per the ten-week calendar.
2. All Bond notations were recorded and resolved per the escalation path.
3. All evidence records produced during the programme are anchored to `KoreChain` and retained
   in the seven-year evidence store.
4. The external examiner report was received and reviewed.
5. No candidate received a credential who scored below 140/200 or below 50% in any single section.

The Lead Faculty's signature on the compliance certificate is a Bond of Honour obligation. Any
false attestation constitutes a MAJOR Bond infraction and is referred to the Board.

---

## 9. Common Assessment Errors and Feedback Templates

The following feedback templates are provided for use when returning marked scripts. Faculty must
adapt them to the specific candidate response but may not reduce the feedback below the minimum
standard.

### Section A feedback (per incorrect answer)

> "Question [N]: The correct answer is [X]. [One to two sentences explaining why the incorrect option
> was wrong and why the correct option is right, citing the specific sovereign doctrine or regulatory
> basis.] Review [section reference] of the Architect Handbook."

### Section B feedback (per criterion, where marks deducted)

> "Criterion [C] ([title]): [Description of what the candidate provided.] Full marks required
> [description of what was missing]. The regulatory basis is [anchor + section]. Review the
> Failure-Mode Matrix and the handbook section on [topic] before resubmission."

### Section D feedback

> "Your essay [did/did not] name six track concepts. [List the concepts correctly cited and the
> concepts missed.] [Did/did not] cite three regulatory anchors. [List anchors cited and anchors
> missed.] [Did/did not] acknowledge evidence obligations. The overall quality of sovereign doctrine
> language was [excellent/adequate/insufficient]. [Specific improvement suggestion.]"

---

## 10. Candidate Progress Record Template

Each candidate's progress must be recorded in the programme register by the Lead Faculty.

| Item | Week | Date | Score or status | Faculty initials |
|---|---:|---|---|---|
| Pillar card submission | 2 | | Pass / Fail | |
| ADR-1 draft submission | 4 | | /30 | |
| ADR-1 peer review participation | 5 | | Participated / Not submitted | |
| Lab runbook exercise | 6 | | Pass / Fail | |
| ADR-2 draft submission | 7 | | /30 | |
| ADR-2 peer review participation | 8 | | Participated / Not submitted | |
| Case scenario oral (C-01 to C-05) | 9 | | /75 | |
| Case scenario oral (C-06 to C-10) | 10 | | /75 | |
| Written examination | 10 | | /200 | |
| Bond notations (count) | All | | | |
| Credential outcome | 10 | | Pass / Fail / Referred | |

The credential outcome is PASS if: written examination â‰¥ 140/200; no section below 50%; no
outstanding MAJOR Bond infraction; all summative milestones submitted.

---

## 11. Annual Programme Review

At the end of each annual cycle, the Lead Faculty must review:
1. The pass rate and mean score across all sections.
2. The most common Section A errors (by question number).
3. The most common Section B marking discrepancies between first and second markers.
4. Any Bond infractions and their outcomes.
5. Any deviations from the ten-week calendar and their documented reasons.
6. The external examiner's report findings and any recommended programme updates.

The annual programme review report is submitted to the Board of Examiners alongside the compliance
certificate within 30 days of the final session. Faculty must retain the report for seven years.

---

## 12. Contact and Escalation Register

The following contacts are maintained by the Lead Faculty and must be current at all times.

| Role | Contact | Activation trigger |
|---|---|---|
| Board of Examiners Chair | (secure channel, updated annually) | MAJOR Bond infraction; credential appeal; compliance certificate |
| External Examiner | (secure channel, updated annually) | Moderation meeting; examiner report deadline |
| KoreChain Evidence Store Administrator | (secure channel) | Evidence extract request; retention policy query |
| KoreID LICK Key Administrator | (secure channel) | LICK key rotation; faculty credential renewal |
| Sovereign Regulator Liaison | (secure channel) | Regulatory evidence request; compliance breach disclosure |

All contacts are stored in the sovereign key vault accessible only to the Lead Faculty. The register
is reviewed and confirmed annually as part of the programme compliance certificate process.
