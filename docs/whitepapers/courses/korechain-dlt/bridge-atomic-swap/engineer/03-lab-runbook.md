# KoreChain-DLT — Bridge & Atomic Swap — Engineer (KN-E-DLT-BAS) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Bridge & Atomic Swap Engineer credential (`KN-E-DLT-BAS`). It covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week. The runbook assumes handbook literacy; candidates who encounter conceptual gaps consult the handbook, not the runbook. The invigilator does not explain concepts covered in the handbook.

## 2. Sovereign Pillars

1. HTLC construction and sovereign time-bounds.
2. Bridge custody keys under threshold cryptography.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — flows, inventory, drift.
5. Defence against re-entrancy and partial-swap exploits.
6. Recovery via SovereignIntervention primitive.
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion requires a machine-verifiable artefact.
8. **Bond of Honour.** Candidates are on Bond throughout the laboratory session.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:bridge-atomic-swap-e`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:bridge-atomic-swap:e:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:bridge-atomic-swap:e:<NNN>`
- Track entitlements: `entitlement:bridge-atomic-swap:sandbox:e`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.bridge-atomic-swap.kore.net` |
| KoreBridge | internal via gateway |
| KoreChain (read) | `chain.sandbox.bridge-atomic-swap.kore.net` |
| Observability | `obs.sandbox.bridge-atomic-swap.kore.net` |
| Sentinel (read) | internal via gateway |

### 3.4 Reset discipline

- Sessions reset on sovereign cadence (18:00 UTC daily).
- Mid-session resets are at invigilator discretion on Bond infraction or systemic failure.
- Reset retains evidence anchors on the sandbox KoreChain.

## 4. Pre-Flight Checklist

1. Candidate handle issued and acknowledged.
2. Workstation NTP-synced; clock drift under 100 ms.
3. Sovereign client SDK installed and verified at current version.
4. LICK key family provisioned; candidate signs a known test body and verifies against `KoreBridge`.
5. KoreID persona certificate valid and visible in the entitlement endpoint.
6. Track entitlements visible: `entitlement:bridge-atomic-swap:sandbox:e`.
7. Corridor manifest version recorded for the session log.
8. Sandbox gateway health returns 200 on `/v1/health`.
9. Sandbox `KoreBridge` health returns 200 via gateway.
10. Sandbox KoreChain reader reachable; last anchor within 15 minutes.
11. Observability dashboard loaded; candidate identifies own spans.
12. Sentinel case dashboard loaded; candidate confirms zero open cases.
13. Evidence folder created: `/home/candidate/evidence/<exercise>/`.
14. Invigilator acknowledgement recorded on Bond ledger.
15. Candidate recites Bond of Honour; invigilator counter-signs.

## 5. Lab Exercises

### 5.1 L-01 — HTLC

**Outcome mapping.** LO-BAS-E-01.

**Objective.** Demonstrate sovereign handling of `HTLC` within `KoreBridge`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap review \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept htlc \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-01/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreBridge` processes the request; state transitions to the expected ordinal.
- A `HTLC` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `HTLC` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'HTLC construction and sovereign time-bounds.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `HTLC` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-01/`.

**Time budget.** 40 minutes.


### 5.2 L-02 — SwapProposal

**Outcome mapping.** LO-BAS-E-02.

**Objective.** Demonstrate sovereign handling of `SwapProposal` within `KoreVault`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-1 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap attest \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept swapproposal \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-02/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreVault` processes the request; state transitions to the expected ordinal.
- A `SwapProposal` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `SwapProposal` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Bridge custody keys under threshold cryptography.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `SwapProposal` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-02/`.

**Time budget.** 50 minutes.


### 5.3 L-03 — BridgeCustodyKey

**Outcome mapping.** LO-BAS-E-03.

