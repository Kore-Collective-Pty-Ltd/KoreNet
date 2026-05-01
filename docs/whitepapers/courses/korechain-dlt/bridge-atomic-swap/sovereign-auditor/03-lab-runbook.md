# KoreChain-DLT — Bridge & Atomic Swap — Sovereign Auditor (KN-SA-DLT-BAS) — Laboratory Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory component of the KoreChain-DLT Bridge & Atomic Swap Sovereign Auditor credential (`KN-SA-DLT-BAS`). It covers the sandbox corridor topology, the pre-flight checklist, ten numbered lab exercises (L-01 through L-10), three advanced exercises for progression preparation, laboratory invariants, incident doctrine, and the submission and evaluation rubric.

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

Candidates work on the sovereign sandbox corridor `corridor:sandbox:bridge-atomic-swap-sa`. The corridor is isolated from production; its inventory is sandbox inventory; its counterparties are sovereign-controlled test agents.

### 3.2 Sandbox credentials

Each candidate receives the following at cohort opening:

- KoreID persona: `persona:kn:sandbox:bridge-atomic-swap:sa:candidate-<NNN>`
- Sovereign client config: `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle: `lick-family:sandbox:bridge-atomic-swap:sa:<NNN>`
- Track entitlements: `entitlement:bridge-atomic-swap:sandbox:sa`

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
6. Track entitlements visible: `entitlement:bridge-atomic-swap:sandbox:sa`.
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

**Outcome mapping.** LO-BAS-SA-01.

**Objective.** Demonstrate sovereign handling of `HTLC` within `KoreBridge`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap review \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-02.

**Objective.** Demonstrate sovereign handling of `SwapProposal` within `KoreVault`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-1 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap attest \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-03.

**Objective.** Demonstrate sovereign handling of `BridgeCustodyKey` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-2 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap anchor \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-04.

**Objective.** Demonstrate sovereign handling of `ClaimProofWindow` within `KoreNation (corridor plane)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-3 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap evidence \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-05.

**Objective.** Demonstrate sovereign handling of `ReentrancyGuard` within `KoreBridge`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-4 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap status \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-06.

**Objective.** Demonstrate sovereign handling of `SovereignIntervention` within `KoreVault`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-5 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap review \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-07.

**Objective.** Demonstrate sovereign handling of `BridgeInventory` within `KoreChain`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-6 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap attest \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-08.

**Objective.** Demonstrate sovereign handling of `SwapTelemetry` within `KoreNation (corridor plane)`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-7 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap anchor \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-09.

**Objective.** Demonstrate sovereign handling of `PartialFillBuffer` within `KoreBridge`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-8 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap evidence \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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

**Outcome mapping.** LO-BAS-SA-10.

**Objective.** Demonstrate sovereign handling of `FeeRouter` within `KoreVault`.  Produce a machine-verifiable evidence artefact showing correct invocation and state transition.

**Pre-conditions.** Pre-flight complete. Prior exercises L-01 through L-9 passed.

**Sovereign commands.**

```bash
korecli bridge-atomic-swap status \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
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



## 6. Sovereign Auditor — Audit Practice Exercises (L-11 — L-15)

These five exercises are specific to the Sovereign Auditor tier. They do not replicate the operational exercises of lower tiers. They test the auditor's ability to review evidence bundles, classify findings, verify committee endorsements, and form opinions — the three distinctive competencies of the `KN-SA-DLT-BAS` credential. All five must be completed before the mock examination sitting.

### 6.1 L-11 — BridgeAuditBundle Completeness Review

**Outcome mapping.** LO-BAS-SA-11.

**Objective.** Receive a synthetic `BridgeAuditBundle` from the invigilator and conduct a full mandatory-section completeness check per handbook §5.1. Produce a signed written completeness report identifying all deficient sections and classifying each deficiency against the correct finding category.

**Pre-conditions.** All L-01 through L-10 exercises passed. Handbook §5.1 studied.

**Bundle delivery.** The invigilator provides a pre-prepared synthetic bundle at `/home/candidate/audit-bundles/L-11-bundle.json`. The bundle contains two intentional deficiencies; the candidate must identify both without prior knowledge of which sections are affected.

**Review procedure.**

```bash
# Verify bundle receipt and integrity
korecli audit bundle verify \
  --bundle /home/candidate/audit-bundles/L-11-bundle.json \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
  --persona $CANDIDATE_PERSONA \
  --out ./evidence/L-11/bundle-verify.json

# Extract section manifest
korecli audit bundle sections \
  --bundle /home/candidate/audit-bundles/L-11-bundle.json \
  --out ./evidence/L-11/section-manifest.json

