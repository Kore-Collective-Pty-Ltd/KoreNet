# KoreChain-DLT — Bridge & Atomic Swap — Architect (KN-X-DLT-BAS) — Mock Examination

## Examination Governance

**Credential:** KN-X-DLT-BAS
**Reference:** KN-CM-DLT-BAS-X-001
**Duration:** 4 hours (240 minutes)
**Total marks:** 200
**Pass mark:** 130 (65%)
**Permitted materials:** KN-X-DLT-BAS Handbook (Appendix F — Doctrinal Constants Reference Card only); no other references permitted.

---

## Abstract

This examination assesses whether the candidate holds the architectural knowledge, doctrinal fluency, and regulatory-anchor reasoning required for the `KN-X-DLT-BAS` credential. It comprises four sections: Section A (multiple choice), Section B (design scenarios), Section C (artefact inspection), and Section D (architectural essay). All sections are mandatory.

The Bond of Honour is continuous and absolute throughout the examination. Impersonation, impermissible reference use, and communication between candidates during the examination are Bond of Honour violations and are referred immediately to the Bond Court.

---

## Mark Summary

| Section | Title | Questions | Marks |
|---|---|---|---:|
| A | Short answer — multiple choice | 20 × 3 marks | 60 |
| B | Design scenarios | 3 scenarios | 72 |
| C | Artefact inspection | 3 inspections × 10 marks | 30 |
| D | Architectural essay | 1 essay | 38 |
| **Total** | | | **200** |

---

## Section A — Short Answer (Multiple Choice)

*Instructions.* For each question, select the single best answer. Each question carries 3 marks. No partial marks are awarded in Section A. No marks are deducted for incorrect answers.

---

**A-01.** The KN-X-DLT-BAS SwapState machine has four states. Which of the following is NOT a valid SwapState?

A. PENDING
B. PROCESSING
C. TIMELOCKED
D. REFUNDED

*(Correct: B — PROCESSING is not a SwapState; the four states are PENDING, TIMELOCKED, COMPLETED, REFUNDED.)*

---

**A-02.** The hash function required for all KoreBridge HTLC constructions is:

A. SHA-3 (Keccak)
B. BLAKE2b
C. SHA-256
D. RIPEMD-160

*(Correct: C — SHA-256 is the sole permitted HTLC hash function per ADR-BAS-001.)*

---

**A-03.** The BridgeCustodyKey threshold scheme is:

A. 2-of-3 Shamir Secret Sharing
B. 3-of-5 Shamir Secret Sharing
C. 4-of-7 Shamir Secret Sharing
D. 1-of-1 HSM

*(Correct: B — 3-of-5 SSS per ADR-BAS-003.)*

---

**A-04.** The Priority Anchor SLO for a SovereignIntervention record is:

A. 15 seconds
B. 30 seconds
C. 60 seconds
D. 90 seconds

*(Correct: B — 30 seconds per ADR-BAS-006.)*

---

**A-05.** KoreChain compaction runs at a cadence of:

A. Every 5 minutes
B. Every 10 minutes
C. Every 15 minutes
D. Every 30 minutes

*(Correct: C — every 15 minutes per the KoreNet Chain Standard.)*

---

**A-06.** The sovereign evidence retention period is:

A. 3 years
B. 5 years
C. 7 years
D. Indefinite

*(Correct: C — 7 years per the KoreNet Sovereign Evidence Standard.)*

---

**A-07.** The LICK floor algorithm is:

A. RSA-4096
B. AES-256 GCM
C. HMAC-SHA256
D. ECDSA

*(Correct: C — HMAC-SHA256 is the LICK floor; RSA-4096 HSM is the sovereign ceiling.)*

---

**A-08.** A CorridorWhitelist entry may be activated after:

A. KoreNation gateway approval only
B. Architect countersignature only
C. Architect countersignature, Sovereign Auditor review, and Corridor Chamber ratification
D. Board of Examiners approval only

*(Correct: C — all three parties must sign and ratify per corridor onboarding doctrine.)*

