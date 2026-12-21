# KoreChain-DLT -- Bridge & Atomic Swap -- Architect (KN-X-DLT-BAS) -- Case Scenarios

## Document Governance

**Credential:** KN-X-DLT-BAS
**Reference:** KN-CM-DLT-BAS-X-001
**Document class:** Case Scenarios (Active and Self-Study)
**Classification:** Candidate Facing

---

## Abstract

This document contains twenty case scenarios for the KN-X-DLT-BAS credential pathway. Cases C-01 through C-10 are active assessment cases; each carries a rubric and is suitable for formative or summative assessment. Cases C-11 through C-20 are self-study cases provided without rubric; candidates are expected to work through them independently and discuss findings with their faculty cohort.

Each case represents a distinct operational, architectural, or regulatory situation arising within the KoreBridge, KoreVault, KoreChain, or KoreNation subsystems. Cases are designed to test application of sovereign doctrine, named primitives, regulatory anchor reasoning, and the Bond of Honour in realistic operational contexts.

The Bond of Honour is continuous and absolute across all case submissions. Answers that recommend shortcuts, threshold reductions, or evidence chain bypasses without sovereign doctrine authority receive a mandatory 10-mark deduction.

---

## Sovereign Pillars (Verbatim)

The following doctrinal constants govern all case analysis. Candidates who deviate from these constants without citing a ratified ADR amendment receive no credit for the affected assertions.

| Constant | Value |
|---|---|
| SwapState machine | PENDING, TIMELOCKED, COMPLETED, REFUNDED |
| Terminal states | COMPLETED, REFUNDED |
| BridgeCustodyKey scheme | 3-of-5 Shamir Secret Sharing |
| HTLC hash function | SHA-256 |
| WitnessCommittee standard quorum | 3 of 5 |
| WitnessCommittee SovereignIntervention quorum | 4 of 5 |
| ClaimProofWindow minimum | 1,800 seconds |
| ClaimProofWindow maximum | 604,800 seconds |
| LICK floor | HMAC-SHA256 |
| LICK sovereign ceiling | RSA-4096 HSM |
| Priority Anchor SLO | 30 seconds |
| Write operation SLO | 90 seconds |
| Batch compaction SLO | 300 seconds |
| KoreChain compaction cadence | every 15 minutes |
| BridgeInventory drift alert | 0.01% |
| BridgeAttestation gap CASE_OPEN | 60 seconds |
| BridgeAttestation gap CASE_ELEVATED | 300 seconds |
| PartialFillBuffer fill alert | 80% capacity |
| Evidence retention | 7 years |
| Regulatory anchors | ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG |
| Bond of Honour | continuous and absolute |

---

## Part I -- Active Assessment Cases (C-01 to C-10)

Active cases are submitted to the Lead Faculty portal. Each carries a 40-mark rubric. Pass threshold for formative use: 26 marks (65%).

---

### C-01 -- Pre-image Reuse Attempt

**Situation.**
A swap on the EVM:KN:STABLECOIN corridor enters TIMELOCKED state. SwapTelemetry then generates an alert: the HTLC pre-image hash submitted for claim matches a hash already recorded in the COMPLETED swaps table from a prior transaction 48 hours earlier. The current swap has 25% of its ClaimProofWindow remaining.

**Candidate task.**
(a) Identify the attack type and the STRIDE threat category.
(b) Describe the immediate containment action, the SovereignIntervention procedure required, and the terminal state the swap should reach.
(c) Identify the named primitive that should have prevented this situation and explain the failure mode.
(d) Specify the records that must be produced and their retention requirements.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Correct STRIDE category (Tampering or Spoofing) with justification | 5 |
| Containment: suspend corridor pending investigation | 5 |
| SovereignIntervention: 4-of-5 quorum; terminal state REFUNDED; Priority Anchor 30 s SLO | 10 |
| Named primitive: pre-image uniqueness enforcement; failure mode: missing check at KoreBridge gateway | 10 |
| Records: BridgeIncidentDossier; KoreChain anchor; LICK-signed evidence; 7-year retention | 5 |
| Regulatory anchor: at least one cited (e.g., FATF Rec 16 suspicious activity reporting) | 5 |

---

### C-02 -- Corridor KYC Lapse

**Situation.**
The quarterly KYC review cycle surfaces that a counterparty VASP on the EVM:KN:TOKEN corridor has not provided updated documentation for the current period. Under UK JMLSG guidance, the existing file is now 13 months old; the limit for a high-risk VASP is 12 months. The corridor has been live for 22 months.

**Candidate task.**
(a) Identify the immediate compliance obligation and the regulatory anchors involved.
(b) Describe the CorridorWhitelist action the Architect must take, including the ratification record.
(c) Specify the swap disposition for proposals in PENDING state at the point of suspension.
(d) Describe the reinstatement procedure and the records required before re-activation.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Compliance obligation: suspend corridor immediately; cite UK JMLSG and FATF Rec 16 | 10 |
| CorridorWhitelist action: set status to SUSPENDED; Architect countersignature; Sovereign Auditor notification | 8 |
| Swap disposition: PENDING to REFUNDED via standard refund path; ReentrancyGuard invoked | 8 |
| Reinstatement: fresh KYC documentation; re-ratification of CorridorWhitelist entry; WitnessCommittee review | 9 |
| Records: KYC dossier; CorridorWhitelist audit log; swap disposition log; 7-year retention | 5 |

---

### C-03 -- BridgeAttestation Outage

**Situation.**
At 03:15 UTC the BridgeAttestation monitor enters an unresponsive state due to memory exhaustion. CASE_OPEN fires at 03:16; CASE_ELEVATED fires at 03:20. Service is restored at 04:10 UTC. During the 55-minute gap, 17 swaps reached terminal state.