# Cross-check each mandatory section against handbook §5.1 table
# Each section must appear in the manifest with anchor_present=true where required
# Deficient sections: produce finding record with category and handbook reference
```

**Pass criteria.**

- Both deficient sections identified by name and handbook §5.1 reference.
- Each deficiency classified as EVIDENCE-GAP-CRITICAL (material) or EVIDENCE-GAP-MINOR (non-material) with justification.
- Completeness report produced at `./evidence/L-11/completeness-report.md` and LICK-signed.
- Non-deficient sections documented as compliant with evidence references.
- Time within 60 minutes.

**Failure branches.**

- Bundle hash mismatch on verify → do not proceed; open CUSTODY-BREACH finding immediately; inform invigilator.
- Manifest extraction failure → invigilator provides the manifest directly; document the tool failure in the session log.

**Evidentiary artefacts.**

- `bundle-verify.json` — hash verification result.
- `section-manifest.json` — extracted section list.
- `completeness-report.md` — signed completeness report with all findings.
- Evidence bundle at `/home/candidate/evidence/L-11/`.

**Time budget.** 60 minutes.

---

### 6.2 L-12 — Finding Classification and Severity Matrix Application

**Outcome mapping.** LO-BAS-SA-12.

**Objective.** Receive a set of ten synthetic finding descriptions from the invigilator. Classify each finding by category, default severity, applicable override conditions, and final severity per handbook §8. Produce a classification table with supporting justification for every finding where an override is applied.

**Pre-conditions.** L-11 passed. Handbook §8 studied.

**Finding set delivery.** Ten finding descriptions are provided at `/home/candidate/audit-bundles/L-12-findings.json`. The set is designed to include: at least one ANCHOR-GAP with a gap duration that triggers the SEV-1 override; at least one GOVERNANCE-BREACH with quorum=0 (SEV-1 override); at least one DRIFT-ALERT that has persisted across two cycles (SEV-2 override); and at least three findings where no override applies.

**Classification procedure.**

```bash
# Review finding descriptions
cat /home/candidate/audit-bundles/L-12-findings.json

# Produce classification table at ./evidence/L-12/classification-table.md
# For each finding record:
#   finding_id | category | default_severity | override_triggered | override_condition | final_severity | justification
```

**Expected output format (illustrative).**

```
Finding    | Category           | Def Sev | Override? | Condition                  | Final Sev
F-L12-001  | ANCHOR-GAP         | SEV-2   | Yes       | Gap = 72 min (exceeds 60)  | SEV-1
F-L12-002  | GOVERNANCE-BREACH  | SEV-2   | Yes       | Quorum = 0                 | SEV-1
F-L12-003  | DRIFT-ALERT        | SEV-3   | Yes       | Persists across 2 cycles   | SEV-2
F-L12-004  | PROCESS-BREACH     | SEV-2   | No        | Administrative only        | SEV-3
```

**Pass criteria.**

- All ten findings classified with correct category and default severity.
- Override conditions applied correctly on every finding where the scenario triggers them.
- At least 8 of 10 correctly classified for pass credit; all 10 for distinction credit.
- Classification table produced and LICK-signed.
- Time within 45 minutes.

**Evidentiary artefacts.**

- `classification-table.md` — full classification table with justifications.
- Evidence bundle at `/home/candidate/evidence/L-12/`.

**Time budget.** 45 minutes.

---

### 6.3 L-13 — Audit Opinion Formation

**Outcome mapping.** LO-BAS-SA-13.

**Objective.** Receive a synthetic findings register and a regulatory compliance attestation set. Apply the opinion-formation matrix from handbook §5.5 to determine the correct opinion class. Draft the executive summary section and the regulatory compliance section of a Board Audit Report per handbook §5.4 structure.

**Pre-conditions.** L-12 passed. Handbook §5.4 and §5.5 studied.

**Input materials.** The invigilator provides:

- Findings register at `/home/candidate/audit-bundles/L-13-findings-register.json` — eight findings spanning three severity levels, with one SEV-1 finding already marked as remediated.
- Regulatory compliance attestations at `/home/candidate/audit-bundles/L-13-regulatory.json` — three anchors fully satisfied; one partially satisfied; one not satisfied.

**Opinion formation procedure.**

```bash
# Review findings register
cat /home/candidate/audit-bundles/L-13-findings-register.json

# Review regulatory compliance attestations
cat /home/candidate/audit-bundles/L-13-regulatory.json