---

**A-09.** The standard WitnessCommittee quorum for a claim attestation is:

A. 1 of 5
B. 2 of 5
C. 3 of 5
D. 4 of 5

*(Correct: C — 3 of 5 for standard quorum; 4 of 5 for SovereignIntervention.)*

---

**A-10.** The ClaimProofWindow minimum per ADR-BAS-005 is:

A. 600 seconds
B. 900 seconds
C. 1,800 seconds
D. 3,600 seconds

*(Correct: C — 1,800 seconds (30 minutes).)*

---

**A-11.** The ClaimProofWindow maximum per ADR-BAS-005 is:

A. 86,400 seconds
B. 259,200 seconds
C. 432,000 seconds
D. 604,800 seconds

*(Correct: D — 604,800 seconds (7 days).)*

---

**A-12.** A BridgeAttestation gap exceeding which threshold triggers a CASE_ELEVATED in Sentinel?

A. 30 seconds
B. 60 seconds
C. 120 seconds
D. 300 seconds

*(Correct: D — 300 seconds for CASE_ELEVATED; 60 seconds for CASE_OPEN.)*

---

**A-13.** The PartialFillBuffer fill alert threshold is:

A. 60% capacity
B. 70% capacity
C. 80% capacity
D. 90% capacity

*(Correct: C — 80% capacity per ADR-BAS-004.)*

---

**A-14.** Which regulatory anchor governs originator and beneficiary VASP Travel Rule identification requirements in the `KN-X-DLT-BAS` compliance architecture?

A. ISO 20022
B. FATF Rec 16
C. MiCAR
D. MAS PS-N02

*(Correct: B — FATF Rec 16.)*

---

**A-15.** Which named primitive prevents double-claim on the SwapRefundPath?

A. PartialFillBuffer
B. BridgeCustodyKey
C. ReentrancyGuard
D. FeeRouter

*(Correct: C — ReentrancyGuard enforces idempotency on the SwapRefundPath.)*

---

**A-16.** The BridgeInventory drift alert threshold is:

A. 0.001%
B. 0.01%
C. 0.1%
D. 1%

*(Correct: B — 0.01% per KoreBridge Sentinel configuration.)*

---

**A-17.** A BridgeIncidentDossier classified as regulatory-significant must be reported to the Sovereign Auditor within:

A. 1 hour of opening
B. 2 hours of opening
C. 4 hours of opening
D. 24 hours of opening

*(Correct: C — 4 hours per the KoreNet Incident Standard.)*

---

**A-18.** The hub-and-spoke topology of the Bridge & Atomic Swap stack uses which component as the central hub?

A. KoreBridge
B. KoreVault
C. KoreNation
D. KoreChain

*(Correct: D — KoreChain is the central hub; all evidence flows through KoreChain.)*

---

**A-19.** A `KN-X-DLT-BAS` ADR proposing a change to the HTLC hash function requires ratification by:

A. Lead Faculty alone
B. Sovereign Auditor alone
C. Board of Examiners
D. Academy Registrar

*(Correct: C — all ADR amendments to doctrinal constants require Board of Examiners ratification.)*

---

**A-20.** Which of the following is a terminal state in the SwapState machine?

A. PENDING only
B. TIMELOCKED only
C. COMPLETED and REFUNDED
D. All four states

*(Correct: C — COMPLETED and REFUNDED are terminal; PENDING and TIMELOCKED are transient.)*

---

## Section B — Design Scenarios

*Instructions.* Answer all three scenarios. Scenarios are independent of one another. Mark allocations are shown. Justify all design recommendations with reference to sovereign doctrine, named primitives, and at least one regulatory anchor per recommendation.

---

### B-01 — Corridor Onboarding Design (24 marks)