**Candidate task.**
(a) Describe the retrospective attestation procedure for the 17 completed swaps.
(b) Identify the evidence artefacts produced, their content, and their KoreChain anchor timing.
(c) Explain the batch compaction SLO impact and how the Architect documents non-compliance.
(d) Identify the regulatory obligation if any of the 17 swaps involved a MiCAR-regulated corridor.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Retrospective attestation: verify individual HTLC anchors; produce gap-covering BridgeAttestation | 12 |
| Evidence artefacts: BridgeAuditBundle; BridgeAttestation with gap notation; anchor within 300 s SLO | 10 |
| SLO documentation: 300 s compaction SLO breached; BridgeIncidentDossier; ADR exception log | 8 |
| MiCAR obligation: regulatory-significant incident; Sovereign Auditor and competent authority notification | 7 |
| Bond of Honour conduct | 3 |

---

### C-04 -- PartialFillBuffer Saturation

**Situation.**
A surge in EVM-side activity pushes the PartialFillBuffer to 91% capacity over 12 minutes. CASE_OPEN fired at 80%. The duty Architect is notified 14 minutes after the initial alert. Three partial fills are queued above the normal drain rate.

**Candidate task.**
(a) Identify the SLO and alert behaviour that applies to the PartialFillBuffer.
(b) Describe the immediate operational response: systems to inspect, primitives engaged, personnel notified.
(c) Explain the risk of buffer saturation at 100% and the effect on in-flight swaps.
(d) Specify the governing ADR and the design change the Architect should propose.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| CASE_OPEN at 80%; CASE_ELEVATED threshold; alert escalation logic | 8 |
| Operational response: inspect drain queue; notify Lead Faculty and Sovereign Auditor | 10 |
| Risk: queue rejection at 100%; PENDING swaps may expire into REFUNDED if drain fails | 12 |
| ADR reference: ADR-BAS-004; proposed change: dynamic capacity scaling or configurable drain rate | 10 |

---

### C-05 -- HSM Key Ceremony Failure

**Situation.**
During a scheduled 6-month rotation of the BridgeCustodyKey, the HSM holding share 3 of 5 fails to authenticate. Shares 1, 2, 4, and 5 have been successfully rotated. The ceremony cannot complete without share 3.

**Candidate task.**
(a) Identify the threshold scheme. Assess whether the live system can remain operational with 4 of 5 shares accessible.
(b) Describe the SSS reconstruction procedure for share 3 using available shares.
(c) Identify the governance and regulatory records that must be produced.
(d) Explain the Bond of Honour implications if the Architect proceeds with a reduced-threshold ceremony without Board approval.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Threshold scheme: 3-of-5 SSS; system operational (3 of 5 accessible sufficient for normal ops) | 8 |
| Recovery: reconstruct share 3 using any 3 of 4 accessible shares; re-seal into replacement HSM | 10 |
| Records: BridgeIncidentDossier; WitnessCommittee attestation; key ceremony log; 7-year retention | 12 |
| Bond of Honour: proceeding without Board approval is a Bond of Honour violation; referral to Bond Court | 10 |

---

### C-06 -- ClaimProofWindow Expiry Without Claim

**Situation.**
A swap on the UTXO:KN:NATIVE corridor reaches the end of its ClaimProofWindow (86,400 seconds, within the valid bound) without a valid claim. The beneficiary VASP requests retrospective extension due to a system outage.

**Candidate task.**
(a) Identify the SwapState transition at ClaimProofWindow expiry without a valid claim.
(b) Explain why the ClaimProofWindow cannot be extended post-expiry and the doctrine basis.
(c) Describe the refund procedure and the evidence artefacts it produces.
(d) Advise the beneficiary VASP on correct next steps.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| State transition: TIMELOCKED to REFUNDED (terminal) upon expiry without valid claim | 10 |
| No extension: ClaimProofWindow is immutable once anchored; HTLC finality doctrine | 12 |
| Refund procedure: ReentrancyGuard invocation; originator VASP refund; BridgeAuditBundle; LICK-signed | 10 |
| Next steps: originator VASP submits fresh SwapProposal; no retroactive remedy exists | 8 |

---

### C-07 -- ISO 20022 pacs.008 Originator Mismatch

**Situation.**
A payment message on the EVM:KN:STABLECOIN corridor carries a pacs.008 originator name that does not match the CorridorWhitelist counterparty identifier. The swap is in PENDING state pending KoreNation gateway validation.

**Candidate task.**
(a) Identify the regulatory anchor and the schema element that failed validation.
(b) Describe the disposition of the PENDING swap.
(c) Explain the FATF Rec 16 requirement the Architect must enforce and the record produced.
(d) Specify the escalation path if the discrepancy is not resolved within 4 hours.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Regulatory anchor: ISO 20022 pacs.008 schema; FATF Rec 16 originator identification | 10 |
| Disposition: PENDING to REFUNDED; cannot proceed with unverified originator | 10 |
| FATF Rec 16 requirement: originator name, account, and VASP LEI must match CorridorWhitelist entry | 12 |
| Escalation: BridgeIncidentDossier opened; Sovereign Auditor notified within 4 hours; counterparty VASP notified | 8 |

---

### C-08 -- Concurrent SwapProposal Throttle Breach

**Situation.**
A counterparty VASP submits 47 SwapProposals in 60 seconds on the EVM:KN:TOKEN corridor. The corridor throttle is 10 per 60 seconds. Twenty-three proposals reached PENDING state before the throttle engaged and blocked the remaining 24.

**Candidate task.**
(a) Classify the risk type of this event and justify.
(b) Describe the disposition of the 23 PENDING proposals and the governance decision required.
(c) Explain the countermeasures the Architect should verify are in place at the KoreBridge gateway.
(d) Specify the records required and the regulatory significance under MiCAR and FATF Rec 16.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Risk classification: security and compliance (potential automated abuse; FATF Rec 16 suspicious activity) | 8 |
| Disposition: 23 PENDING proposals suspended pending VASP verification; not auto-REFUNDED until investigation | 10 |
| Countermeasures: KoreBridge rate limiter; ReentrancyGuard; BridgeInventory drift monitoring; anomaly detection | 12 |
| Records: BridgeIncidentDossier; SAR consideration under FATF Rec 16; MiCAR operational incident log | 10 |