**Objective.** Demonstrate sovereign handling of `BridgeCustodyKey` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-2 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap anchor \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept bridgecustodykey \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-03/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `BridgeCustodyKey` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `BridgeCustodyKey` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Atomic swap lifecycle — propose, fund, claim, refund.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `BridgeCustodyKey` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-03/`.

**Time budget.** 30 minutes.


### 5.4 L-04 — ClaimProofWindow

**Outcome mapping.** LO-BAS-E-04.

**Objective.** Demonstrate sovereign handling of `ClaimProofWindow` within `KoreNation (corridor plane)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-3 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap evidence \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept claimproofwindow \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-04/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreNation (corridor plane)` processes the request; state transitions to the expected ordinal.
- A `ClaimProofWindow` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ClaimProofWindow` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Bridge observability — flows, inventory, drift.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ClaimProofWindow` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-04/`.

**Time budget.** 40 minutes.


### 5.5 L-05 — ReentrancyGuard

**Outcome mapping.** LO-BAS-E-05.

**Objective.** Demonstrate sovereign handling of `ReentrancyGuard` within `KoreBridge`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-4 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap status \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept reentrancyguard \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-05/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreBridge` processes the request; state transitions to the expected ordinal.
- A `ReentrancyGuard` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ReentrancyGuard` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Defence against re-entrancy and partial-swap exploits.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ReentrancyGuard` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-05/`.

**Time budget.** 50 minutes.


### 5.6 L-06 — SovereignIntervention

**Outcome mapping.** LO-BAS-E-06.

**Objective.** Demonstrate sovereign handling of `SovereignIntervention` within `KoreVault`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-5 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap review \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept sovereignintervention \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-06/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreVault` processes the request; state transitions to the expected ordinal.
- A `SovereignIntervention` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `SovereignIntervention` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Recovery via SovereignIntervention primitive.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `SovereignIntervention` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-06/`.

**Time budget.** 30 minutes.


### 5.7 L-07 — BridgeInventory

**Outcome mapping.** LO-BAS-E-07.

**Objective.** Demonstrate sovereign handling of `BridgeInventory` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-6 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap attest \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept bridgeinventory \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-07/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `BridgeInventory` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `BridgeInventory` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `BridgeInventory` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-07/`.

**Time budget.** 40 minutes.


### 5.8 L-08 — SwapTelemetry

**Outcome mapping.** LO-BAS-E-08.

**Objective.** Demonstrate sovereign handling of `SwapTelemetry` within `KoreNation (corridor plane)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-7 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap anchor \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept swaptelemetry \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-08/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreNation (corridor plane)` processes the request; state transitions to the expected ordinal.
- A `SwapTelemetry` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `SwapTelemetry` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'HTLC construction and sovereign time-bounds.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `SwapTelemetry` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-08/`.

**Time budget.** 50 minutes.


### 5.9 L-09 — PartialFillBuffer

**Outcome mapping.** LO-BAS-E-09.

**Objective.** Demonstrate sovereign handling of `PartialFillBuffer` within `KoreBridge`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-8 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap evidence \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept partialfillbuffer \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-09/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreBridge` processes the request; state transitions to the expected ordinal.
- A `PartialFillBuffer` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `PartialFillBuffer` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Bridge custody keys under threshold cryptography.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `PartialFillBuffer` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-09/`.

**Time budget.** 30 minutes.


### 5.10 L-10 — FeeRouter

**Outcome mapping.** LO-BAS-E-10.

**Objective.** Demonstrate sovereign handling of `FeeRouter` within `KoreVault`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-9 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap status \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --concept feerouter \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-10/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreVault` processes the request; state transitions to the expected ordinal.
- A `FeeRouter` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `FeeRouter` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Atomic swap lifecycle — propose, fund, claim, refund.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `FeeRouter` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-10/`.

**Time budget.** 40 minutes.



## 6. Advanced Exercises (Progression Preparation)

### 6.1 AL-01 — Advanced: BridgeAttestation

**Objective.** Explore edge-case behaviour of `BridgeAttestation` in `KoreVault`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `BridgeAttestation` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.2 AL-02 — Advanced: CorridorWhitelist

**Objective.** Explore edge-case behaviour of `CorridorWhitelist` in `KoreChain`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `CorridorWhitelist` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.3 AL-03 — Advanced: SwapRefundPath