**Scenario.** KoreNet Academy is onboarding a new corridor connecting a UTXO-based external chain (call it ChainX) to KoreChain for a base-asset bridge: `CHAINX:KN:BASE`. ChainX uses UTXO-based script HTLCs with native SHA-256 support. Its published chain reorganisation statistics show a maximum observed reorganisation depth of 4 blocks. The counterparty is a FATF-registered VASP in a jurisdiction requiring JMLSG-compliant KYC.

**Question 1 (8 marks).** Specify the finality confirmation depth for ChainX and justify it. Identify the sovereign doctrine requirement this satisfies and the ADR entry you would create to record this decision.

**Question 2 (8 marks).** Describe the HTLC script construction approach for a UTXO chain and how the Architect verifies SHA-256 compatibility during the adapter review. Identify the document that records the review outcome.

**Question 3 (8 marks).** Specify the KYC review cadence and FATF Rec 16 workflow for the `CHAINX:KN:BASE` corridor, with reference to the CorridorWhitelist schema and the KoreNation gateway compliance architecture. Identify the regulatory anchors satisfied.

**Examiner marking guidance — B-01.**
- Q1: Accept any depth ≥ 6 (conservative threshold for max-4 observed); credit ADR reference; credit doctrine citation (ADR-BAS-001 class process). Deduct 4 marks if finality depth not justified. Deduct 2 marks if no ADR reference.
- Q2: Credit description of P2SH/P2WSH HTLC script; credit Architect adapter review; credit corridor onboarding dossier as the recording document. Deduct 3 marks if SHA-256 verification step omitted.
- Q3: Credit JMLSG cadence (quarterly minimum); credit FATF Rec 16 payload schema; credit CorridorWhitelist entry design; must reference both FATF Rec 16 and UK JMLSG anchors for full marks.

---

### B-02 — SovereignIntervention Design (24 marks)

**Scenario.** A TIMELOCKED swap on the `EVM:KN:TOKEN` corridor has been flagged by SwapTelemetry: the pre-image hash in the HTLC was found to be identical to one used in a previous (already COMPLETED) swap. This indicates a potential pre-image reuse attack. The swap is currently in TIMELOCKED state with 40% of the ClaimProofWindow remaining.

**Question 1 (8 marks).** Describe the full SovereignIntervention invocation procedure required to force the swap to REFUNDED. Identify all records that must be produced and the evidence artefacts that form the BridgeIncidentDossier for this incident.

**Question 2 (8 marks).** Explain the defending disciplines that should have prevented this situation (pre-image reuse) from arising. Identify the named primitives, design patterns, and doctrinal standards involved.

**Question 3 (8 marks).** Following the intervention, describe the threat model update the Architect must produce. Identify the STRIDE category of this attack, the affected asset, and the remediation design decision the Architect must document as an ADR amendment or new ADR.

**Examiner marking guidance — B-02.**
- Q1: Must include BridgeIncidentDossier, 4-of-5 WitnessCommittee quorum, Priority Anchor (30 s SLO), terminal state REFUNDED, KoreChain anchor record. Deduct 4 marks if quorum size incorrect. Deduct 3 marks if Priority Anchor SLO not referenced.
- Q2: Credit LICK-signed pre-image custody; HSM pre-image storage; uniqueness check at HTLC submission; ReentrancyGuard context. Deduct 3 marks if no primitive named.
- Q3: STRIDE category is Tampering (pre-image manipulation) or Spoofing (reuse for different swap claim); affected asset is pre-image; remediation: uniqueness enforcement at KoreBridge gateway. Credit ADR amendment or new ADR designation. Deduct 4 marks if no STRIDE analysis.

---

### B-03 — BridgeAttestation Gap Incident (24 marks)

**Scenario.** At 14:32 UTC on a Monday, SwapTelemetry reports that no BridgeAttestation record has been anchored on KoreChain since 14:01 UTC — a gap of 31 minutes. The CASE_ELEVATED alert fired at 14:06 UTC (5-minute grace) and has been escalating. Three swaps completed during the gap period. One of the three is a corridor covered by a MAS PS-N02-regulated counterparty.