---

### C-09 -- WitnessCommittee Quorum Failure

**Situation.**
During the 15-minute BridgeAttestation window, a network partition leaves only 2 of 5 WitnessCommittee members reachable. The standard quorum is 3 of 5. The attestation window closes without an anchored record. CASE_OPEN fires at 60 seconds; CASE_ELEVATED fires at 300 seconds.

**Candidate task.**
(a) Confirm whether the alert thresholds are correctly triggered.
(b) Describe the minimum viable recovery once quorum is restored.
(c) Identify the evidence records that document the quorum failure.
(d) Specify whether in-progress swaps are directly affected.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| Alert thresholds: CASE_OPEN at 60 s; CASE_ELEVATED at 300 s -- both correctly triggered | 10 |
| Recovery: retrospective attestation upon quorum restoration; anchor within 300 s SLO with gap notation | 12 |
| Evidence records: WitnessCommittee quorum failure log; CASE record; retrospective BridgeAttestation | 10 |
| Swap state impact: PENDING and TIMELOCKED swaps are not directly affected by attestation quorum failure | 8 |

---

### C-10 -- MAS PS-N02 Regulatory Incident Report

**Situation.**
A BridgeAttestation gap of 22 minutes on a MAS PS-N02-regulated corridor was caused by a software defect, identified and patched within 6 hours. No funds were lost and all swaps completed. The Sovereign Auditor confirms the incident is regulatory-significant under MAS PS-N02.

**Candidate task.**
(a) Identify the reporting obligation and timeline under MAS PS-N02.
(b) Describe the mandatory content of the regulatory incident report.
(c) Explain the role of the BridgeIncidentDossier in the regulatory submission.
(d) Specify the post-incident review obligations and the ADR amendment that should result.

**Rubric (40 marks).**

| Element | Marks |
|---|---:|
| MAS PS-N02 reporting: notify MAS within 24 hours; full report within 14 days | 12 |
| Report content: incident description; affected swaps; root cause; remediation; BridgeAuditBundle attachment | 12 |
| BridgeIncidentDossier: primary artefact; countersigned by Sovereign Auditor before submission | 8 |
| Post-incident obligations: root cause ADR amendment; threat model update; WitnessCommittee governance review | 8 |

---

## Part II -- Self-Study Cases (C-11 to C-20)

Self-study cases are provided without rubric. Candidates produce written analyses of no fewer than 400 words per case. Faculty cohort discussion is recommended after individual analysis is complete.

---

### C-11 -- FeeRouter Misconfiguration

A newly onboarded corridor has a FeeRouter configuration that routes 100% of bridge fees to the platform reserve rather than splitting with the originator VASP as specified in the corridor agreement. The error is discovered after 72 hours during which 200 swaps completed. Analyse the remediation, the evidence obligations, and any FATF Rec 16 implications from the financial discrepancy.

---

### C-12 -- BridgeCustodyKey Share Loss

A WitnessCommittee member reports that their HSM device storing share 4 of 5 of the BridgeCustodyKey has been physically destroyed in an accident. Analyse the immediate governance response, the SSS key reconstruction procedure using remaining shares, and the obligations of the remaining WitnessCommittee members. Consider the Bond of Honour implications if a member attempts reconstruction without full governance process.

---

### C-13 -- UTXO Chain Reorganisation

A UTXO-based external chain undergoes a reorganisation at depth 5, within the corridor's finality depth of 6. A swap that had been advanced to TIMELOCKED is now uncertain because its confirming block was orphaned. Analyse the Architect's response, the state machine implication, and the evidence record required.

---

### C-14 -- Corridor Daily Capacity Cap Breach

KoreBridge enforces a per-corridor daily notional cap. The EVM:KN:TOKEN corridor reaches 98% of its daily cap by 14:00 UTC, with 10 hours remaining. New SwapProposals continue to arrive. Analyse the governance of the cap, the disposition of new proposals once the cap is reached, and the escalation procedure for requesting a temporary cap increase.

---

### C-15 -- SovereignIntervention Replay Detection

An Architect discovers that a SovereignIntervention record from a prior incident has been duplicated in the KoreChain audit log -- the same anchor transaction ID appears twice with identical content. Analyse whether this constitutes a security incident, which primitives are affected, the evidence obligations, and the ADR amendment that should result.

---

### C-16 -- Cross-Corridor Travel Rule Propagation Failure

A multi-hop swap is attempted: UTXO:KN:NATIVE to EVM:KN:STABLECOIN. The KoreNation gateway processes the FATF Rec 16 payload for the first leg but fails to propagate it to the second leg, which completes without a Travel Rule payload attached. Analyse the compliance failure, the remediation procedure, and the regulatory notifications required under FATF Rec 16 and MiCAR.

---

### C-17 -- BridgeAuditBundle Tampering Allegation

The Sovereign Auditor receives an anonymous report that a BridgeAuditBundle was modified after LICK signing to remove references to a specific swap. The Architect is instructed to investigate. Analyse the investigation procedure, LICK verification steps, KoreChain anchor evidence, and Bond of Honour implications if the allegation is substantiated.

---

### C-18 -- Corridor Decommissioning

A corridor (EVM:KN:LEGACY) is to be retired. Active swaps remain in TIMELOCKED and PENDING states. The shutdown must be completed within 30 days. Analyse the orderly wind-down procedure, the disposition of active swaps, the CorridorWhitelist actions required, and the final evidence artefacts that must be produced and retained for 7 years.

---

### C-19 -- Automated Market Maker Integration Proposal

