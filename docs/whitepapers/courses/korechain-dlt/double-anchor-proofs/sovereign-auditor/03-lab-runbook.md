# KoreChain-DLT — Double Anchor & Proofs — Sovereign Auditor (KN-SA-DLT-DAP) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Double Anchor & Proofs Sovereign Auditor credential (`KN-SA-DLT-DAP`). It covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week. The runbook assumes handbook literacy; candidates who encounter conceptual gaps consult the handbook, not the runbook. The invigilator does not explain concepts covered in the handbook.

## 2. Sovereign Pillars

1. Atomic double-anchor — DB write and chain anchor as one receipt.
2. Merkle root construction and witness retention.
3. Inclusion/exclusion proof production and verification.
4. Proof retention, rotation, and revocation.
5. Evidence must survive Board, regulator, and sovereign-auditor scrutiny.
6. Audit-chain integrity under institutional review.
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion requires a machine-verifiable artefact.
8. **Bond of Honour.** Candidates are on Bond throughout the laboratory session.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:double-anchor-proofs-sa`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:double-anchor-proofs:sa:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:double-anchor-proofs:sa:<NNN>`
- Track entitlements: `entitlement:double-anchor-proofs:sandbox:sa`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.double-anchor-proofs.kore.net` |
| KoreChain | internal via gateway |
| KoreChain (read) | `chain.sandbox.double-anchor-proofs.kore.net` |
| Observability | `obs.sandbox.double-anchor-proofs.kore.net` |
| Sentinel (read) | internal via gateway |

### 3.4 Reset discipline

- Sessions reset on sovereign cadence (18:00 UTC daily).
- Mid-session resets are at invigilator discretion on Bond infraction or systemic failure.
- Reset retains evidence anchors on the sandbox KoreChain.

## 4. Pre-Flight Checklist

1. Candidate handle issued and acknowledged.
2. Workstation NTP-synced; clock drift under 100 ms.
3. Sovereign client SDK installed and verified at current version.
4. LICK key family provisioned; candidate signs a known test body and verifies against `KoreChain`.
5. KoreID persona certificate valid and visible in the entitlement endpoint.
6. Track entitlements visible: `entitlement:double-anchor-proofs:sandbox:sa`.
7. Corridor manifest version recorded for the session log.
8. Sandbox gateway health returns 200 on `/v1/health`.
9. Sandbox `KoreChain` health returns 200 via gateway.
10. Sandbox KoreChain reader reachable; last anchor within 15 minutes.
11. Observability dashboard loaded; candidate identifies own spans.
12. Sentinel case dashboard loaded; candidate confirms zero open cases.
13. Evidence folder created: `/home/candidate/evidence/<exercise>/`.
14. Invigilator acknowledgement recorded on Bond ledger.
15. Candidate recites Bond of Honour; invigilator counter-signs.

## 5. Lab Exercises

### 5.1 L-01 — DoubleAnchorReceipt

**Outcome mapping.** LO-DAP-SA-01.

**Objective.** Demonstrate sovereign handling of `DoubleAnchorReceipt` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli double-anchor-proofs review \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept doubleanchorreceipt \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-01/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `DoubleAnchorReceipt` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `DoubleAnchorReceipt` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Atomic double-anchor — DB write and chain anchor as one receipt.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `DoubleAnchorReceipt` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-01/`.

**Time budget.** 40 minutes.


### 5.2 L-02 — MerkleRoot

**Outcome mapping.** LO-DAP-SA-02.

**Objective.** Demonstrate sovereign handling of `MerkleRoot` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-1 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs attest \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept merkleroot \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-02/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `MerkleRoot` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `MerkleRoot` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Merkle root construction and witness retention.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `MerkleRoot` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-02/`.

**Time budget.** 50 minutes.


### 5.3 L-03 — InclusionProof

**Outcome mapping.** LO-DAP-SA-03.

**Objective.** Demonstrate sovereign handling of `InclusionProof` within `PostgreSQL (Fabric.Data)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-2 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs anchor \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept inclusionproof \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-03/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `PostgreSQL (Fabric.Data)` processes the request; state transitions to the expected ordinal.
- A `InclusionProof` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `InclusionProof` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Inclusion/exclusion proof production and verification.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `InclusionProof` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-03/`.

**Time budget.** 30 minutes.


### 5.4 L-04 — ExclusionProof

**Outcome mapping.** LO-DAP-SA-04.

**Objective.** Demonstrate sovereign handling of `ExclusionProof` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-3 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs evidence \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept exclusionproof \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-04/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `ExclusionProof` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ExclusionProof` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Inclusion/exclusion proof production and verification.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ExclusionProof` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-04/`.