**Question 1 (8 marks).** Describe the immediate triage procedure: which systems to check, which commands to run, and which personnel to notify. Identify the initial evidence records the Architect must secure before any remediation action.

**Question 2 (8 marks).** Explain how the Architect determines whether the three swaps that completed during the gap period are evidentially complete. Describe the retrospective attestation procedure and the evidence artefacts it produces.

**Question 3 (8 marks).** For the MAS PS-N02-regulated counterparty swap, describe the regulatory notification obligations, the timeline, and the compliance artefact the Architect must prepare.

**Examiner marking guidance — B-03.**
- Q1: Check KoreChain anchor service health; check BridgeAttestation monitor logs; notify Lead Faculty and Sovereign Auditor (CASE_ELEVATED protocol); secure Sentinel CASE record and the most recent attestation record before the gap. Deduct 4 marks if Sovereign Auditor notification omitted.
- Q2: For each of the three swaps: verify HTLC records were anchored individually even if BridgeAttestation compaction failed; run retrospective compaction; produce gap-covering BridgeAttestation record with notation; anchor within 300 s SLO. Deduct 3 marks if retrospective attestation artefact not described.
- Q3: MAS PS-N02: regulatory-significant incident; 4-hour Sovereign Auditor notification; MAS PS-N02-formatted incident report; reference BridgeIncidentDossier. Must cite MAS PS-N02 anchor. Deduct 4 marks if MAS PS-N02 anchor not named.

---

## Section C — Artefact Inspection

*Instructions.* Each inspection presents a JSON record excerpt. Identify all errors, omissions, and doctrinal violations. Each inspection carries 10 marks (1 mark per valid finding, up to the 10-mark ceiling; no negative marks).

---

### C-01 — SwapProposal Record Inspection

**Record presented:**

```json
{
  "swap_id": "7f3a1c2e-...",
  "corridor_ref": "EVM:KN:TOKEN",
  "amount": 150,
  "htlc_hash": "a3f7b...(32 hex chars)...",
  "claim_proof_window_s": 500,
  "originator_vasp_id": "",
  "beneficiary_vasp_id": "VASPDESTXX",
  "swap_state": "PENDING",
  "lick_layer": "floor",
  "lick_signature": "abc123...",
  "anchor_tx_id": null
}
```

**Examiner answer key — C-01 (10 possible findings):**
1. `htlc_hash` is 32 hex characters (16 bytes); SHA-256 produces a 64-character hex hash (32 bytes) — hash is truncated/invalid.
2. `claim_proof_window_s` is 500 seconds — below the ADR-BAS-005 minimum of 1,800 seconds; record is invalid.
3. `originator_vasp_id` is empty — FATF Rec 16 requires originator VASP identification; this is a compliance failure.
4. `anchor_tx_id` is null for a record in `PENDING` state — acceptable in PENDING; not a violation. *(Do not credit this as a finding.)*
5. `lick_layer` is `floor` (HMAC-SHA256) — acceptable for operational records; not a violation unless the record class requires sovereign layer.
6. Travel Rule payload fields (`originator_name`, `originator_account`, `beneficiary_name`) are entirely absent — FATF Rec 16 violation.
7. No `corridor_whitelist_status` field — mandatory validation field absent.
8. No `fee_router_ref` field — FeeRouter reference mandatory in submitted proposals.
9. No `candidate_id` or `operator_id` field — identity attribution missing.
10. No `submission_ts` timestamp — mandatory for evidence chain ordering.

---

### C-02 — BridgeAttestation Record Inspection

**Record presented:**

```json
{
  "attestation_id": "att-0082",
  "attestation_ts": "2025-03-15T09:45:00Z",
  "inventory_snapshot_hash": "e8f1...",
  "anchor_tx_id": "kc-txn-0041",
  "anchor_ts": "2025-03-15T09:47:30Z",
  "drift_percentage": 0.00,
  "verification_result": "clean",
  "prior_attestation_id": "att-0081",
  "prior_attestation_ts": "2025-03-15T09:10:00Z"
}
```