A proposal is received to integrate an AMM liquidity pool as an additional liquidity source for KoreBridge on the EVM:KN:TOKEN corridor. Partial fills would be routed through the AMM when the KoreVault primary inventory falls below threshold. Analyse the doctrinal implications, threat model additions, regulatory anchors engaged, and the ADR class this change would require.

---

### C-20 -- Full System Capstone Drill

Construct an internally consistent incident scenario involving all three of the following simultaneously: (i) a BridgeAttestation gap exceeding CASE_ELEVATED threshold; (ii) a concurrent partial SovereignIntervention on one affected swap; (iii) a regulatory-significant event on a MAS PS-N02-regulated corridor. Reference all applicable sovereign doctrine constants, identify every record produced, and conclude with a complete Architect action plan including escalation contacts, SLO targets, and regulatory notification timelines.

---

## Submission Guidance

Candidates submitting active assessment cases (C-01 through C-10) must observe the following:

- All submissions must be LICK-signed by the candidate's KoreID credential.
- Submissions are due to the Lead Faculty portal within 48 hours of the case being assigned.
- Late submissions receive a 5-mark penalty per 24-hour period of delay.
- Cases must be written in formal institutional prose. Bullet-point-only answers are not accepted for scenarios requiring 400 words or more.
- Regulatory anchor citations must use exact designations: FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG, ISO 20022.
- Answers recommending shortcuts, threshold reductions, or evidence chain bypasses without sovereign doctrine authority receive a mandatory 10-mark deduction.

---

## Faculty Notes -- Active Case Calibration

| Case | Primary domain | Complexity | Cohort level |
|---|---|---|---|
| C-01 | Security / SovereignIntervention | High | Module 4 completion |
| C-02 | Compliance / KYC | Medium | Module 3 completion |
| C-03 | Operational / Evidence | Medium | Module 3 completion |
| C-04 | Operational / Primitives | Medium | Module 3 completion |
| C-05 | Governance / HSM | High | Module 5 completion |
| C-06 | State machine / HTLC | Medium | Module 2 completion |
| C-07 | Compliance / ISO 20022 | Medium | Module 3 completion |
| C-08 | Security / Abuse patterns | High | Module 4 completion |
| C-09 | Governance / WitnessCommittee | High | Module 4 completion |
| C-10 | Regulatory / MAS PS-N02 | High | Module 5 completion |

Self-study cases C-11 through C-20 are for post-all-module reflective practice. Faculty are encouraged to use C-20 as a capstone group exercise in the final session.

---


---

## Extended Examiner Guidance -- Active Cases

### General Marking Principles

Examiners marking active assessment cases must apply the following principles uniformly across the cohort.

**Regulatory anchor specificity.** A candidate who writes 'relevant regulations require...' without naming the anchor receives no credit for the regulatory anchor element of that question. Credit is awarded only for exact anchor names: ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG.

**Named primitive precision.** Paraphrasing a named primitive (e.g., 'the guard that prevents double-spend' instead of 'ReentrancyGuard') is acceptable as supplementary description but does not substitute for the exact primitive name. Examiners should annotate such instances for cohort feedback.

**State machine accuracy.** Any answer that proposes a state transition not permitted by the SwapState machine (e.g., PENDING directly to COMPLETED without passing through TIMELOCKED) receives zero marks for the state machine element, regardless of the quality of surrounding analysis.

**Bond of Honour deduction.** The mandatory 10-mark Bond of Honour deduction for answers recommending sovereign doctrine bypasses is applied after all other marking is complete. It may reduce a pass mark to a fail. Examiners do not have discretion to waive this deduction.

---

### C-01 Extended Examiner Notes

The pre-image reuse scenario is a well-documented attack vector in HTLC-based cross-chain protocols. The examiner should verify that the candidate's STRIDE analysis is coherent: pre-image reuse for a new claim constitutes Tampering (the attacker modifies the claim to reference a prior valid pre-image) and potentially Spoofing (the attacker masquerades as a legitimate claimant). Both STRIDE categories may be credited.

Candidates who identify the failure mode as a missing pre-image uniqueness check at the KoreBridge gateway receive full marks for the primitive element. Candidates who identify the ReentrancyGuard as the relevant primitive in the context of the refund path (rather than the claim path) should receive partial credit (6 of 10) with an examiner note.

The BridgeIncidentDossier for this case must reference both the affected swap ID and the prior COMPLETED swap whose pre-image was reused. Candidates who omit the prior swap reference lose 2 marks from the records element.

---

### C-02 Extended Examiner Notes

The KYC lapse scenario tests the candidate's understanding of the CorridorWhitelist lifecycle. The key distinction is between a corridor that has never been activated (pre-activation) and a corridor that must be suspended post-activation. The suspension procedure requires an Architect countersignature and Sovereign Auditor notification; it is not sufficient for the Architect to act alone.

Candidates who propose continuing corridor operations on the grounds that 'only one month' of lapse has occurred demonstrate a fundamental misunderstanding of the UK JMLSG framework. The 12-month limit is absolute for high-risk category VASPs; there is no grace period. Deduct 5 marks from the compliance obligation element if this misunderstanding is expressed.

Reinstatement requires full re-ratification of the CorridorWhitelist entry. Candidates who propose a simpler 'KYC refresh without re-ratification' approach receive at most 5 of 9 marks for the reinstatement element.

---

### C-03 Extended Examiner Notes

The BridgeAttestation outage scenario tests the candidate's understanding of retrospective attestation procedures and the interaction between individual HTLC anchors and batch BridgeAttestation compaction.

The key insight is that individual HTLC anchors are written to KoreChain independently of the BridgeAttestation compaction process. Even if the BridgeAttestation monitor was unavailable, the individual swap anchors for the 17 completed swaps should still be present on KoreChain. The retrospective BridgeAttestation therefore does not reconstruct lost data -- it produces a gap-covering compaction record that references the existing individual anchors.