**Objective.** Explore edge-case behaviour of `SwapRefundPath` in `KoreNation (corridor plane)`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `SwapRefundPath` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.



## 7. Laboratory Invariants

The following invariants must hold at the end of every session:

1. `HTLC` records must always reach an anchored state before being accepted as sovereign evidence.
2. `SwapProposal` records must always reach an anchored state before being accepted as sovereign evidence.
3. `BridgeCustodyKey` records must always reach an anchored state before being accepted as sovereign evidence.
4. `ClaimProofWindow` records must always reach an anchored state before being accepted as sovereign evidence.
5. `ReentrancyGuard` records must always reach an anchored state before being accepted as sovereign evidence.
6. `SovereignIntervention` records must always reach an anchored state before being accepted as sovereign evidence.
7. `BridgeInventory` records must always reach an anchored state before being accepted as sovereign evidence.
8. No candidate persona has an open Sentinel case from a production-equivalent operation.
9. Every exercise evidence bundle is signed, dated, and archived at session end.
10. The invigilator has countersigned the session close on the Bond ledger.

## 8. Incident Doctrine

If a systemic incident occurs during a lab session, candidates:

1. Stop the current exercise immediately; preserve the current state.
2. Inform the invigilator at once.
3. The invigilator opens a session incident record in the Bond ledger.
4. Candidates do not attempt workarounds; all actions are logged.
5. The invigilator escalates to the Academy infrastructure team.
6. Time lost to a systemic incident is credited by the Board of Examiners on application.

## 9. Submission and Evaluation Rubric

After each session, candidates archive evidence bundles and submit via the Academy Corridor for evaluation.

| Criterion | Weight |
|---|---:|
| Evidence artefact present and machine-verifiable | 30% |
| Correct state transitions documented | 25% |
| Doctrinal pillar cited correctly | 20% |
| Failure branches explored and documented | 15% |
| Bond of Honour maintained throughout | 10% |

Pass threshold per session: 60%. Candidates failing a session may re-sit with fresh evidence under invigilator supervision.

## 10. Closing Statement

The laboratory exercises in this runbook anchor the candidate's doctrinal understanding to production-faithful experience. Every exercise produces evidence; every piece of evidence is sovereign. The standard set here is the standard maintained throughout the holder's career.

*End of lab runbook.*

---

## 11. Per-Exercise Evaluation Detail

The following table maps each exercise to its doctrinal pillar, minimum evidence artefacts, and pass threshold. The examiner scores each exercise independently; a session pass requires the weighted average of all attempted exercises to exceed 60%.

| Exercise | Doctrinal Pillar | Minimum Evidence Artefacts | Pass Threshold |
|---|---|---|---|
| L-01 | HTLC construction and sovereign time-bounds | `anchor_tx_id` + state log + HTLC record JSON | 60% |
| L-02 | Bridge custody keys under threshold cryptography | `anchor_tx_id` + key-manifest excerpt + ceremony log line | 60% |
| L-03 | Atomic swap lifecycle â€” propose, fund, claim, refund | Full state log covering all four transitions + two `anchor_tx_id` values | 60% |
| L-04 | Bridge observability â€” flows, inventory, drift | Inventory snapshot before/after + `anchor_tx_id` for each | 60% |
| L-05 | Defence against re-entrancy and partial-swap exploits | Rejection log + `anchor_tx_id` of initial terminal state | 60% |
| L-06 | Recovery via SovereignIntervention primitive | WitnessCommittee payload + `anchor_tx_id` of resolution | 60% |
| L-07 | Evidence must survive Board scrutiny | `BridgeAuditBundle` JSON + `anchor_tx_id` | 60% |
| L-08 | HTLC construction and sovereign time-bounds | Refund path log + `anchor_tx_id` of REFUNDED state | 60% |
| L-09 | Bridge observability â€” flows, inventory, drift | `SwapTelemetry` dump + alert configuration export | 60% |
| L-10 | Defence against re-entrancy and partial-swap exploits | Void record + `BridgeAuditBundle` for voided fill | 60% |
| AL-01 | All seven pillars (advanced integration) | `BridgeAuditBundle` + Sentinel case reference | 70% |
| AL-02 | All seven pillars (advanced integration) | `BridgeAuditBundle` + Sentinel case reference | 70% |
| AL-03 | All seven pillars (advanced integration) | `BridgeAuditBundle` + Sentinel case reference | 70% |

