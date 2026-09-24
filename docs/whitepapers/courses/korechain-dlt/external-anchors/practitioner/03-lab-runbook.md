# KoreChain-DLT — External Anchors — Practitioner (KN-P-DLT-EA) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT External Anchors Practitioner credential (`KN-P-DLT-EA`). It covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

Candidates arrive at the laboratory after completing the handbook readings for the relevant week. The runbook assumes handbook literacy; candidates who encounter conceptual gaps consult the handbook, not the runbook. The invigilator does not explain concepts covered in the handbook.

## 2. Sovereign Pillars

1. External chain adapter topology and custody.
2. Anchor transaction lifecycle — submit, confirm, prove.
3. Fee market posture and sovereign budget envelope.
4. Re-org tolerance and confirmation depth discipline.
5. Chain-specific forensics and evidence retrieval.
6. Recovery under external network stress.
7. **Evidence over assertion.** No exercise passes on assertion alone; every pass criterion requires a machine-verifiable artefact.
8. **Bond of Honour.** Candidates are on Bond throughout the laboratory session.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor `corridor:sandbox:external-anchors-p`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:external-anchors:p:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:external-anchors:p:<NNN>`
- Track entitlements: `entitlement:external-anchors:sandbox:p`

### 3.3 Endpoint map

| Endpoint | Host |
|---|---|
| Gateway | `gw.sandbox.external-anchors.kore.net` |
| KoreChain | internal via gateway |
| KoreChain (read) | `chain.sandbox.external-anchors.kore.net` |
| Observability | `obs.sandbox.external-anchors.kore.net` |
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
6. Track entitlements visible: `entitlement:external-anchors:sandbox:p`.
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

### 5.1 L-01 — ExternalAnchorPayload

**Outcome mapping.** LO-EA-P-01.

**Objective.** Demonstrate sovereign handling of `ExternalAnchorPayload` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli external-anchors review \
  --corridor corridor:sandbox:external-anchors-p \
  --concept externalanchorpayload \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-01/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `ExternalAnchorPayload` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ExternalAnchorPayload` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'External chain adapter topology and custody.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ExternalAnchorPayload` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-01/`.

**Time budget.** 40 minutes.


### 5.2 L-02 — ConfirmationDepth

**Outcome mapping.** LO-EA-P-02.

**Objective.** Demonstrate sovereign handling of `ConfirmationDepth` within `Bitcoin adapter (Nethereum/NBitcoin variants)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-1 passed.

**Sovereign commands.**

```bash
korecli external-anchors attest \
  --corridor corridor:sandbox:external-anchors-p \
  --concept confirmationdepth \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-02/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `Bitcoin adapter (Nethereum/NBitcoin variants)` processes the request; state transitions to the expected ordinal.
- A `ConfirmationDepth` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ConfirmationDepth` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Anchor transaction lifecycle — submit, confirm, prove.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ConfirmationDepth` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-02/`.

**Time budget.** 50 minutes.


### 5.3 L-03 — FeeMarketOracle

**Outcome mapping.** LO-EA-P-03.

**Objective.** Demonstrate sovereign handling of `FeeMarketOracle` within `Ethereum adapter (Nethereum)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-2 passed.

**Sovereign commands.**

```bash
korecli external-anchors anchor \
  --corridor corridor:sandbox:external-anchors-p \
  --concept feemarketoracle \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-03/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `Ethereum adapter (Nethereum)` processes the request; state transitions to the expected ordinal.
- A `FeeMarketOracle` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `FeeMarketOracle` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Fee market posture and sovereign budget envelope.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `FeeMarketOracle` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-03/`.

**Time budget.** 30 minutes.


### 5.4 L-04 — ReorgWindow

**Outcome mapping.** LO-EA-P-04.

**Objective.** Demonstrate sovereign handling of `ReorgWindow` within `TRON adapter`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-3 passed.

**Sovereign commands.**

```bash
korecli external-anchors evidence \
  --corridor corridor:sandbox:external-anchors-p \
  --concept reorgwindow \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-04/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `TRON adapter` processes the request; state transitions to the expected ordinal.
- A `ReorgWindow` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `ReorgWindow` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Re-org tolerance and confirmation depth discipline.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `ReorgWindow` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-04/`.