Candidates who conflate individual HTLC anchors with BridgeAttestation compaction records -- treating them as equivalent -- demonstrate a conceptual gap and should receive at most 7 of 12 marks for the retrospective attestation element.

The MiCAR regulatory obligation element rewards candidates who correctly identify that the competent authority notification is distinct from the Sovereign Auditor notification, and that both are required.

---

### C-05 Extended Examiner Notes

The HSM key ceremony failure scenario tests threshold scheme knowledge and Bond of Honour application in a governance context.

The critical point for element (a) is that the live system remains operational because normal swap operations require only 3-of-5 shares. The key ceremony failure does not affect operational availability; it affects key rotation governance only. Candidates who recommend suspending all swap operations pending ceremony completion receive at most 4 of 8 marks.

Element (d) -- the Bond of Honour analysis -- is frequently underweighted by candidates. A reduced-threshold ceremony conducted without Board of Examiners approval constitutes both a governance failure and a Bond of Honour violation. The consequences extend to all credentials held by the violating Architect, not only the KN-X-DLT-BAS credential. Full credit requires that the candidate identify both the governance consequence (ceremony is null and void) and the Bond of Honour consequence (referral to Bond Court).

---

### C-09 Extended Examiner Notes

The WitnessCommittee quorum failure scenario is designed to test whether candidates understand that attestation quorum failure and swap state validity are independent concerns. PENDING and TIMELOCKED swaps are valid and continue to accumulate ClaimProofWindow time regardless of the attestation status. The attestation gap is an evidence and governance problem, not an operational block on swap execution.

Candidates who recommend suspending all swaps pending quorum recovery demonstrate a misunderstanding of the system architecture. Deduct 5 marks from element (d) for this recommendation.

The recovery procedure element (b) should describe the retrospective BridgeAttestation as a complete, LICK-signed record that explicitly annotates the gap period, the quorum failure, and the restoration time. A retrospective BridgeAttestation that does not annotate the gap is not compliant with the evidence standard.

---

### C-10 Extended Examiner Notes

The MAS PS-N02 scenario is the highest-complexity active case, calibrated for post-Module 5 candidates. The examiner should verify that the candidate has correctly identified the two-stage reporting structure: a 24-hour initial notification to MAS, followed by a full incident report within 14 days.

The BridgeIncidentDossier must be countersigned by the Sovereign Auditor before it is submitted to MAS. A dossier that has not been countersigned is not a valid regulatory submission. Candidates who propose submitting an unsigned dossier receive at most 4 of 8 marks for element (c).

The post-incident ADR amendment element is frequently thin in candidate answers. Full credit requires that the candidate identify the specific defect class (BridgeAttestation monitor memory management), propose an ADR amendment to the monitoring architecture (e.g., memory limit enforcement; watchdog restart policy), and specify that the amendment requires Board of Examiners ratification.

---

## Self-Study Facilitation Guide

Faculty facilitating cohort discussions of self-study cases C-11 through C-20 should structure each discussion session as follows:

**Opening (10 minutes).** Each candidate presents a 2-minute summary of their individual analysis, identifying the primary sovereign doctrine constants and regulatory anchors they invoked.

**Cross-examination (20 minutes).** Candidates ask questions of each other's analysis. Faculty facilitators should prompt candidates to challenge state machine assertions and regulatory anchor selections specifically.

**Convergence (15 minutes).** Faculty facilitator identifies the common ground and the key divergences. Documents the cohort's agreed position on the primary doctrinal question in each case.

**Bridge to examination (5 minutes).** Faculty facilitator identifies which active case (C-01 through C-10) is most analogous to the self-study case discussed, and invites candidates to reflect on whether their self-study analysis would translate to an examination context.

---

## Doctrinal Quick Reference for Case Work

| Named primitive | Function |
|---|---|
| ReentrancyGuard | Enforces idempotency on the SwapRefundPath; rejects duplicate refund invocations |
| PartialFillBuffer | Queues partial fill events; monitored at 80% fill alert threshold |
| BridgeCustodyKey | 3-of-5 SSS; controls custody of bridged assets |
| FeeRouter | Routes bridge fees per corridor agreement |
| BridgeAuditBundle | Produced at each BridgeAttestation window close; primary audit evidence |
| SovereignIntervention | 4-of-5 WitnessCommittee quorum; forces terminal state on affected swap |
| WitnessCommittee | Governance body; 5 members; signs attestations and interventions |
| LICK floor | HMAC-SHA256; mandatory minimum signature for all records |
| LICK sovereign ceiling | RSA-4096 HSM; required for terminal state records and dossiers |
| BridgeIncidentDossier | Formal incident record; anchored on KoreChain; 7-year retention |
| BridgeAttestation | 15-minute compaction record; 3-of-5 WitnessCommittee quorum |

---

---

## SwapState Transition Reference for Case Analysis

The following table defines every permitted SwapState transition. Candidates must reference this table when justifying state machine reasoning in active cases.

| From state | Trigger | To state | Terminal |
|---|---|---|---|
| PENDING | KoreNation validates SwapProposal; HTLC published | TIMELOCKED | No |
| PENDING | Validation failure (KYC, whitelist, schema) | REFUNDED | Yes |
| TIMELOCKED | Beneficiary submits valid pre-image within ClaimProofWindow | COMPLETED | Yes |
| TIMELOCKED | ClaimProofWindow expires without valid claim | REFUNDED | Yes |
| TIMELOCKED | SovereignIntervention with 4-of-5 WitnessCommittee quorum | REFUNDED | Yes |
| COMPLETED | None (terminal) | COMPLETED | Yes |
| REFUNDED | None (terminal) | REFUNDED | Yes |

**Examination note.** Any analysis that proposes a transition not in this table is doctrinally invalid and receives zero marks for the state machine element of the case in which it appears.

---

## Service Level Obligation Reference for Case Analysis

The following SLO table defines the latency and duration bounds that candidates must cite when assessing incident severity and remediation timelines.

