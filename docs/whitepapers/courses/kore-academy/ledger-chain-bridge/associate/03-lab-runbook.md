# Kore Academy — Ledger, Chain & Bridge — Associate (KN-A-LCB) — Lab Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of
the Ledger, Chain & Bridge Associate credential. It defines the sandbox
topology, pre-flight checks, ten ordered exercises, advanced progression drills,
laboratory invariants, incident doctrine, and the submission rubric. Candidates
use the runbook to perform bounded proof, checkpoint, observer, and replay work
against a faculty-controlled corridor.

The laboratory assumes handbook literacy. Invigilators enforce sequence, time
budgets, and evidence discipline; they do not reteach doctrinal sections that
the candidate should already know from the handbook. Every exercise produces a
depositable evidence envelope.

## 2. Sovereign Pillars

1. Every laboratory action must leave attributable evidence.
2. Exercises are sat in sovereign order and are not skipped casually.
3. Proofs must be reproducible by an independent examiner.
4. Checkpoint freshness is assessed before conclusions are drawn.
5. Replay extracts outrank screenshots in every dispute.
6. Bridge and chain evidence must remain linked.
7. The Bond of Honour governs the whole lab corridor.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on `corridor:sandbox:ka-lcb-a`, isolated from production but
backed by real-shaped `KoreChain`, `KoreBridge`, `KoreMesh`, and validator
services.

### 3.2 Issued handles