**Time budget.** 40 minutes.


### 5.5 L-05 — BitcoinOpReturn

**Outcome mapping.** LO-EA-P-05.

**Objective.** Demonstrate sovereign handling of `BitcoinOpReturn` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-4 passed.

**Sovereign commands.**

```bash
korecli external-anchors status \
  --corridor corridor:sandbox:external-anchors-p \
  --concept bitcoinopreturn \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-05/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `BitcoinOpReturn` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `BitcoinOpReturn` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Chain-specific forensics and evidence retrieval.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `BitcoinOpReturn` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-05/`.

**Time budget.** 50 minutes.


### 5.6 L-06 — EthereumAnchorContract

**Outcome mapping.** LO-EA-P-06.

**Objective.** Demonstrate sovereign handling of `EthereumAnchorContract` within `Bitcoin adapter (Nethereum/NBitcoin variants)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-5 passed.

**Sovereign commands.**

```bash
korecli external-anchors review \
  --corridor corridor:sandbox:external-anchors-p \
  --concept ethereumanchorcontract \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-06/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `Bitcoin adapter (Nethereum/NBitcoin variants)` processes the request; state transitions to the expected ordinal.
- A `EthereumAnchorContract` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `EthereumAnchorContract` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Recovery under external network stress.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `EthereumAnchorContract` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-06/`.

**Time budget.** 30 minutes.


### 5.7 L-07 — TronAnchorTx

**Outcome mapping.** LO-EA-P-07.

**Objective.** Demonstrate sovereign handling of `TronAnchorTx` within `Ethereum adapter (Nethereum)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-6 passed.

**Sovereign commands.**

```bash
korecli external-anchors attest \
  --corridor corridor:sandbox:external-anchors-p \
  --concept tronanchortx \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-07/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `Ethereum adapter (Nethereum)` processes the request; state transitions to the expected ordinal.
- A `TronAnchorTx` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `TronAnchorTx` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'External chain adapter topology and custody.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `TronAnchorTx` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-07/`.

**Time budget.** 40 minutes.


### 5.8 L-08 — AnchorWallet

**Outcome mapping.** LO-EA-P-08.

**Objective.** Demonstrate sovereign handling of `AnchorWallet` within `TRON adapter`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-7 passed.

**Sovereign commands.**

```bash
korecli external-anchors anchor \
  --corridor corridor:sandbox:external-anchors-p \
  --concept anchorwallet \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-08/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `TRON adapter` processes the request; state transitions to the expected ordinal.
- A `AnchorWallet` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `AnchorWallet` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Anchor transaction lifecycle — submit, confirm, prove.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `AnchorWallet` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-08/`.

**Time budget.** 50 minutes.


### 5.9 L-09 — EvidenceRecoveryKit

**Outcome mapping.** LO-EA-P-09.

**Objective.** Demonstrate sovereign handling of `EvidenceRecoveryKit` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-8 passed.

**Sovereign commands.**

```bash
korecli external-anchors evidence \
  --corridor corridor:sandbox:external-anchors-p \
  --concept evidencerecoverykit \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-09/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `KoreChain` processes the request; state transitions to the expected ordinal.
- A `EvidenceRecoveryKit` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `EvidenceRecoveryKit` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Fee market posture and sovereign budget envelope.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `EvidenceRecoveryKit` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-09/`.

**Time budget.** 30 minutes.


### 5.10 L-10 — AnchorRateLimit

**Outcome mapping.** LO-EA-P-10.

**Objective.** Demonstrate sovereign handling of `AnchorRateLimit` within `Bitcoin adapter (Nethereum/NBitcoin variants)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-9 passed.

**Sovereign commands.**

```bash
korecli external-anchors status \
  --corridor corridor:sandbox:external-anchors-p \
  --concept anchorratelimit \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-10/result.json