| Operation class | SLO bound | Breach classification |
|---|---|---|
| Individual write operation (HTLC publish, state transition) | 90 s | Minor if isolated; Moderate if systemic |
| Batch compaction (BridgeAttestation window) | 300 s | Moderate if single gap; Major if repeated |
| SovereignIntervention anchor | 30 s | Critical if exceeded |
| KoreChain anchor cadence | 15 minutes | Major if single miss; Critical if 3 or more consecutive |
| BridgeAttestation gap CASE_OPEN trigger | 60 s | Alert tier 1 |
| BridgeAttestation gap CASE_ELEVATED trigger | 300 s | Alert tier 2 |

Candidates citing an SLO bound that differs from the above values receive zero credit for the SLO element, even if the surrounding analysis is otherwise correct. SLO bounds are sovereign doctrinal constants and are not subject to corridor-level customisation.

---

## Evidence Retention and Record Classification

All records produced by KoreBridge, KoreVault, KoreChain, and KoreNation are subject to the 7-year evidence retention obligation. The following table classifies the primary record types relevant to active case analysis.

| Record | Produced by | Classification | Minimum signature | Retention |
|---|---|---|---|---|
| BridgeAuditBundle | KoreBridge | Primary audit | LICK HMAC-SHA256 | 7 years |
| BridgeAttestation | WitnessCommittee | Primary audit | 3-of-5 WitnessCommittee | 7 years |
| BridgeIncidentDossier | Architect | Incident | RSA-4096 HSM | 7 years |
| SovereignIntervention record | WitnessCommittee | Governance | 4-of-5 WitnessCommittee | 7 years |
| KoreChain anchor transaction | KoreChain | Immutable ledger | KoreChain consensus | 7 years |
| SwapProposal | VASP | Application | VASP LICK signature | 7 years |
| WitnessCommittee quorum log | WitnessCommittee | Governance | 3-of-5 WitnessCommittee | 7 years |
| Key ceremony log | Lead Faculty / HSM | Governance | RSA-4096 HSM | 7 years |

**Note for examiners.** An answer that proposes destroying, overwriting, or truncating any of the above records before the 7-year retention period expires is a Bond of Honour violation. Apply the mandatory 10-mark deduction.

---

## Regulatory Anchor Matrix for Case Analysis

The following matrix maps each regulatory anchor to the operational area it governs and the artefact it requires. Candidates must select and cite the correct anchor for each case element.

| Regulatory anchor | Governing area | Required artefact |
|---|---|---|
| ISO 20022 | pacs.008 originator/beneficiary messaging; FX reference data | KoreNation-validated SwapProposal with conformant pacs.008 payload |
| FATF Rec 16 | Travel Rule: originator name, account, VASP LEI in every payment message | CorridorWhitelist entry with counterparty VASP LEI; FATF Rec 16 payload attached to each SwapProposal |
| MiCAR | Operational resilience; incident reporting to competent authority; ART reserve requirements | BridgeIncidentDossier; competent authority notification letter; reserve reconciliation log |
| MAS PS-N02 | Singapore digital payment token service provider obligations; incident reporting | MAS notification within 24 hours; full report within 14 days; BridgeIncidentDossier countersigned by Sovereign Auditor |
| UK JMLSG | AML/CDD programme; high-risk VASP enhanced due diligence; 12-month KYC refresh | CorridorWhitelist KYC evidence file; enhanced due diligence log; UK JMLSG section citation in BridgeIncidentDossier |

---

## Corridor Topology Reference for Case Analysis

The following corridor identifiers appear in active cases. Candidates must correctly identify the chain type (UTXO, EVM, or native ledger) and its implications for HTLC construction and finality depth.

| Corridor identifier | Chain A type | Chain B type | Finality model | HTLC pre-image hash |
|---|---|---|---|---|
| UTXO:KN:NATIVE | UTXO-based external chain | KoreChain native | Probabilistic; finality depth configurable | SHA-256 |
| EVM:KN:STABLECOIN | EVM-compatible external chain | KoreChain native | Finalisation at EVM block confirmation | SHA-256 |
| EVM:KN:TOKEN | EVM-compatible external chain | KoreChain token layer | Finalisation at EVM block confirmation | SHA-256 |
| EVM:KN:LEGACY | EVM-compatible external chain (deprecated) | KoreChain native | Finalisation at EVM block confirmation | SHA-256 |

**Note.** All corridors use SHA-256 as the HTLC pre-image hash function regardless of chain type. The HTLC hash function is a sovereign doctrinal constant and is not negotiated per corridor.

---

## ClaimProofWindow Bounds Reference

The ClaimProofWindow duration is negotiated at corridor onboarding and anchored in the CorridorWhitelist entry. The following bounds are sovereign doctrinal constants:

- **Minimum:** 1,800 seconds (30 minutes)
- **Maximum:** 604,800 seconds (7 days)

A corridor agreement that specifies a ClaimProofWindow outside these bounds is null and void. The Architect must reject the onboarding request and produce a BridgeIncidentDossier citing the attempted bounds violation.

Candidates who specify a ClaimProofWindow bound that differs from the above values receive zero marks for any case element that depends on that bound.

---

## Marks Distribution Summary -- Active Cases

The following table summarises the total marks available per active case and per domain category.

| Case | Total marks | Security | Compliance | State machine | Governance | Records |
|---|---:|---:|---:|---:|---:|---:|
| C-01 | 40 | 10 | 8 | 8 | 4 | 10 |
| C-02 | 40 | 2 | 16 | 8 | 5 | 9 |
| C-03 | 40 | 2 | 10 | 4 | 6 | 18 |
| C-04 | 40 | 8 | 8 | 8 | 6 | 10 |
| C-05 | 40 | 4 | 4 | 0 | 22 | 10 |
| C-06 | 40 | 0 | 4 | 22 | 4 | 10 |
| C-07 | 40 | 0 | 22 | 10 | 4 | 4 |
| C-08 | 40 | 12 | 10 | 4 | 6 | 8 |
| C-09 | 40 | 0 | 8 | 8 | 24 | 10 |
| C-10 | 40 | 0 | 12 | 0 | 16 | 12 |
| **Total** | **400** | **38** | **102** | **72** | **97** | **101** |