**Time budget.** 40 minutes.


### 5.5 L-05 — ProofRetentionPolicy

**Outcome mapping.** LO-DAP-SA-05.

**Objective.** Demonstrate sovereign handling of `ProofRetentionPolicy` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-4 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs status \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept proofretentionpolicy \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-05/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `ProofRetentionPolicy` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ProofRetentionPolicy` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Proof retention, rotation, and revocation.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ProofRetentionPolicy` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-05/`.

**Time budget.** 50 minutes.


### 5.6 L-06 — ProofRevocation

**Outcome mapping.** LO-DAP-SA-06.

**Objective.** Demonstrate sovereign handling of `ProofRevocation` within `PostgreSQL (Fabric.Data)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-5 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs review \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept proofrevocation \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-06/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `PostgreSQL (Fabric.Data)` processes the request; state transitions to the expected ordinal.
- A `ProofRevocation` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ProofRevocation` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Audit-chain integrity under institutional review.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ProofRevocation` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-06/`.

**Time budget.** 30 minutes.


### 5.7 L-07 — AnchorCompactor

**Outcome mapping.** LO-DAP-SA-07.

**Objective.** Demonstrate sovereign handling of `AnchorCompactor` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-6 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs attest \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept anchorcompactor \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-07/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `AnchorCompactor` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `AnchorCompactor` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Evidence must survive Board, regulator, and sovereign-auditor scrutiny.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `AnchorCompactor` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-07/`.

**Time budget.** 40 minutes.


### 5.8 L-08 — ChainWitness

**Outcome mapping.** LO-DAP-SA-08.

**Objective.** Demonstrate sovereign handling of `ChainWitness` within `KoreChain.Validators`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-7 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs anchor \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept chainwitness \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-08/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain.Validators` processes the request; state transitions to the expected ordinal.
- A `ChainWitness` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ChainWitness` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Merkle root construction and witness retention.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ChainWitness` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-08/`.

**Time budget.** 50 minutes.


### 5.9 L-09 — HashChainLedger

**Outcome mapping.** LO-DAP-SA-09.

**Objective.** Demonstrate sovereign handling of `HashChainLedger` within `PostgreSQL (Fabric.Data)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-8 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs evidence \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept hashchainledger \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-09/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `PostgreSQL (Fabric.Data)` processes the request; state transitions to the expected ordinal.
- A `HashChainLedger` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `HashChainLedger` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Audit-chain integrity under institutional review.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `HashChainLedger` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-09/`.

**Time budget.** 30 minutes.


### 5.10 L-10 — RootCommitSchedule

**Outcome mapping.** LO-DAP-SA-10.

**Objective.** Demonstrate sovereign handling of `RootCommitSchedule` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-9 passed.

**Sovereign commands.**

```bash
korecli double-anchor-proofs status \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --concept rootcommitschedule \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-10/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `RootCommitSchedule` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `RootCommitSchedule` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Merkle root construction and witness retention.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `RootCommitSchedule` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-10/`.

**Time budget.** 40 minutes.



## 6. Advanced Exercises (Progression Preparation)

### 6.1 AL-01 — Advanced: DisputeResolutionPack

**Objective.** Explore edge-case behaviour of `DisputeResolutionPack` in `KoreChain.Validators`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `DisputeResolutionPack` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.2 AL-02 — Advanced: ProofPortal

**Objective.** Explore edge-case behaviour of `ProofPortal` in `PostgreSQL (Fabric.Data)`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `ProofPortal` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.3 AL-03 — Advanced: AuditBundleEnvelope

**Objective.** Explore edge-case behaviour of `AuditBundleEnvelope` in `KoreChain`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `AuditBundleEnvelope` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.



## 7. Laboratory Invariants

The following invariants must hold at the end of every session:

1. `DoubleAnchorReceipt` records must always reach an anchored state before being accepted as sovereign evidence.
2. `MerkleRoot` records must always reach an anchored state before being accepted as sovereign evidence.
3. `InclusionProof` records must always reach an anchored state before being accepted as sovereign evidence.
4. `ExclusionProof` records must always reach an anchored state before being accepted as sovereign evidence.
5. `ProofRetentionPolicy` records must always reach an anchored state before being accepted as sovereign evidence.
6. `ProofRevocation` records must always reach an anchored state before being accepted as sovereign evidence.
7. `AnchorCompactor` records must always reach an anchored state before being accepted as sovereign evidence.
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