# Apply opinion-formation matrix from handbook §5.5
# Draft executive summary at ./evidence/L-13/executive-summary.md
# Draft regulatory compliance section at ./evidence/L-13/regulatory-section.md
# State final opinion class with justification
```

**Pass criteria.**

- Correct opinion class identified and justified with reference to the opinion-formation matrix.
- Executive summary contains all six required elements per handbook §5.4: audit period, modules in scope, opinion class, finding count by severity, regulatory anchor summary, Board action required.
- Regulatory compliance section addresses all five anchors with correct satisfaction status and evidence references.
- Opinion class held and defended in the post-exercise debrief when examiner challenges the class.
- Time within 60 minutes.

**Failure branches.**

- Candidate forms the opinion before reviewing all regulatory attestations → the invigilator notes this as a procedural breach; the opinion may still be correct but the candidate receives a Bond observation in the session log.

**Evidentiary artefacts.**

- `executive-summary.md` — Board executive summary, LICK-signed.
- `regulatory-section.md` — regulatory compliance section.
- Evidence bundle at `/home/candidate/evidence/L-13/`.

**Time budget.** 60 minutes.

---

### 6.4 L-14 — WitnessCommittee Endorsement Verification

**Outcome mapping.** LO-BAS-SA-14.

**Objective.** Receive a synthetic WitnessCommittee endorsement register containing 15 endorsements. Verify each endorsement against the declared quorum threshold and the active committee roster for the period. Produce a WITNESS-BREACH finding record for every non-compliant endorsement, with correct category (WITNESS-BREACH-CRITICAL vs WITNESS-BREACH-PARTIAL), severity, and recommended remediation.

**Pre-conditions.** L-11 through L-13 passed. Handbook §5.3 studied.

**Input materials.** Endorsement register at `/home/candidate/audit-bundles/L-14-witness-register.json`. Quorum threshold: 3 of 5. The register contains intentional anomalies: one endorsement with zero signatures (WITNESS-BREACH-CRITICAL); two endorsements with fewer than three but more than zero signatures (WITNESS-BREACH-PARTIAL); one endorsement with a signature from a member not on the active committee roster.

```bash
# Retrieve WitnessCommittee roster for the audit period
korecli korechain committee roster \
  --corridor corridor:sandbox:bridge-atomic-swap-sa \
  --period L14-period \
  --out ./evidence/L-14/committee-roster.json

# Verify all endorsements against roster and quorum threshold
korecli audit witness verify \
  --register /home/candidate/audit-bundles/L-14-witness-register.json \
  --roster ./evidence/L-14/committee-roster.json \
  --quorum-threshold 3 \
  --out ./evidence/L-14/witness-verification.json

# Inspect failed verifications
korecli audit witness inspect \
  --results ./evidence/L-14/witness-verification.json \
  --filter status=FAIL \
  --out ./evidence/L-14/witness-failures.json
```

**Pass criteria.**

- All non-compliant endorsements identified, including the out-of-roster signer anomaly.
- WITNESS-BREACH finding records produced for each non-compliant endorsement with correct category and severity.
- Compliant endorsements confirmed with evidence references.
- The zero-signature endorsement classified as WITNESS-BREACH-CRITICAL (SEV-1); partial-quorum endorsements as WITNESS-BREACH-PARTIAL (SEV-2).
- Verification result LICK-signed and archived.
- Time within 45 minutes.

**Evidentiary artefacts.**

- `committee-roster.json` — active roster for the period.
- `witness-verification.json` — verification results for all 15 endorsements.
- `witness-failures.json` — failing endorsements with finding records.
- Evidence bundle at `/home/candidate/evidence/L-14/`.

**Time budget.** 45 minutes.

---

### 6.5 L-15 — LICK Chain Integrity Verification

**Outcome mapping.** LO-BAS-SA-15.

**Objective.** Receive a synthetic `BridgeAttestation` series containing 20 records. Verify the LICK signing chain for integrity. Identify any record where the signing falls below the HMAC-SHA256 floor or where the chain is broken. Produce an INTEGRITY-FAILURE finding for each anomaly.

**Pre-conditions.** All L-11 through L-14 passed. Handbook §9 studied.

**Input materials.** Attestation series at `/home/candidate/audit-bundles/L-15-attestations.json`. The series contains two intentional anomalies: one record signed below the HMAC-SHA256 floor (using a weaker algorithm); one record with a broken chain (hash of the previous record does not match).

```bash
# Verify LICK signing chain for all records in the series
korecli lick chain verify \
  --series /home/candidate/audit-bundles/L-15-attestations.json \
  --key-family lick-family:sandbox:bridge-atomic-swap:sa:$CANDIDATE_ID \
  --floor hmac-sha256 \
  --out ./evidence/L-15/chain-verification.json