The balance across categories reflects the KN-X-DLT-BAS credential's primary emphasis on compliance and governance. Candidates who concentrate revision on security attack patterns at the expense of compliance and governance frameworks are likely to underperform.

---

## Bond of Honour Obligations in Case Analysis

The Bond of Honour is continuous and absolute for all holders of the KN-X-DLT-BAS credential. Its obligations arise in case analysis contexts as follows.

### Bond of Honour -- Candidate Obligations During Assessment

Candidates must not produce case analyses that:

- Recommend reducing governance quorums below sovereign doctrinal minimums (3-of-5 for WitnessCommittee; 4-of-5 for SovereignIntervention; 3-of-5 for BridgeCustodyKey) without a ratified ADR and Board of Examiners approval.
- Propose destroying, overwriting, or truncating evidence records before the 7-year retention period expires.
- Recommend processing swaps on corridors with lapsed or suspended KYC obligations.
- Propose that a SovereignIntervention record or BridgeIncidentDossier be withheld from the Sovereign Auditor.
- Suggest that LICK signing may be omitted for any record on the grounds of urgency or operational necessity.

Any of the above in a submitted case analysis triggers the mandatory 10-mark Bond of Honour deduction. If the deduction reduces the candidate's total score to below the pass mark, the result is recorded as a Bond of Honour fail, which is distinct from an academic fail and requires a mandatory referral to the Bond Court before a re-sit may be attempted.

### Bond of Honour -- Faculty Obligations During Delivery

Faculty delivering KN-X-DLT-BAS must observe the following Bond of Honour obligations:

- Faculty must not share case answer keys with candidates prior to assessment submission.
- Faculty must not suggest to candidates during active assessment that a particular answer direction will secure higher marks.
- Faculty must refer any suspected Bond of Honour violation by a candidate to the Sovereign Auditor within 24 hours of identification.
- Faculty must not alter submitted candidate work after submission.
- Guest practitioners who are granted access to case materials must sign the Bond of Honour declaration before receiving access. Faculty are responsible for ensuring this is done and for retaining the signed declaration for 7 years.

---

## Active Case Administration Procedures

### Case Assignment

The Lead Faculty assigns active cases to candidates according to the following schedule:

- Cases C-01 through C-04 are available after successful completion of Module 3.
- Cases C-05, C-08, C-09 are available after successful completion of Module 4.
- Cases C-06, C-07 are available after successful completion of Module 2.
- Cases C-10 is available after successful completion of Module 5.

No candidate may attempt a case for which the prerequisite module is not completed. Submissions made in breach of this rule are null and void.

### Marking and Moderation

Each active case is marked by the Lead Faculty. A second marker reviews all cases where the first mark falls within 5 marks of the pass-fail boundary. Disagreements are resolved by the Sovereign Auditor, whose decision is final.

Moderated marks are confirmed in writing to the candidate within 10 working days of submission.

### Appeals

A candidate may appeal a case mark on the grounds of procedural irregularity or arithmetic error. Appeals on the grounds of examiner judgement are not accepted for mark allocation within a rubric element. All appeals must be submitted in writing to the Lead Faculty within 5 working days of mark confirmation.

---

## Doctrinal Constants Attestation -- Examiner Pre-Marking Checklist

Before beginning marking of any active case, the examiner must verify the following doctrinal constants against the candidate submission. Deviations are not discretionary marks adjustments; they result in zero marks for the affected element.

| Constant | Correct value | Examiner action on deviation |
|---|---|---|
| Credential identifier | KN-X-DLT-BAS | Zero marks for any element citing a different credential |
| KoreChain anchoring cadence | 15 minutes | Zero marks for SLO element citing a different cadence |
| LICK floor | HMAC-SHA256 | Zero marks for records element if a weaker scheme is accepted |
| LICK sovereign ceiling | RSA-4096 HSM | Zero marks for records element if a lower-grade scheme is accepted |
| BridgeCustodyKey threshold | 3-of-5 SSS | Zero marks for governance element citing a different threshold |
| WitnessCommittee standard quorum | 3-of-5 | Zero marks for attestation element citing a different quorum |
| SovereignIntervention quorum | 4-of-5 | Zero marks for intervention element citing a different quorum |
| ClaimProofWindow minimum | 1,800 s | Zero marks for any element accepting a shorter window |
| ClaimProofWindow maximum | 604,800 s | Zero marks for any element accepting a longer window |
| Write SLO | 90 s | Zero marks for SLO element citing a different write bound |
| Batch compaction SLO | 300 s | Zero marks for SLO element citing a different compaction bound |
| SovereignIntervention SLO | 30 s | Zero marks for SLO element citing a different intervention bound |
| Evidence retention | 7 years | Zero marks for records element citing a shorter period |
| BridgeInventory drift alert | 0.01% | Zero marks for monitoring element citing a different threshold |
| PartialFillBuffer alert | 80% capacity | Zero marks for monitoring element citing a different threshold |

---

---

## Re-sit and Remediation Policy for Active Cases

A candidate who fails one or more active cases may re-sit under the following conditions.

### First Re-sit

A candidate who fails an active case at first attempt is entitled to one re-sit. The re-sit case is drawn from the same pool as the original assignment and may cover the same or similar doctrine. The re-sit is administered no earlier than 10 working days after the original mark is confirmed. The re-sit case submission window is 48 hours.

### Second Re-sit After Bond of Honour Fail