- KoreID persona: `persona:kn:sandbox:ka-lcb-a:candidate-<NNN>`
- LICK key family: `lick-family:sandbox:ka-lcb-a:<NNN>`
- Proof workspace: `C:\Sandbox\KA-LCB-A\candidate-<NNN>`
- Evidence directory: `C:\Sandbox\KA-LCB-A\evidence\<exercise>`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.ka-lcb-a.kore.net` |
| KoreChain | `chain.sandbox.ka-lcb-a.kore.net` |
| KoreMesh | `mesh.sandbox.ka-lcb-a.kore.net` |
| Observability | `obs.sandbox.ka-lcb-a.kore.net` |
| Validator read APIs | internal via gateway |

### 3.4 Port map

- 443 TLS 1.3 only
- No plaintext listener is permitted

### 3.5 Reset discipline

The corridor resets daily at 18:00 UTC. Evidence anchors persist across reset;
working files do not. Invigilator-triggered resets require a brief incident note
and preserve the candidate's deposited evidence up to that point.

## 4. Pre-Flight Checklist

1. Candidate persona certificate is valid.
2. Workstation clock drift is below 100 ms.
3. Sandbox client profile loads without error.
4. LICK signing test succeeds against the health endpoint.
5. `KoreChain` block-height endpoint responds.
6. Proof request endpoint is reachable.
7. Latest checkpoint is less than 15 minutes old.
8. `KoreMesh` observer stream is live.
9. Validator registry endpoint returns active members.
10. Evidence directory exists for the current exercise.
11. Candidate has read the exercise objective aloud.
12. Invigilator countersigns the candidate's Bond reaffirmation.
13. Observability dashboard loads candidate traces.
14. Prior exercise evidence has been sealed.
15. No open sandbox incident banner is active.

## 5. Lab Exercises

### 5.1 L-01 — Inspect a committed receipt

Outcome mapping: `LO-LCB-A-01`, `LO-LCB-A-02`, `LO-LCB-A-15`.

Objective: retrieve a known receipt, identify its committed block, and capture
the corresponding proof request metadata.

Expected observable state: a valid receipt handle, committed block reference,
and proof request log entry.

Pass criteria: candidate records `receipt_id`, `block_height`, `merkle_root`,
and the verification result in the evidence sheet.

### 5.2 L-02 — Verify inclusion proof material

Outcome mapping: `LO-LCB-A-05`, `LO-LCB-A-11`.

Objective: request an inclusion proof and validate the branch against the root.

Failure branches: stale checkpoint context; malformed branch; proof for the
wrong receipt.

### 5.3 L-03 — Inspect an exclusion proof

Outcome mapping: `LO-LCB-A-05`, `LO-LCB-A-14`.

Objective: verify that a non-existent receipt is absent beneath a committed root
and explain the limits of exclusion proof scope.

### 5.4 L-04 — Review validator registry and epoch state

Outcome mapping: `LO-LCB-A-03`, `LO-LCB-A-09`.

Objective: identify active validators for the current epoch, count quorum
requirements, and capture the current `epoch_id`.

### 5.5 L-05 — Inspect a checkpoint manifest

Outcome mapping: `LO-LCB-A-11`, `LO-LCB-A-12`.

Objective: retrieve a checkpoint manifest, confirm signer coverage, and note the
checkpoint's relationship to the surrounding receipt set.

### 5.6 L-06 — Trace a bridge attestation into chain evidence

Outcome mapping: `LO-LCB-A-06`, `LO-LCB-A-07`, `LO-LCB-A-14`.

Objective: start with `attestation_id`, recover the linked chain commitment, and
state the custody surface implicated by the bridge event.

### 5.7 L-07 — Review external anchor confirmation depth

Outcome mapping: `LO-LCB-A-04`, `LO-LCB-A-12`.

Objective: identify the external chain, current confirmation depth, observer
digest, and whether the anchor is final for Associate purposes.

### 5.8 L-08 — Export replay sequence for a minor divergence

Outcome mapping: `LO-LCB-A-08`, `LO-LCB-A-13`.

Objective: export a replay stream around a reported lag event and mark the last
healthy checkpoint.

### 5.9 L-09 — Compare observer feed to committed truth

Outcome mapping: `LO-LCB-A-12`, `LO-LCB-A-14`.

Objective: inspect an observer event and show whether it confirms or merely
describes a related committed event.

### 5.10 L-10 — Assemble the evidence envelope

Outcome mapping: `LO-LCB-A-15`.

Objective: compile the course evidence envelope containing proof outputs,
checkpoint extracts, replay evidence, and bridge linkage notes.

## 6. Advanced Exercises

Associate candidates read but do not sit the following unless authorised for
Practitioner preparation:

1. External anchor reconciliation across two observer feeds.
2. Replay reconstruction after validator membership change.
3. Bridge attestation review where refund and claim windows overlap.

## 7. Laboratory Invariants

1. No exercise may use an expired checkpoint without explicit notation.
2. Proof requests must be attributable to the candidate persona.
3. Evidence envelopes must include raw identifiers, not screenshots only.
4. Cross-corridor contamination is forbidden.
5. Any bridge artefact cited must be linked to chain evidence where applicable.
6. Invigilator countersignature is required at exercise close.

## 8. Incident Doctrine

If the corridor misbehaves, the candidate pauses immediately, captures the last
healthy identifier set, records timestamp and endpoint, and alerts the
invigilator. No candidate is permitted to improvise a recovery step outside the
runbook. The invigilator may trigger a bounded reset or convert the event into a
faculty incident dossier.

## 9. Submission & Evaluation Rubric

| Dimension | Weight |
|---|---:|
| Identifier fidelity | 20% |
| Proof correctness | 20% |
| Checkpoint interpretation | 15% |
| Bridge-chain linkage | 15% |
| Replay discipline | 15% |
| Evidence packaging | 15% |

## 10. References

1. Handbook sections 4 through 9
2. Academy lab operating doctrine
3. Bond of Honour reaffirmation script

## 11. Closing Statement

The laboratory exists to train the candidate's hands and eyes to read sovereign
ledger evidence correctly. The Associate who completes it can retrieve proofs,
inspect checkpoints, compare observer signals to committed truth, and assemble a
reviewable evidence bundle without contaminating the corridor or overstating the
meaning of the artefacts in view.