**Examiner answer key — C-02 (10 possible findings):**
1. Gap between `prior_attestation_ts` (09:10) and current `attestation_ts` (09:45) is 35 minutes — exceeds the 15-minute anchoring cadence; a gap alert should have fired.
2. `anchor_ts` minus `attestation_ts` = 150 seconds — exceeds the 90-second write operation SLO; SLO breach.
3. No `lick_signature` field — BridgeAttestation records must be LICK-signed.
4. No `lick_key_id` field — signing authority not identified.
5. No `corridor_scope` field — attestation should specify which corridors are in scope.
6. No `swap_count` field — the number of swaps covered in the attestation window is a mandatory audit field.
7. No `fee_router_included` flag — fee distribution events must be included and flagged.
8. `drift_percentage` is 0.00 — acceptable value; not a violation.
9. `verification_result` is `clean` — acceptable; consistent with drift 0.00; not a violation.
10. `anchor_tx_id` is present — acceptable; no finding.
*(Examiners may also credit: the gap likely triggered a CASE_ELEVATED (>300 s) which is not referenced in the record; the SLO breach is not self-reported.)*

---

### C-03 — BridgeIncidentDossier Record Inspection

**Record presented:**

```json
{
  "dossier_id": "INC-2025-0041",
  "opened_ts": "2025-04-10T16:00:00Z",
  "classification": "operational_failure",
  "affected_swaps": ["swap-0881"],
  "affected_corridors": ["EVM:KN:TOKEN"],
  "description": "BridgeAttestation gap detected.",
  "wc_review_count": 2,
  "anchor_tx_id": null,
  "closing_determination": null
}
```

**Examiner answer key — C-03 (10 possible findings):**
1. `anchor_tx_id` is null — BridgeIncidentDossier must be anchored on KoreChain within 24 hours of opening; unanchored dossier is non-compliant.
2. `wc_review_count` is 2 — fewer than the required 3-of-5 WitnessCommittee review signatures for a dossier.
3. No `root_cause` field — mandatory field for a dossier describing an operational failure.
4. No `remediation_actions` field — mandatory; each action requires an owner and a deadline.
5. No `reporter_id` field — opening authority must be identified.
6. No `regulatory_significance` flag — required to determine whether Sovereign Auditor notification is due.
7. `description` is extremely brief — "BridgeAttestation gap detected" does not meet the mandatory detail level; the gap duration, corridors affected, and swaps in-flight must be documented.
8. No `fatf_rec16_impact_assessment` field — required where affected swaps include FATF-regulated counterparties.
9. `closing_determination` is null — acceptable if the dossier is still open; not a violation if the dossier was recently opened.
10. No `lick_signature` field — dossiers must be LICK-signed by the opening authority at sovereign layer.

---

## Section D — Architectural Essay

*Instructions.* Answer the following question in continuous prose. Your answer should demonstrate sovereign institutional reasoning, doctrinal fluency, and regulatory-anchor mapping. No bullet-point-only answers are accepted. Minimum 600 words. Maximum 1,200 words. 38 marks.

---

### D-01 — Architect's Obligation in Threshold Scheme Selection (38 marks)

**Question.** The `KN-X-DLT-BAS` credential includes a reserved decision: the selection of threshold parameters for the BridgeCustodyKey custody scheme. The current doctrine specifies 3-of-5 Shamir Secret Sharing with RSA-4096 HSM custody per share.

A new member of the KoreNet sovereign engineering team proposes replacing the current scheme with a 2-of-3 threshold ECDSA multi-party computation approach on the grounds that it eliminates key reconstruction entirely (the key never exists in assembled form), reduces key ceremony complexity, and has been deployed successfully in a number of commercial cross-chain bridges.

As the `KN-X-DLT-BAS` Architect, write a formal evaluation of this proposal. Your evaluation must:
1. Identify the sovereign doctrine process that governs any change to a doctrinal constant of this class.
2. Assess the technical merits and risks of the proposal.
3. Map the implications of the change to at least two regulatory anchors.
4. State whether you would support or oppose the proposal in its current form, with specific conditions or modifications you would require before supporting it.
5. Describe the formal record-keeping obligations that arise regardless of your conclusion.