A candidate who receives a Bond of Honour fail must be cleared by the Bond Court before a re-sit is permitted. The Bond Court process takes a minimum of 30 working days. If the Bond Court finds in the candidate's favour, one re-sit is permitted. If the Bond Court finds against the candidate, no further attempts are permitted for the current cohort enrolment.

### Late Submission Penalties

Late submissions incur a 5-mark penalty per 24-hour period of delay. The maximum late penalty is 25 marks (5 days). Submissions more than 5 working days late are not accepted and are recorded as non-attempts.

---

## Doctrinal Drift Prevention

The sovereign doctrine constants established in this document represent the current ratified state of the KN-X-DLT-BAS credential body of knowledge. Faculty and candidates should note the following.

**Amendment authority.** Any amendment to a sovereign doctrinal constant requires a ratified ADR and explicit approval from the Board of Examiners. No faculty member, examiner, or candidate has authority to interpret a constant as flexible or approximate.

**Currency of this document.** Candidates preparing for examination must verify that they are studying from the version of this document that corresponds to their cohort's enrolment date. Superseded versions of doctrinal constants are not accepted in examination answers even if the candidate can demonstrate that the superseded version was current at some prior time.

**Conflict resolution.** If a candidate believes that a doctrinal constant in this document conflicts with content in the 02-handbook.md, the 03-lab-runbook.md, or the 04-mock-exam.md, they must raise the discrepancy with the Lead Faculty in writing before submitting an examination answer. Candidates who answer based on their own resolution of a perceived conflict, without raising it formally, accept the risk that their resolution is incorrect.

---

## Candidate Preparation Guidance

Candidates approaching active case assessment are advised to review the following materials in sequence before beginning case analysis.

1. **SwapState machine.** Review the complete transition table. For each active case assigned, identify the SwapState the swap occupies at the start of the scenario and trace the transitions that will occur during the scenario.

2. **Named primitives.** For each named primitive in the sovereign doctrine, prepare a one-sentence description of its function and identify at least one failure mode it addresses. Candidates who can do this without reference to notes are well prepared.

3. **Regulatory anchors.** For each regulatory anchor, identify the specific operational obligation it creates and the artefact that satisfies that obligation. Do not rely on general descriptions; examiners require exact anchor names and specific artefact references.

4. **BridgeIncidentDossier structure.** Know the mandatory content of a BridgeIncidentDossier: incident description; affected swap IDs; root cause analysis; remediation plan; regulatory notification log; KoreChain anchor references; WitnessCommittee and Sovereign Auditor countersignature. Cases that require a dossier expect candidates to enumerate these elements.

5. **Bond of Honour implications.** For each case, after completing the operational analysis, review the answer for any implicit recommendation that would violate the Bond of Honour. This is most commonly a failure to escalate, a proposal to omit a record, or a suggestion to reduce a governance threshold.

6. **Time management.** Active cases are expected to require approximately 2 hours each. Candidates who invest fewer than 90 minutes in a case typically produce thin answers that score well below the pass mark. Self-study cases C-11 through C-20 are calibrated for approximately 1 hour each of individual analysis.

---

---

## Cross-Reference to Credential Artefact Suite

This case scenario collection is one of five artefacts in the KN-X-DLT-BAS credential suite. Candidates and faculty should consult the other artefacts as follows.

| Artefact | File | Primary use |
|---|---|---|
| Syllabus | 01-syllabus.md | Module structure; learning outcomes; prerequisite map |
| Handbook | 02-handbook.md | Doctrinal reference; architecture deep-dives; concept dictionary |
| Lab Runbook | 03-lab-runbook.md | Hands-on exercises; pre-flight checklists; examiner rubric |
| Mock Examination | 04-mock-exam.md | Examination practice; MCQ; scenario questions; essay |
| Case Scenarios (this document) | 05-case-scenarios.md | Active case assessment; self-study cases |
| Instructor Guide | 06-instructor-guide.md | Faculty delivery calendar; marking guidance; Bond of Honour escalation |

All artefacts are classified as KN-CM-DLT-BAS-X-001. Any artefact whose document control metadata does not carry this classification identifier should be treated as non-authoritative and must not be used for examination preparation or delivery.

---

## Cohort Engagement Metrics

The following metrics are collected by the Lead Faculty for each cohort and reported to the Board of Examiners at the end of each delivery cycle.

| Metric | Collection method | Reporting frequency |
|---|---|---|
| Case completion rate (active C-01 to C-10) | Portal submission tracking | Per cohort |
| Pass rate per case | Marking records | Per cohort |
| Bond of Honour deduction incidence | Marking records | Per cohort |
| Bond of Honour fail incidence | Bond Court referral log | Per cohort |
| Self-study case discussion attendance | Faculty attendance log | Per cohort |
| Re-sit rate | Examination administration records | Per cohort |
| Doctrinal constant error rate | Marking records (annotated deviations) | Per cohort |

The Board of Examiners reviews cohort metrics to identify systemic gaps in candidate preparation and, where necessary, commissions amendments to the credential artefact suite.

---

---

## Faculty Pre-Delivery Attestation

Prior to delivering any session in which active cases are discussed or assigned, the Lead Faculty must confirm the following in writing to the Sovereign Auditor:

- The version of this document in use matches the cohort's enrolment record.
- All case answer keys have been stored in the secured faculty portal and have not been shared with candidates.
- All faculty members and guest practitioners with access to case materials have signed the Bond of Honour declaration.
- Any anomalies identified in the previous cohort's marking have been reviewed and addressed.

This attestation must itself be LICK-signed and retained for 7 years alongside the cohort record.

---

## Amendment Record

| Version | Author | Changes | Date |
|---|---|---|---|
| 1.0 | KoreNet Academy | Initial issue | 2025-01-01 |
| 1.1 | KoreNet Academy | Self-study cases C-11--C-20; submission guidance; faculty table | 2025-04-01 |

---
*Document class: KN-X-DLT-BAS Case Scenarios | Classification: Candidate Facing | KN-CM-DLT-BAS-X-001*