Evidence artefacts submitted without an `anchor_tx_id` are treated as unanchored and score zero on the evidence-present criterion.

---

## 12. Common Error Codes and Troubleshooting Reference

The following error codes appear during normal laboratory operations. Candidates must be able to explain each code without consulting this table by the end of the programme.

| Error Code | Subsystem | Meaning | Typical Resolution |
|---|---|---|---|
| `HTLC_TIMELOCK_EXPIRED` | KoreBridge | HTLC timelock has passed without a claim | Execute the SwapRefundPath |
| `CLAIM_PROOF_INVALID` | KoreNation (corridor plane) | Submitted preimage does not hash to the stored commitment | Verify preimage integrity; re-submit if within window |
| `CUSTODY_THRESHOLD_UNMET` | KoreVault | Fewer than 3 signatory confirmations received | Confirm additional signatory nodes; retry |
| `REENTRANCY_DETECTED` | KoreBridge | A second claim or refund call arrived before the first completed | Examine the call stack; confirm terminal-state anchoring |
| `PARTIAL_FILL_VOIDED` | KoreBridge | ClaimProofWindow elapsed before partial fill promoted | Author `BridgeAuditBundle` for the voided fill |
| `CORRIDOR_NOT_WHITELISTED` | KoreNation (corridor plane) | Corridor reference not in the active `CorridorWhitelist` | Verify corridor ratification status |
| `ANCHOR_SLO_BREACH` | KoreChain | Write operation exceeded 90-second SLO | Investigate infrastructure latency; escalate if persistent |
| `TRAVEL_RULE_MISSING` | KoreBridge | FATF Rec 16 data block absent on above-threshold swap | Populate Travel Rule block before re-submission |
| `ISO_FORMAT_VIOLATION` | KoreBridge | SwapProposal envelope does not conform to ISO 20022 schema | Validate envelope against schema; correct and resubmit |
| `CIRCUIT_OPEN` | KoreBridge | Circuit breaker has opened on the external ledger connector | Wait for reset timeout or escalate to infrastructure team |
| `WITNESS_QUORUM_UNMET` | KoreVault | SovereignIntervention invoked without 3-of-5 quorum | Confirm additional WitnessCommittee signatories |
| `ATTESTATION_MISSED` | KoreChain | BridgeAttestation not produced within 15-minute cadence | Investigate anchor pipeline; produce written explanation |

---

## 13. Invigilator Checklist

The following checklist is completed by the invigilator before and after each lab session. Candidates are aware of this checklist but do not complete it themselves.

**Pre-session (invigilator):**

1. Confirm corridor `corridor:sandbox:bridge-atomic-swap-e` is live and accepting proposals.
2. Confirm sandbox inventory is seeded to required levels for all ten exercises.
3. Confirm each candidate persona is provisioned with current-session LICK credentials.
4. Confirm Bond ledger session record is open.
5. Brief candidates on session scope, time budget, evidence submission procedure, and Bond of Honour obligations.
6. Start session clock.

**During session (invigilator):**

7. Verify no candidate is accessing production corridors.
8. Log any incident immediately in the Bond ledger session record.
9. Log any request for hints; charge against the candidate's pillar-understanding score.
10. Confirm time-check announcements at T-60 min and T-30 min.

**Post-session (invigilator):**

11. Confirm each candidate has archived their evidence bundle.
12. Confirm Bond ledger session record is closed with the invigilator countersignature.
13. Submit the session record to the Academy infrastructure team within 2 hours.
14. Flag any Bond of Honour concerns to the Board of Examiners within 24 hours.

---

*End of extended lab runbook. This document is sovereign; it is part of credential pack `KN-CM-DLT-BAS-E-001`.*


