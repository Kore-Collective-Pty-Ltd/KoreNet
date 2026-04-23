# KoreChain-DLT - Bridge & Atomic Swap - Sovereign Auditor (KN-SA-DLT-BAS) - Laboratory Corridor Runbook

## 1. Abstract

This laboratory runbook is the sovereign procedural companion to the Bridge & Atomic Swap Sovereign Auditor credential. It defines the sandbox or orientation topology, the pre-flight checks, the required exercises, the invariants that bind every sitting, the incident doctrine used when the corridor goes off-nominal, and the scoring logic by which the faculty marks the practical component.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.

## 3. Corridor Topology

The issued training environment is `corridor:sandbox:bridge-atomic-swap:sovereign-auditor`. Candidates receive a KoreID training persona, a faculty-issued signing handle, a bounded evidence workspace, and access only to the modules listed in the curriculum for this track. Reset discipline follows the Academy rule: evidence survives, mutable working state does not.

## 4. Pre-Flight Checklist

1. Verify KoreBridge is reachable and its evidence surfaces are current.
2. Verify KoreVault is reachable and its evidence surfaces are current.
3. Verify KoreChain is reachable and its evidence surfaces are current.
4. Verify KoreNation (corridor plane) is reachable and its evidence surfaces are current.
5. Verify KoreBridge is reachable and its evidence surfaces are current.
6. Verify KoreVault is reachable and its evidence surfaces are current.
7. Verify KoreChain is reachable and its evidence surfaces are current.
8. Verify KoreNation (corridor plane) is reachable and its evidence surfaces are current.
9. Verify KoreBridge is reachable and its evidence surfaces are current.
10. Verify KoreVault is reachable and its evidence surfaces are current.
11. Verify KoreChain is reachable and its evidence surfaces are current.
12. Verify KoreNation (corridor plane) is reachable and its evidence surfaces are current.
13. Verify KoreBridge is reachable and its evidence surfaces are current.
14. Verify KoreVault is reachable and its evidence surfaces are current.
15. Verify KoreChain is reachable and its evidence surfaces are current.

## 5. Lab Exercises

### 5.1 L-01 - HTLC

Outcome mapping: `LO-BAS-SA-01`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreBridge` evidence surface are active and attributable.

Objective: inspect or operate `HTLC` in `KoreBridge` and show why the following concept description matters in practice: Hashed time-locked contract governing an atomic swap..

Procedure:

1. Open the issued corridor or workshop lane for `KoreBridge`.
2. Retrieve the signed identifier or evidence reference for `HTLC`.
3. Compare observed state against the doctrinal pillar 'HTLC construction and sovereign time-bounds.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `HTLC` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 38 minutes.
### 5.2 L-02 - SwapProposal

Outcome mapping: `LO-BAS-SA-02`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreVault` evidence surface are active and attributable.

Objective: inspect or operate `SwapProposal` in `KoreVault` and show why the following concept description matters in practice: Originator proposal describing both legs and expiry..

Procedure:

1. Open the issued corridor or workshop lane for `KoreVault`.
2. Retrieve the signed identifier or evidence reference for `SwapProposal`.
3. Compare observed state against the doctrinal pillar 'Bridge custody keys under threshold cryptography.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `SwapProposal` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 41 minutes.
### 5.3 L-03 - BridgeCustodyKey

Outcome mapping: `LO-BAS-SA-03`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `BridgeCustodyKey` in `KoreChain` and show why the following concept description matters in practice: Threshold-signed custody key holding bridge inventory..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `BridgeCustodyKey`.
3. Compare observed state against the doctrinal pillar 'Atomic swap lifecycle — propose, fund, claim, refund.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `BridgeCustodyKey` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 44 minutes.
### 5.4 L-04 - ClaimProofWindow

Outcome mapping: `LO-BAS-SA-04`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreNation (corridor plane)` evidence surface are active and attributable.

Objective: inspect or operate `ClaimProofWindow` in `KoreNation (corridor plane)` and show why the following concept description matters in practice: Window within which claim proofs must be presented..

Procedure:

1. Open the issued corridor or workshop lane for `KoreNation (corridor plane)`.
2. Retrieve the signed identifier or evidence reference for `ClaimProofWindow`.
3. Compare observed state against the doctrinal pillar 'Bridge observability — flows, inventory, drift.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ClaimProofWindow` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 47 minutes.
### 5.5 L-05 - ReentrancyGuard

Outcome mapping: `LO-BAS-SA-05`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreBridge` evidence surface are active and attributable.

Objective: inspect or operate `ReentrancyGuard` in `KoreBridge` and show why the following concept description matters in practice: Defence preventing re-entrant claim or refund attempts..

Procedure:

1. Open the issued corridor or workshop lane for `KoreBridge`.
2. Retrieve the signed identifier or evidence reference for `ReentrancyGuard`.
3. Compare observed state against the doctrinal pillar 'Defence against re-entrancy and partial-swap exploits.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `ReentrancyGuard` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 50 minutes.
### 5.6 L-06 - SovereignIntervention

Outcome mapping: `LO-BAS-SA-06`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreVault` evidence surface are active and attributable.

Objective: inspect or operate `SovereignIntervention` in `KoreVault` and show why the following concept description matters in practice: Quorum-gated primitive rescuing stuck swaps..

Procedure:

1. Open the issued corridor or workshop lane for `KoreVault`.
2. Retrieve the signed identifier or evidence reference for `SovereignIntervention`.
3. Compare observed state against the doctrinal pillar 'Recovery via SovereignIntervention primitive.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `SovereignIntervention` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 53 minutes.
### 5.7 L-07 - BridgeInventory

Outcome mapping: `LO-BAS-SA-07`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreChain` evidence surface are active and attributable.

Objective: inspect or operate `BridgeInventory` in `KoreChain` and show why the following concept description matters in practice: Live inventory ledger per asset class and corridor..

Procedure:

1. Open the issued corridor or workshop lane for `KoreChain`.
2. Retrieve the signed identifier or evidence reference for `BridgeInventory`.
3. Compare observed state against the doctrinal pillar 'HTLC construction and sovereign time-bounds.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `BridgeInventory` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 56 minutes.
### 5.8 L-08 - SwapTelemetry

Outcome mapping: `LO-BAS-SA-08`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreNation (corridor plane)` evidence surface are active and attributable.

Objective: inspect or operate `SwapTelemetry` in `KoreNation (corridor plane)` and show why the following concept description matters in practice: Telemetry stream exposing bridge health metrics..

Procedure:

1. Open the issued corridor or workshop lane for `KoreNation (corridor plane)`.
2. Retrieve the signed identifier or evidence reference for `SwapTelemetry`.
3. Compare observed state against the doctrinal pillar 'Bridge custody keys under threshold cryptography.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `SwapTelemetry` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 59 minutes.
### 5.9 L-09 - PartialFillBuffer

Outcome mapping: `LO-BAS-SA-09`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreBridge` evidence surface are active and attributable.

Objective: inspect or operate `PartialFillBuffer` in `KoreBridge` and show why the following concept description matters in practice: Transient buffer holding partially-filled swaps..

Procedure:

1. Open the issued corridor or workshop lane for `KoreBridge`.
2. Retrieve the signed identifier or evidence reference for `PartialFillBuffer`.
3. Compare observed state against the doctrinal pillar 'Atomic swap lifecycle — propose, fund, claim, refund.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `PartialFillBuffer` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 62 minutes.
### 5.10 L-10 - FeeRouter

Outcome mapping: `LO-BAS-SA-10`.

Pre-conditions: candidate persona, corridor entitlement, and the `KoreVault` evidence surface are active and attributable.

Objective: inspect or operate `FeeRouter` in `KoreVault` and show why the following concept description matters in practice: Splits fees across Kore Nation, corridor, and operator accounts..

Procedure:

1. Open the issued corridor or workshop lane for `KoreVault`.
2. Retrieve the signed identifier or evidence reference for `FeeRouter`.
3. Compare observed state against the doctrinal pillar 'Bridge observability — flows, inventory, drift.'.
4. Record expected state, exception posture, and countersignature requirement.
5. Seal the exercise evidence in the candidate workspace.

Expected observable state: attributable identifiers, named module state, and a sealed record that can be moderated without reconstruction.

Pass criteria: the candidate identifies the correct control or evidence consequence of `FeeRouter` and produces a complete submission bundle.

Failure branches: stale evidence, unsigned activity, wrong corridor, or doctrinal overreach trigger pause and escalation.

Evidentiary artefacts: signed extracts, countersigned notes, rubric references, and the sealed exercise bundle.

Estimated time budget: 65 minutes.


## 6. Advanced Exercises

1. Advanced drill on `BridgeAttestation` under mixed evidence and escalated review posture.
2. Advanced drill on `CorridorWhitelist` under mixed evidence and escalated review posture.
3. Advanced drill on `SwapRefundPath` under mixed evidence and escalated review posture.

## 7. Laboratory Invariants

1. Preserve attributable evidence for `HTLC` at every step.
2. Preserve attributable evidence for `SwapProposal` at every step.
3. Preserve attributable evidence for `BridgeCustodyKey` at every step.
4. Preserve attributable evidence for `ClaimProofWindow` at every step.
5. Preserve attributable evidence for `ReentrancyGuard` at every step.
6. Preserve attributable evidence for `SovereignIntervention` at every step.

## 8. Incident Doctrine

If the corridor, workshop surface, or role lane behaves unexpectedly, the candidate pauses immediately, records the last healthy identifier set, timestamps the deviation, captures the affected module, and alerts the invigilator. No candidate may improvise escalation powers or rewrite evidence after the fact.

## 9. Submission and Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Corridor and entitlement discipline | 20% |
| Evidence and identifier quality | 20% |
| Doctrinal reasoning | 20% |
| Module-state interpretation | 20% |
| Submission quality | 20% |

## 10. References

1. docs/whitepapers/korechain-certification.md
2. docs/whitepapers/build/courses/curriculum.py
3. ISO 20022 asset-tokenisation messaging
4. FATF Rec 16 Travel Rule (VASP-to-VASP)
5. MiCAR — CASP requirements for crypto-asset services
6. MAS PS-N02 DPT and DPT-gateway rules
7. UK JMLSG guidance on cryptoasset onboarding
8. KoreBridge doctrine and production operating notes
9. KoreVault doctrine and production operating notes
10. KoreChain doctrine and production operating notes

## 11. Closing Statement

The laboratory component exists to teach candidates how to handle real subsystem evidence under institutional discipline. The candidate who completes it can work inside the track's corridor without losing attribution, doctrine, or reviewability.