## 11. Audit Simulation Exercises (L-11 through L-13)

The following exercises extend the core laboratory sequence with audit simulation scenarios. Each exercise places the candidate in the role of the Sovereign Auditor reviewing live sandbox corridor state rather than operating the corridor. The candidate collects evidence, classifies findings, and produces a formal audit artefact. Invigilator supervision is required throughout; no step is complete until the invigilator countersigns the evidence bundle.

### 11.1 L-11 — Cross-module atomicity audit (HashChainLedger vs RootCommitSchedule)

**Objective.** The candidate detects and classifies a split-state deficiency between the HashChainLedger and the RootCommitSchedule: the schedule records a committed root for block sequence 8,001 but the HashChainLedger shows no corresponding entry for that block's root hash.

**Estimated time.** 50 minutes (collection 20 min; analysis 20 min; artefact production 10 min).

**Preparation.** The invigilator seeds the sandbox corridor with the split-state condition before the session. Candidates are not informed of the specific block sequence; they must discover it through systematic evidence collection.

**Steps.**

1. Open an audit engagement for the sandbox corridor covering the seeded 24-hour window:

```bash
korecli double-anchor-proofs audit-engage \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --period-from <seeded-window-start> \
  --period-to <seeded-window-end> \
  --auditor-persona persona:kn:sandbox:double-anchor-proofs:sa:candidate-<NNN> \
  --modules korechain,korechain_validators,postgresql_fabric_data \
  --out ./lab/l11/engagement-record.json
```

2. Retrieve the full RootCommitSchedule execution log for the window:

```bash
korecli double-anchor-proofs root-commit-schedule log \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --from <seeded-window-start> \
  --to <seeded-window-end> \
  --out ./lab/l11/rcs-log.json
```

3. Retrieve the full HashChainLedger for the window:

```bash
korecli double-anchor-proofs hash-chain-ledger export \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --from <seeded-window-start> \
  --to <seeded-window-end> \
  --out ./lab/l11/hcl-export.json
```

4. Execute a cross-reference verification between the two collections:

```bash
korecli double-anchor-proofs forensic-replay cross-verify \
  --rcs-log ./lab/l11/rcs-log.json \
  --hcl-export ./lab/l11/hcl-export.json \
  --out ./lab/l11/cross-verify-result.json
```

5. Inspect `cross-verify-result.json`. The output lists all block sequence numbers that appear in the RootCommitSchedule but have no corresponding HashChainLedger entry. The candidate identifies block sequence 8,001 (or the seeded sequence) and records it as a finding.

6. Complete the findings register:

   - **Finding classification:** determine whether the split-state is a High or Critical finding by reasoning about whether the missing HashChainLedger entry breaks chain continuity. A missing entry that breaks the `prev_hash` chain is Critical; a missing entry that can be re-inserted without breaking the chain is High (pending operator investigation).
   - **Regulatory anchors:** NIST SP 800-107 (hash chain integrity); ISO/IEC 27037 (evidence completeness); RFC 6962 (committed root must be reflected in the hash chain ledger).

7. Produce an audit findings register and a draft opinion statement (Qualified or Adverse depending on classification).

8. LICK-sign the findings register and submit the evidence bundle to the invigilator for countersignature.

**Pass criteria.** The candidate: (a) identifies the seeded split-state block sequence without being prompted; (b) correctly classifies the finding; (c) cites at least two regulatory anchors; (d) produces a signed findings register and draft opinion; (e) evidence bundle is machine-verifiable.

**Common errors.** Classifying a broken hash chain as High (it is always Critical). Citing only one regulatory anchor. Omitting the cross-verify output from the evidence bundle.

---

### 11.2 L-12 — Qualified opinion production from a live corridor deficiency

**Objective.** The candidate produces a complete Qualified Opinion document from a sandbox corridor in which the invigilator has seeded a Medium and a High finding, and reviews their own opinion for structural completeness against the sovereign opinion template.

**Estimated time.** 55 minutes (collection 15 min; analysis 15 min; opinion drafting 20 min; review 5 min).

**Preparation.** The invigilator seeds two deficiencies: (a) a ProofRevocation record with `downstream_notified_at` = 340 seconds after `revoked_at` (SLO breach of 40 seconds — Medium); and (b) a MerkleRoot record with `anchor_tx_id = NULL` aged 22 minutes at collection time (High). No Critical findings are present.

**Steps.**