---

## 14. Evidence Bundle Format Reference

All evidence bundles submitted for evaluation must conform to the following structure. Non-conforming bundles are returned for correction before evaluation; the correction period counts against the candidate's session window.

### 14.1 Required bundle fields

```json
{
  "bundle_id": "<uuid>",
  "exercise_ref": "L-01",
  "candidate_persona": "persona:kn:sandbox:bridge-atomic-swap:e:candidate-<NNN>",
  "session_date": "YYYY-MM-DD",
  "anchor_tx_ids": ["<tx_id_1>", "<tx_id_2>"],
  "state_transitions": [
    {"from": "PENDING", "to": "TIMELOCKED", "timestamp": "<ISO8601>"},
    {"from": "TIMELOCKED", "to": "COMPLETED", "timestamp": "<ISO8601>"}
  ],
  "doctrinal_pillar_cited": "Atomic swap lifecycle — propose, fund, claim, refund",
  "failure_branches_documented": true,
  "candidate_signature": "<LICK-signed digest>",
  "invigilator_countersignature": "<LICK-signed digest>"
}
```

### 14.2 Bundle submission command

```bash
korecli bundle submit \
  --bundle-path ./evidence-bundle-L01.json \
  --corridor corridor:sandbox:bridge-atomic-swap-e \
  --persona persona:kn:sandbox:bridge-atomic-swap:e:candidate-<NNN>
```

Expected response:

```json
{
  "status": "ACCEPTED",
  "bundle_receipt_id": "<uuid>",
  "anchor_tx_id": "<tx_id>"
}
```

A `REJECTED` status carries a `rejection_reason` field. The candidate must resolve the rejection reason before the session window closes. A bundle that remains rejected at session close counts as unsubmitted.

### 14.3 Bundle retention

All submitted bundles are retained in the Academy evidence archive for 7 years in accordance with the sovereign evidence retention policy. Candidates may not retrieve or alter a submitted bundle. If a candidate believes a submitted bundle is erroneous, they must inform the invigilator; the invigilator logs the dispute in the Bond ledger.

---

*End of lab runbook — all sections.*


---

## 15. Session Time Budget Reference

The following time budget applies to assessed lab sessions. Candidates are advised to pace themselves against this reference.

| Exercise Block | Exercises | Time Budget |
|---|---|---|
| Core block A | L-01, L-02, L-03 | 90 minutes |
| Core block B | L-04, L-05, L-06 | 90 minutes |
| Core block C | L-07, L-08, L-09, L-10 | 120 minutes |
| Advanced block | AL-01, AL-02, AL-03 (optional) | 45 minutes each |
| Evidence bundle preparation | All exercises | 30 minutes total |
| Submission | All exercises | 15 minutes |

Candidates who complete core exercises ahead of schedule may attempt advanced exercises. Advanced exercises are graded separately and contribute to the progression portfolio, not the core pass mark. A candidate may pass the core block without attempting any advanced exercise.

Evidence bundle preparation time is included in the session window. Candidates who leave preparation to the final 15 minutes risk incomplete bundles; incomplete bundles are treated as unsubmitted.

*This runbook is a sovereign instrument. It is part of credential pack KN-CM-DLT-BAS-E-001.*


The time budget above is a guide, not a ceiling. Candidates who complete exercises faster may use the additional time to strengthen their evidence bundles. A thin evidence bundle submitted early scores lower than a comprehensive bundle submitted within the window. Quality of evidence is weighted at 30% of the session score; quantity of exercises attempted is not rewarded above completeness.

Candidates should note that the Bond of Honour applies to time management: declaring an exercise complete when evidence has not been fully gathered is a breach. The invigilator may challenge any completion claim.


The invigilator's challenge is not adversarial; it is sovereign. When the invigilator asks a candidate to justify a completion declaration, the candidate who cannot cite the nchor_tx_id and the state-transition log at that moment has not completed the exercise to the sovereign standard. The candidate who can do so has demonstrated the doctrinal posture the credential requires.
