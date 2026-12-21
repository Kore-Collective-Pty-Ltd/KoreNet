# Kore Academy — Ledger, Chain & Bridge — Associate (KN-A-LCB) — Case Scenarios

## 1. Abstract

This casebook is the sovereign viva bank for the Associate credential. It tests
the candidate's ability to defend proof handling, checkpoint interpretation,
bridge-chain linkage, and replay discipline before a panel. Each case is a
plausible sovereign event anchored to real subsystems.

## 2. Sovereign Pillars

1. Evidence first.
2. Named subsystems in every defence.
3. Quorum and checkpoint language must remain exact.
4. Bridge and chain surfaces must be linked lawfully.
5. The candidate's Honour posture is assessed with the content.

## 3. Case Defence Format

- 10 minutes reading time.
- 20 minutes candidate defence.
- 10 minutes panel questioning.
- 5 minutes close and recorder notes.

## 4. Cases

### 4.1 C-LCB-A-01 — Clean receipt verification

Scenario: a regulator asks whether a treasury-linked database write was actually
committed to KoreChain. The case file contains a row identifier, receipt handle,
proof response, and checkpoint manifest.

Candidate brief: explain how the examiner confirms the event without overstating
the evidence.

Panel brief: look for correct use of `DoubleAnchorReceipt`, `MerkleProof`, and
`CheckpointManifest`.

Model defence path: recover receipt; verify proof; inspect checkpoint freshness;
state conclusion; note any residual limits.

Failure modes: candidate jumps straight to screenshots; candidate ignores stale
checkpoint risk.

Rubric: subsystem fidelity 20%, evidence reasoning 20%, checkpoint reasoning
15%, prose discipline 15%, regulatory awareness 10%, doctrinal alignment 20%.

### 4.2 C-LCB-A-02 — Delayed external anchor

Scenario: KoreChain shows committed truth, but the BTC anchor remains below the
required confirmation threshold.

Candidate brief: explain what is authoritative now and what remains pending.

Panel brief: test `ExternalAnchor`, `ChainObserver`, and finality discipline.

### 4.3 C-LCB-A-03 — Observer disagreement on confirmation depth

Scenario: two observers report different confirmation counts for the same anchor.

Candidate brief: defend the immediate operator action and evidentiary stance.

Panel brief: ensure the candidate does not confuse observer signals with
validator truth.

### 4.4 C-LCB-A-04 — Checkpoint drift discovered during audit

Scenario: proof material verifies, but the checkpoint in the file is materially
older than corridor doctrine permits.

Candidate brief: explain why the candidate cannot simply proceed as normal.

Panel brief: look for escalation logic and continuity language.

### 4.5 C-LCB-A-05 — Bridge claim timing dispute

Scenario: a claimant insists the bridge claim was timely while replay suggests
the HTLC expiry window had already elapsed.

Candidate brief: defend the evidence-driven resolution path.

Panel brief: test bridge-chain linkage, replay, and timing discipline.

### 4.6 C-LCB-A-06 — Quorum certificate anomaly

Scenario: one signer in a quorum certificate appears absent from the current
validator registry view.

Candidate brief: explain what is checked first and what must be escalated.

Panel brief: ensure the candidate checks epoch context before alleging breach.

## 5. Panel Notes

Panel members should prefer candidates who speak in precise evidence language
and who stay within Associate authority. Penalise confident overreach, invented
recovery steps, and any suggestion that screenshots are sufficient proof.

## 6. Closing Statement

The Associate casebook trains disciplined defence, not theatrical improvisation.
Candidates succeed by tying each conclusion to named artefacts, named
subsystems, and the constitutional distinction between observation and committed
truth.