**Examiner marking guidance — D-01.**

Full marks (38) require demonstration of all five elements at the following quality levels:

| Element | Max marks | Pass threshold |
|---|---:|---:|
| Sovereign doctrine process identified correctly (Board-ratified ADR amendment; ADR-BAS-003 class) | 8 | 5 |
| Technical assessment: SSS vs threshold ECDSA merits and risks (HSM compatibility; chain-agnosticism; key reconstruction risk; implementation complexity; quorum depth reduction 3-of-5 to 2-of-3) | 10 | 6 |
| Regulatory anchor mapping: at least two anchors (MiCAR custody architecture; FATF Rec 16 VASP key governance) | 8 | 5 |
| Clear position with specific conditions (e.g., require 3-of-5 quorum not 2-of-3; require HSM-native implementation; require annual red-team review) | 7 | 4 |
| Record-keeping obligations: ADR draft; threat model update; Board of Examiners submission; WitnessCommittee governance framework update | 5 | 3 |

Common deductions:
- Accepting the proposal without requiring Board ratification: −8 marks.
- Failing to name MiCAR as an anchor: −4 marks.
- Conflating threshold ECDSA with SSS: −3 marks.
- No specific conditions for acceptance: −4 marks.

---

## Appendix — Examination Administration

### Invigilation

This examination is conducted under live invigilation. All candidate KoreID credentials are verified before the examination begins. Candidates who are unable to verify their KoreID are not permitted to sit.

### Time allocation guidance

| Section | Marks | Recommended time |
|---|---:|---|
| A | 60 | 35 minutes |
| B | 72 | 100 minutes |
| C | 30 | 40 minutes |
| D | 38 | 55 minutes |
| Review | — | 10 minutes |
| **Total** | **200** | **240 minutes** |

### Post-examination procedure

Examination papers are collected by the Lead Invigilator. Candidates receive their results within 10 business days. Results are countersigned by the Lead Faculty and the Sovereign Auditor before release. Results records are anchored on KoreChain within 24 hours of authorisation.

---
*Document class: KN-X-DLT-BAS Mock Examination | Classification: Candidate Facing | Credential pack: KN-CM-DLT-BAS-X-001 | Maintained by: Board of Examiners, KoreNet Academy*

---

## Supplementary Section A — Extended Short Answer

*This section contains ten additional short-answer questions for use in the full-length variant of the examination. Marks and instructions are identical to Section A.*

---

**A-21.** A swap candidate proposes a ClaimProofWindow of 900,000 seconds (approximately 10.4 days). The Architect rejects this. The correct grounds for rejection are:

A. The value must be a round number of hours.
B. The value exceeds the maximum ClaimProofWindow of 604,800 seconds.
C. Only TIMELOCKED swaps may specify a ClaimProofWindow.
D. The hash algorithm is incompatible with that window duration.

*(Correct: B — 900,000 s exceeds the 604,800 s ADR-BAS-005 ceiling.)*

---

**A-22.** SwapTelemetry reports that the PartialFillBuffer is at 82% capacity. The correct Sentinel response is:

A. Ignore — no threshold has been crossed.
B. File a CASE_OPEN only if the buffer remains above 80% for more than 24 hours.
C. Raise a CASE_OPEN immediately; notify the Lead Architect.
D. Raise a CASE_ELEVATED immediately; halt all swaps.

*(Correct: C — 80% capacity triggers an immediate CASE_OPEN per ADR-BAS-004.)*

---

**A-23.** The ISO 20022 pacs.008 message class is used for:

A. FX trade confirmations.
B. Customer credit transfer initiation in cross-border payment flows.
C. Regulatory audit log delivery.
D. Correspondent bank settlement netting.

*(Correct: B — pacs.008 is the FI-to-FI customer credit transfer message.)*

---