```

**Expected observable state.**

- Gateway accepts the LICK-signed envelope.
- `Bitcoin adapter (Nethereum/NBitcoin variants)` processes the request; state transitions to the expected ordinal.
- A `AnchorRateLimit` record is written with `anchor_tx_id` populated within 90 seconds.
- Observability dashboard shows the candidate's span with correct corridor tag.
- Sentinel shows no new cases for the candidate persona.

**Pass criteria.**

- Evidence artefact `result.json` is signed and machine-verifiable.
- The candidate identifies the `AnchorRateLimit` record in the audit trail within 3 minutes.
- The candidate explains the doctrinal pillar satisfied: *'Re-org tolerance and confirmation depth discipline.'*.
- Sentinel confirms zero new open cases after exercise completion.

**Failure branches.**

- Unsigned body → admission denied; `reason=lick_signature_missing`. Re-sign and re-submit.
- Expired entitlement → denied; `reason=entitlement_expired`. Contact invigilator.
- Anchor timeout → `anchor_pending=true`; compaction resolves within 5 minutes; document delay.

**Evidentiary artefacts.**

- `result.json` — full API response with `anchor_tx_id`.
- Span identifier from the observability dashboard.
- Screenshot of the `AnchorRateLimit` record in the audit trail.
- Evidence bundle at `/home/candidate/evidence/L-10/`.

**Time budget.** 40 minutes.



## 6. Advanced Exercises (Progression Preparation)

### 6.1 AL-01 — Advanced: ExternalChainObserver

**Objective.** Explore edge-case behaviour of `ExternalChainObserver` in `Bitcoin adapter (Nethereum/NBitcoin variants)`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `ExternalChainObserver` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.2 AL-02 — Advanced: ForensicLedger

**Objective.** Explore edge-case behaviour of `ForensicLedger` in `Ethereum adapter (Nethereum)`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `ForensicLedger` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 6.3 AL-03 — Advanced: ChainSelectionMatrix

**Objective.** Explore edge-case behaviour of `ChainSelectionMatrix` in `TRON adapter`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `ChainSelectionMatrix` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.



## 7. Laboratory Invariants

The following invariants must hold at the end of every session:

1. `ExternalAnchorPayload` records must always reach an anchored state before being accepted as sovereign evidence.
2. `ConfirmationDepth` records must always reach an anchored state before being accepted as sovereign evidence.
3. `FeeMarketOracle` records must always reach an anchored state before being accepted as sovereign evidence.
4. `ReorgWindow` records must always reach an anchored state before being accepted as sovereign evidence.
5. `BitcoinOpReturn` records must always reach an anchored state before being accepted as sovereign evidence.
6. `EthereumAnchorContract` records must always reach an anchored state before being accepted as sovereign evidence.
7. `TronAnchorTx` records must always reach an anchored state before being accepted as sovereign evidence.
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


## 11. Detailed Rubric per Exercise

The following per-exercise rubric provides marking guidance for the invigilator. Each exercise contributes to the session total. Exercises are marked against pass criteria, with partial credit available where noted.

| Exercise | Max marks | Pass threshold | Partial credit available |
|---|---|---|---|
| L-01 Sandbox corridor activation | 10 | 7 | Yes — partial credit for correct pre-flight attestation even if activation fails due to infrastructure |
| L-02 KoreChain anchor cycle | 10 | 7 | No — anchor_tx_id must be populated; no credit for pending-only state |
| L-03 Bitcoin OP_RETURN anchor | 10 | 7 | Yes — partial credit for correct BitcoinOpReturn construction if btc_confirmations < floor due to regtest timing |
| L-04 Ethereum anchor cycle | 10 | 7 | Yes — partial credit if observer_cosign=false due to known sandbox observer delay, provided candidate flags the anomaly |
| L-05 TRON anchor cycle | 10 | 7 | Yes — partial credit if TronAnchorTx submitted but not confirmed due to sandbox block timing |
| L-06 Fee market response | 10 | 7 | No — correct fee market log is required; assertion without log receives zero |
| L-07 Confirmation depth verification | 10 | 7 | No — depth verification record must be machine-produced |
| L-08 Re-org simulation | 10 | 7 | No — CASE_ELEVATED must be opened within exercise time window |
| L-09 Evidence pack construction | 10 | 7 | Yes — partial credit if one of the three records in the pack fails sovereign standard, provided candidate identifies the failing condition |
| L-10 Wallet management and rate limiting | 10 | 7 | No — both wallet alert and rate limit reduction must be documented |
| LA-01 Multi-chain anchor verification | 15 | 11 | Yes — partial credit for two of three chains verified if third fails due to infrastructure |
| LA-02 Evidence recovery simulation | 15 | 11 | No — co-signature record required; invocation without co-signature receives zero |
| LA-03 SLO breach response simulation | 15 | 11 | No — CASE_ELEVATED and corridor hold must both be documented within time window |

**Total session marks:** 145 marks (L-01 through L-10 = 100; LA-01 through LA-03 = 45). Pass threshold: 87 marks (60%).

### 11.1 Invigilator marking guidance

**Timing.** Each exercise has a stated time budget. If the candidate exceeds the time budget, the invigilator notes the overrun in the session record but does not interrupt the candidate mid-exercise. Time overruns are noted as a proficiency observation and do not directly reduce marks for the current exercise, but the invigilator reduces the session time available for remaining exercises by the amount overrun.

**Evidence authenticity.** The invigilator verifies that evidence artefacts are machine-produced (JSON output files with valid LICK signatures) and not manually composed. Manually composed JSON artefacts receive zero marks for the evidence criterion regardless of their content. The invigilator performs a spot-check of the LICK signature on at least three artefacts per session.

**Bond of Honour.** The invigilator observes candidate conduct throughout the session. Any of the following constitutes an immediate Bond infraction resulting in session termination and Bond Court referral: fabrication of a machine output, use of unauthorised materials, impersonation of another persona, or refusing to comply with invigilator instruction.

**Partial credit.** Partial credit is only available where indicated in the table above. For partial credit to be awarded, the candidate must (a) produce the artefact for the portion of the exercise that succeeded; and (b) explicitly document in the artefact metadata or a separate observation note why the full criterion was not met. Silent failures receive no partial credit.


## 12. Session Preparation Checklist (Invigilator)

The invigilator completes the following checklist before admitting candidates to the laboratory session.

1. Verify that the sandbox corridor corridor:sandbox:external-anchors-p is active and accessible.
2. Confirm that all four adapter modules (KoreChain, Bitcoin, Ethereum, TRON) are running and returning healthy responses.
3. Confirm that the FeeMarketOracle is returning readings for all three external chains.
4. Confirm that the sandbox AnchorWallet balances exceed the reserve floor for all three external chains.
5. Confirm that the ForensicLedger is active for the TRON sandbox instance.
6. Confirm that the Sentinel system is operational and can accept case submissions from candidate personas.
7. Confirm that candidate personas have been provisioned with entitlement:external-anchors:practitioner for corridor:sandbox:external-anchors-p and that entitlements are not expired.
8. Confirm that the Bond ledger session record has been opened and that the session opening time is recorded.
9. Distribute lab runbook access codes (if applicable for digital runbook variant).
10. Brief candidates on Bond of Honour obligations, timing rules, and incident reporting procedure.

The invigilator signs the session opening record on the Bond ledger. The session is not open until the invigilator's Bond ledger signature is present.


## 13. Common Candidate Errors by Exercise

| Exercise | Common error | Correct action |
|---|---|---|
| L-01 | Skipping pre-flight items 6–10 (wallet checks) | All 15 pre-flight items are mandatory; partial pre-flight fails the exercise |
| L-02 | Checking nchor_tx_id before the 90-second SLO window has elapsed | Wait for the SLO window; check after 90 seconds |
| L-03 | Using the regtest Bitcoin fee rate without querying FeeMarketOracle | Always query oracle first; log the reading before constructing the fee bid |
| L-04 | Forgetting to check observer_cosign=true in the pass criterion | observer_cosign is a required sovereign evidence condition for Ethereum records |
| L-05 | Treating TronAnchorTx confirmation as optional | Confirmation must reach sovereign depth; pending state is not sovereign evidence |
| L-06 | Logging only one fee scenario | The exercise requires two scenarios: normal and high-congestion |
| L-07 | Using the default confirmation depth without checking the corridor configuration | Always retrieve the corridor-specific ConfirmationDepth before verifying |
| L-08 | Opening CASE_OPEN instead of CASE_ELEVATED for a ReorgWindow breach | ReorgWindow breach is always CASE_ELEVATED |
| L-09 | Including a record with nchor_pending=true in the evidence pack | Pending records are not sovereign evidence; exclude and flag for resolution |
| L-10 | Halting anchor submissions without opening a Sentinel case | Case must be opened before halting; the halt is documented in the case |
| LA-01 | Treating successful anchor on two chains as sufficient | All three chains must be verified; document which chain failed and why |
| LA-02 | Invoking EvidenceRecoveryKit without co-signature token | Kit requires Sovereign Auditor co-signature; obtain token from invigilator |
| LA-03 | Issuing corridor hold after escalating to Sovereign Auditor | Hold must be issued within 5 minutes of breach detection; do not wait for escalation response |


## 14. Laboratory Evidence Bundle Structure

The evidence bundle submitted at the end of each session must have the following directory structure:

`
evidence-bundle/
  session-<date>-<candidate-persona>/
    pre-flight/
      preflight-attestation.json
    L-01/
      activation-result.json
      attestation.json
    L-02/
      anchor-record-korechain.json
      attestation.json
    L-03/
      btc-anchor-record.json
      opreturn-decode.json
      attestation.json
    L-04/
      eth-anchor-record.json
      contract-query.json
      merkle-proof.json
      attestation.json
    L-05/
      tron-anchor-record.json
      tron-tx-decode.json
      forensic-ledger-ref.json
      attestation.json
    L-06/
      fee-oracle-log-normal.json
      fee-oracle-log-congested.json
      attestation.json
    L-07/
      confirmation-depth-record.json
      attestation.json
    L-08/
      reorg-simulation-record.json
      case-elevated-record.json
      attestation.json
    L-09/
      evidence-pack.json
      completeness-check.json
      attestation.json
    L-10/
      wallet-balance-alert.json
      rate-limit-adjustment-record.json
      attestation.json
    advanced/ (if attempted)
      LA-01/
        multi-chain-verification.json
        attestation.json
      LA-02/
        recovery-kit-invocation.json
        co-signature-record.json
        recovery-result.json
        attestation.json
      LA-03/
        slo-breach-record.json
        case-elevated-record.json
        corridor-hold-record.json
        attestation.json
    session-close-attestation.json