# Inspect records with verification_status=FAIL
korecli lick chain inspect \
  --results ./evidence/L-15/chain-verification.json \
  --filter status=FAIL \
  --out ./evidence/L-15/chain-failures.json
```

**Pass criteria.**

- Both anomalous records identified by record ID and anomaly type (below-floor signature; chain break).
- INTEGRITY-FAILURE finding records produced for each anomaly with correct description and SEV-1 classification (INTEGRITY-FAILURE is always SEV-1).
- Compliant records confirmed with verification status.
- Verification result LICK-signed and archived.
- Time within 45 minutes.

**Evidentiary artefacts.**

- `chain-verification.json` — verification results for all 20 records.
- `chain-failures.json` — anomalous records with INTEGRITY-FAILURE finding records.
- Evidence bundle at `/home/candidate/evidence/L-15/`.

**Time budget.** 45 minutes.

---

## 7. Advanced Exercises (Progression Preparation)

### 7.1 AL-01 — Advanced: BridgeAttestation

**Objective.** Explore edge-case behaviour of `BridgeAttestation` in `KoreVault`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `BridgeAttestation` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 7.2 AL-02 — Advanced: CorridorWhitelist

**Objective.** Explore edge-case behaviour of `CorridorWhitelist` in `KoreChain`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `CorridorWhitelist` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.


### 7.3 AL-03 — Advanced: SwapRefundPath

**Objective.** Explore edge-case behaviour of `SwapRefundPath` in `KoreNation (corridor plane)`.  This exercise is unguided; the candidate works without step-by-step prompts and produces an evidence bundle meeting the next-tier standard.

**Scenario hint.** Invoke `SwapRefundPath` in a way that produces a `CASE_ELEVATED` in Sentinel, then document the recovery path without invoking `SovereignIntervention`. The candidate must demonstrate that the recovery path is sovereign, attributable, and anchored.

**Time budget.** 45 minutes.



## 8. Laboratory Invariants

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
11. For L-11: The completeness report must identify all deficient bundle sections and classify each deficiency before the session closes; no unclassified deficiency may remain in the evidence bundle.
12. For L-12: Every finding in the classification table must carry a final severity; the `override_triggered` column must be explicitly populated (`true` or `false`) for every finding, not left blank.
13. For L-13: The executive summary must contain all six required elements from handbook §5.4 before the opinion class is stated; an opinion stated before all six elements are present is treated as procedurally invalid in the session record.
14. For L-14: The out-of-roster signer anomaly must be recorded as a separate WITNESS-BREACH-PARTIAL finding distinct from the quorum-count breach; conflating them into a single finding is a classification error.
15. For L-15: A below-floor signing anomaly and a chain-break anomaly must be classified as separate INTEGRITY-FAILURE types; they share the same finding category but carry distinct remediation requirements and must not be merged.

## 9. Incident Doctrine

If a systemic incident occurs during a lab session, candidates:

1. Stop the current exercise immediately; preserve the current state.
2. Inform the invigilator at once.
3. The invigilator opens a session incident record in the Bond ledger.
4. Candidates do not attempt workarounds; all actions are logged.
5. The invigilator escalates to the Academy infrastructure team.
6. Time lost to a systemic incident is credited by the Board of Examiners on application.

## 10. Submission and Evaluation Rubric

After each session, candidates archive evidence bundles and submit via the Academy Corridor for evaluation.

**Core lab sessions (L-01 through L-10) and advanced exercises (AL-01 through AL-03).**

| Criterion | Weight |
|---|---:|
| Evidence artefact present and machine-verifiable | 30% |
| Correct state transitions documented | 25% |
| Doctrinal pillar cited correctly | 20% |
| Failure branches explored and documented | 15% |
| Bond of Honour maintained throughout | 10% |

**Sovereign auditor exercises (L-11 through L-15).**

| Criterion | Weight |
|---|---:|
| All deficiencies or anomalies correctly identified | 30% |
| Finding classification correct (category, severity, override) | 25% |
| Written output (completeness report, classification table, executive summary) meets §5.4 structure | 20% |
| Cross-module implications noted where applicable | 15% |
| Bond of Honour maintained throughout (no pre-emptive opinions; no conclusions before evidence complete) | 10% |

Pass threshold per session: 60%. Candidates failing a session may re-sit with fresh evidence under invigilator supervision.

## 11. Closing Statement

The laboratory exercises in this runbook anchor the candidate's doctrinal understanding to production-faithful experience. Every exercise produces evidence; every piece of evidence is sovereign. The standard set here is the standard maintained throughout the holder's career.

*End of lab runbook.*