**A-24.** Under MiCAR, a crypto-asset service provider operating a cross-chain bridge service must maintain custody architecture documentation that is:

A. Proprietary and never disclosed to regulators.
B. Annually reviewed, available to the competent authority on request.
C. Published in full on the provider's public website.
D. Certified by an external auditor every 3 months.

*(Correct: B — MiCAR requires custody architecture documentation to be available to the competent authority.)*

---

**A-25.** The BridgeAuditBundle is produced:

A. Only upon request from the Sovereign Auditor.
B. At the conclusion of each BridgeAttestation window.
C. Once per calendar year.
D. Only when a BridgeIncidentDossier is opened.

*(Correct: B — BridgeAuditBundle is produced at every BridgeAttestation window close.)*

---

**A-26.** Under the KoreNation compliance architecture, a new counterparty VASP must be KYC-reviewed before:

A. The corridor is added to the CorridorWhitelist.
B. The corridor achieves COMPLETED swap status.
C. The WitnessCommittee receives any attestation from that corridor.
D. The FeeRouter is calibrated for that corridor.

*(Correct: A — KYC review must precede CorridorWhitelist activation.)*

---

**A-27.** The ReentrancyGuard primitive enforces:

A. Chronological ordering of SwapState transitions.
B. Idempotency of the refund path; duplicate refund invocations are rejected.
C. Minimum ClaimProofWindow enforcement.
D. Pre-image uniqueness across all corridors.

*(Correct: B — ReentrancyGuard enforces idempotency on the refund path.)*

---

**A-28.** The SovereignIntervention quorum for forcing a terminal state transition is:

A. 2 of 5 WitnessCommittee members.
B. 3 of 5 WitnessCommittee members.
C. 4 of 5 WitnessCommittee members.
D. All 5 WitnessCommittee members.

*(Correct: C — 4 of 5 for SovereignIntervention.)*

---

**A-29.** The maximum elapsed time from identification of a SovereignIntervention trigger event to the Priority Anchor being confirmed on KoreChain is:

A. 15 seconds
B. 30 seconds
C. 60 seconds
D. 120 seconds

*(Correct: B — 30-second Priority Anchor SLO per ADR-BAS-006.)*

---

**A-30.** The BridgeCustodyKey shares are held by which entity type?

A. External commercial custodians
B. The counterparty VASPs
C. The WitnessCommittee members individually
D. KoreNation exclusively

*(Correct: C — each WitnessCommittee member holds one SSS share; 3-of-5 suffice to reconstruct.)*

---

## Examiner Calibration Notes

### Section A — Common MCQ Errors

The following misidentifications are frequently observed in practice examinations and should be marked as incorrect without partial credit:

1. Candidates who select SHA-3 for A-02 are demonstrating unfamiliarity with the ADR-BAS-001 hash function specification; this is a doctrinal knowledge gap.
2. Candidates who misidentify the ClaimProofWindow minimum as 900 seconds rather than 1,800 seconds have likely conflated two configuration parameters; the examiner should annotate this for cohort feedback.
3. The distinction between standard WitnessCommittee quorum (3-of-5) and SovereignIntervention quorum (4-of-5) is tested in A-09 and A-28 respectively; candidates who select the same value for both questions should be flagged for doctrinal review.

---

### Section B — Scenario Answer Standards

Scenario answers that include no regulatory anchor references receive a maximum of 60% of available marks for that question, regardless of technical accuracy. This rule applies uniformly and cannot be waived by the Lead Faculty without Board of Examiners approval.

Scenario answers that correctly identify the relevant ADR by designation (ADR-BAS-001 through ADR-BAS-006) receive a 1-mark quality credit per correct citation, applied within the ceiling for the question. Examiners are instructed to log all ADR citation credits in the per-candidate marking record.

---

### Section C — Artefact Inspection Standards

Candidates are not expected to identify exactly ten findings per inspection; the mark ceiling is 10, but there may be more than ten possible findings in each record. Examiners using these keys should apply them as guidance; any defensible finding that cites a specific sovereign doctrine, named primitive, or regulatory anchor is creditable. Vague findings ("the record looks incomplete") carry no marks.