1. Open an audit engagement for the 24-hour seeded window (same command as L-11, corridor `corridor:sandbox:double-anchor-proofs-sa`).

2. Collect all ProofRevocation records and compute the downstream notification latency for each:

```bash
korecli double-anchor-proofs proof-revocation list \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --from <seeded-window-start> \
  --to <seeded-window-end> \
  --include-notification-latency \
  --out ./lab/l12/revocation-log.json
```

3. Collect all MerkleRoot records and identify unanchored roots:

```bash
korecli double-anchor-proofs merkle-root list \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --from <seeded-window-start> \
  --to <seeded-window-end> \
  --filter anchor_tx_id:NULL \
  --out ./lab/l12/unanchored-roots.json
```

4. Classify each finding:
   - ProofRevocation notification latency 340 s (SLO = 300 s, excess = 40 s): Medium.
   - MerkleRoot `anchor_tx_id = NULL`, aged 22 minutes: High (gap 16–30 min).
   - No Critical findings.

5. Draft the Qualified Opinion document using the sovereign opinion template. The opinion must contain:
   - Engagement reference and audit period.
   - Summary of findings (Medium and High).
   - Opinion type declaration: Qualified Opinion.
   - Exceptions narrative (one paragraph per finding, citing the regulatory anchor).
   - Immateriality statement: the auditor states that both findings are isolated and immaterial to corridor-level proof integrity.
   - Scope confirmation: all eleven concepts were examined; no scope limitation applies.
   - LICK-RSA-4096 signature placeholder.

6. Review the drafted opinion against the sovereign opinion template checklist provided by the invigilator. Identify and correct any structural gap.

7. LICK-sign and submit the complete opinion and evidence bundle.

**Pass criteria.** The candidate: (a) correctly identifies and classifies both seeded findings; (b) issues the correct opinion type (Qualified, not Adverse — no Critical findings); (c) drafts an opinion structurally complete against the template; (d) correctly articulates immateriality for both findings; (e) evidence bundle is machine-verifiable and signed.

**Common errors.** Issuing an Adverse Opinion when no Critical finding is present. Omitting the immateriality statement. Citing the wrong regulatory anchor for ProofRevocation notification latency (correct anchor: ISO 20022 for notification structure; ISO/IEC 27037 for chain-of-custody latency).

---

### 11.3 L-13 — Deficiency remediation oversight

**Objective.** The candidate acts as the overseeing auditor while the invigilator's operator persona performs a re-anchor remediation of a seeded High finding (MerkleRoot with `anchor_tx_id = NULL`). The candidate verifies that the remediation is performed correctly, produces a supplemental finding record, and issues a supplemental opinion clearing the original finding.

**Estimated time.** 60 minutes (pre-remediation evidence 10 min; observe remediation 20 min; post-remediation verification 20 min; supplemental opinion 10 min).

**Preparation.** The invigilator seeds a sandbox corridor with one un-anchored MerkleRoot (block sequence 5,500). The candidate has already identified this as a High finding in the preceding engagement.

**Steps.**

1. Collect pre-remediation evidence to establish baseline:

```bash
korecli double-anchor-proofs merkle-root get \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --block-seq 5500 \
  --out ./lab/l13/pre-remediation-root.json
```

Confirm `anchor_tx_id = NULL` in the output. Record the `root_hash` and `block_seq` values for post-remediation comparison.

2. Observe the invigilator's operator persona executing the re-anchor operation. The candidate does not execute any commands during this phase; the candidate's role is to verify that the operator's actions are attributable, LICK-signed, and that no unauthorised changes are made to records outside the targeted block sequence.

3. Collect post-remediation evidence immediately after the invigilator confirms completion:

```bash
korecli double-anchor-proofs merkle-root get \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --block-seq 5500 \
  --out ./lab/l13/post-remediation-root.json

korecli double-anchor-proofs forensic-replay verify-root \
  --corridor corridor:sandbox:double-anchor-proofs-sa \
  --block-seq 5500 \
  --root-file ./lab/l13/post-remediation-root.json \
  --out ./lab/l13/post-remediation-replay.json
```

4. Verify:
   - `anchor_tx_id` is now non-null in `post-remediation-root.json`.
   - `root_hash` in `post-remediation-root.json` matches `root_hash` in `pre-remediation-root.json` (the root hash must not have changed).
   - ForensicReplayKit confirms inclusion path integrity against the now-anchored root.
   - No other block sequences were modified (auditor checks that `post-remediation-root.json` for adjacent blocks is unchanged from pre-remediation state).