`

Each ttestation.json file must be LICK-signed by the candidate persona and must contain: exercise_id, corridor_id, candidate_persona, session_date, pass_criteria_met (boolean array), and 	imestamp. The bundle root must contain a session-close-attestation.json signed by both the candidate persona and the invigilator persona.

*End of lab runbook appendices.*


## 15. Session Completion Criteria

A session is considered complete and the evidence bundle is eligible for submission when all of the following conditions hold:

1. All mandatory exercises (L-01 through L-10) have been attempted. An exercise that was not attempted receives zero marks; partial attempts receive partial credit as specified in the rubric.
2. At least one advanced exercise (LA-01, LA-02, or LA-03) has been attempted. Candidates who have not attempted any advanced exercise may not claim distinction grading.
3. The session-close-attestation.json has been LICK-signed by the candidate persona and countersigned by the invigilator persona.
4. All ttestation.json files are present in the bundle structure.
5. The bundle has been archived to the Academy Corridor evidence store.

The invigilator does not accept evidence bundles that are missing the session-close-attestation.json co-signature. A bundle submitted without the invigilator co-signature is treated as unsigned and receives zero marks for the Bond of Honour criterion across all exercises.


## 16. Grading Scale

| Session score | Grade | Implication |
|---|---|---|
| 90–100% | Distinction | Candidate proceeds directly to written examination; no remedial work required |
| 75–89% | Merit | Candidate proceeds to written examination |
| 60–74% | Pass | Candidate proceeds to written examination; invigilator notes areas for revision |
| Below 60% | Resit required | Candidate must resit the failed exercises before proceeding to written examination |

Distinction grading requires: a session score of 90% or above AND at least one advanced exercise completed at or above pass threshold. Candidates who score 90% or above without an advanced exercise receive Merit grading, not Distinction.

*End of session completion criteria.*