---

### Document Control — Mock Examination

| Version | Author | Changes | Date |
|---|---|---|---|
| 1.0 | Board of Examiners | Initial issue | 2025-01-01 |
| 1.1 | Board of Examiners | Added supplementary A-21–A-30; examiner calibration notes | 2025-04-01 |

*All amendments to this examination paper must be ratified by the Board of Examiners and countersigned by the Sovereign Auditor before the revised paper is released to invigilators.*

---
*End of KN-X-DLT-BAS Mock Examination (KN-CM-DLT-BAS-X-001)*

---

## Supplementary Examiner Reference — Doctrinal Constants Quick Card

The following constants are reproduced for examiner use during marking. They are also the values provided to candidates on the permitted Reference Card (Appendix F of the Handbook).

| Constant | Value |
|---|---|
| HTLC hash function | SHA-256 |
| LICK floor | HMAC-SHA256 |
| LICK sovereign ceiling | RSA-4096 HSM |
| BridgeCustodyKey scheme | 3-of-5 Shamir Secret Sharing |
| WitnessCommittee standard quorum | 3 of 5 |
| WitnessCommittee SovereignIntervention quorum | 4 of 5 |
| ClaimProofWindow minimum | 1,800 seconds |
| ClaimProofWindow maximum | 604,800 seconds |
| KoreChain compaction cadence | every 15 minutes |
| Write operation SLO | 90 seconds |
| Batch compaction SLO | 300 seconds |
| Priority Anchor SLO | 30 seconds |
| BridgeInventory drift alert | 0.01% |
| BridgeAttestation gap alert (CASE_OPEN) | 60 seconds |
| BridgeAttestation gap alert (CASE_ELEVATED) | 300 seconds |
| PartialFillBuffer fill alert | 80% capacity |
| Evidence retention | 7 years |
| SwapState machine states | PENDING, TIMELOCKED, COMPLETED, REFUNDED |
| SwapState terminal states | COMPLETED, REFUNDED |
| Regulatory anchors | ISO 20022, FATF Rec 16, MiCAR, MAS PS-N02, UK JMLSG |
| BridgeIncidentDossier Sovereign Auditor notification | 4 hours from opening |
| Results release SLA | 10 business days |

---

## Supplementary Candidate Guidance — Approaching Section D

Candidates are advised that Section D answers are assessed against the following dimensions in addition to technical content:

**Sovereign institutional tone.** The answer should read as a formal written evaluation produced by a credentialled Architect. First-person singular is acceptable; however, colloquial language, rhetorical questions, and bullet-point-only structures are penalised at the examiner's discretion up to 5 marks.

**Doctrinal citation accuracy.** Where candidates name ADRs, primitives, or regulatory anchors, the names must be exact. Paraphrasing doctrinal constant names (e.g., "the guard against reentrancy" rather than "ReentrancyGuard") is not penalised in substance, but precision is a positive quality indicator that examiners may credit within question ceilings.

**Regulatory anchor breadth.** Candidates who cite only one regulatory anchor where two or more are relevant will be limited to 80% of available marks for the anchor-mapping element.

**Structured position.** A Section D answer that fails to state a clear position (support, oppose, or conditional support with enumerated conditions) will receive at most 50% of the marks allocated to the position element.

---

## Academic Integrity Declaration

By submitting this examination paper, the candidate affirms that:

1. All work presented is entirely their own.
2. No impermissible reference material was used during the examination.
3. No communication with other candidates took place during the examination.
4. The Bond of Honour was observed in full.

Violation of any of these obligations constitutes a Bond of Honour breach and is referred immediately to the Bond Court. The Bond Court may impose any sanction up to and including permanent revocation of all KoreNet credentials held by the candidate.

---
*End of document — KN-X-DLT-BAS Mock Examination | KN-CM-DLT-BAS-X-001*