5. Record the remediation verification in the supplemental finding record. The record must document: (a) the original finding reference; (b) the remediation action taken; (c) the operator persona that performed the remediation; (d) the verification method (ForensicReplayKit); (e) the outcome (verified remediated).

6. Draft and LICK-sign a Supplemental Opinion document clearing the original High finding, stating: the seeded un-anchored MerkleRoot for block sequence 5,500 has been remediated; post-remediation verification confirms correct anchoring and hash chain integrity; the original High finding is hereby cleared.

**Pass criteria.** The candidate: (a) correctly confirms pre-remediation state; (b) correctly verifies that the re-anchor preserves the `root_hash`; (c) verifies no out-of-scope block modifications; (d) produces a complete supplemental finding record and supplemental opinion; (e) evidence bundle is machine-verifiable and signed; (f) the supplemental opinion correctly references the original engagement and finding identifiers.

**Common errors.** Accepting a changed `root_hash` as valid (the hash must not change — only the `anchor_tx_id` is added). Omitting the out-of-scope block verification step. Issuing a supplemental opinion without ForensicReplayKit output as evidence.

---

## 12. Expanded Evaluation Rubric

### 12.1 Purpose

This section provides per-criterion guidance for the evaluation rubric in §9. Evaluators use these descriptions to calibrate marks consistently across candidates.

### 12.2 Per-criterion descriptions

**Criterion 1 — Evidence artefact present and machine-verifiable (30%).**

A full-mark response provides: all required output files as specified in the exercise steps; each file is LICK-signed; hash values for each file are recorded in the evidence bundle manifest; the ForensicReplayKit (where applicable) output is included and confirms the stated verification result. A zero-mark response provides no artefact or an unsigned assertion only. Intermediate marks are awarded proportionally to the completeness and machine-verifiability of the artefact set.

**Criterion 2 — Correct state transitions documented (25%).**

A full-mark response provides: a clear, sequential record of each state transition observed during the exercise (e.g., `PENDING` → `PARTIAL` → `COMMITTED`); the timestamp of each transition; the command or event that triggered it. Where no state transition is expected (observation exercises), the candidate documents the state at each observation checkpoint and confirms stasis. A zero-mark response documents no transitions or documents transitions that contradict the artefact evidence.

**Criterion 3 — Doctrinal pillar cited correctly (20%).**

A full-mark response identifies the correct sovereign pillar (from the six listed in §2) that the exercise exercises, provides a one- or two-sentence explanation of why the finding or observation relates to that pillar, and cites at least one regulatory anchor by name and relevant provision. A zero-mark response cites no pillar or cites a pillar that is not applicable to the exercise.

**Criterion 4 — Failure branches explored and documented (15%).**

A full-mark response for exercises involving failure branch exploration (e.g., L-11, L-12) demonstrates that the candidate tested at least one failure scenario beyond the minimum pass criteria — such as verifying that a forged root hash is rejected by ForensicReplayKit, or confirming that a departed-persona signature is flagged in the ChainWitness verification. The candidate documents the failure response and confirms its correctness. A zero-mark response skips all failure branch exploration.

**Criterion 5 — Bond of Honour maintained throughout (10%).**

A full-mark response is awarded where: the candidate did not access out-of-scope resources; all commands are recorded in the invigilator log without gaps; the candidate raised any uncertainty with the invigilator rather than proceeding on assumption; and the session close signature is present on the Bond ledger. Any confirmed Bond infraction during the session results in zero for this criterion regardless of the quality of the technical work; the invigilator records the infraction on the Bond ledger.

### 12.3 Minimum pass thresholds by exercise type

| Exercise Type | Criterion 1 | Criterion 2 | Criterion 3 | Criterion 4 | Criterion 5 | Session Pass |
|---|---|---|---|---|---|---|
| Core (L-01–L-10) | ≥ 18% | ≥ 15% | ≥ 12% | ≥ 9% | ≥ 6% | ≥ 60% |
| Audit simulation (L-11–L-13) | ≥ 24% | ≥ 20% | ≥ 16% | ≥ 12% | ≥ 8% | ≥ 80% |
| Advanced (AL-01–AL-03) | ≥ 24% | ≥ 20% | ≥ 16% | ≥ 12% | ≥ 8% | ≥ 75% |

Audit simulation exercises (L-11–L-13) carry a higher session pass threshold because they assess the Sovereign Auditor's primary competency: the production of admissible audit artefacts under invigilator supervision.

