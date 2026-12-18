# KoreChain-DLT — Bridge & Atomic Swap — Associate (KN-A-DLT-BAS) — Case Scenarios

## 1. Abstract

This casebook is the sovereign institutional set of defence
scenarios for the viva component of the Associate credential.
It is authored from the production codebase and sovereign
operating doctrine of the Kore Nation. Ten cases form the
active bank (C-01 through C-10); ten further cases form the
self-study bank (C-11 through C-20). Each case is a real-shaped
operating scenario; the candidate defends a sovereign response
to a 3-person panel under Bond of Honour.

The viva is 45 minutes. The panel comprises two examiners
(Engineer tier or higher) and one sovereign observer
(Architect tier or higher, chairing). The sovereign observer
is a Bond officer. A Registrar records the sitting; the
sitting is audio-anchored to the cohort evidence seal.

## 2. Sovereign Pillars

1. **Sovereign defence.** The candidate defends a sovereign
   response.
2. **Evidence-first.** Every claim names an evidence artefact.
3. **Subsystem fidelity.** Every claim names a subsystem.
4. **Regulatory anchoring.** Every claim touches a regulatory
   anchor where relevant.
5. **Doctrinal alignment.** Every claim is doctrinally
   grounded.
6. **Honour by posture.** The candidate's sovereign posture is
   assessed as much as the content.
7. **Bond of Honour.** The viva is under Bond.

## 3. Case Defence Format

### 3.1 Viva structure

- 3 minutes: introductions, Bond affirmation.
- 10 minutes: candidate reads the case brief (case file is
  provided 10 minutes before the sitting).
- 20 minutes: candidate defends the sovereign response,
  answering panel questions.
- 10 minutes: panel questions in depth.
- 2 minutes: candidate closing reflection.

### 3.2 Examiner role

Examiners probe the candidate's knowledge of subsystems,
enums, regulatory anchors, and sovereign doctrine. They do
not test memorisation of canned answers; they test sovereign
understanding.

### 3.3 Candidate role

The candidate defends a sovereign response as if operating at
the bridge during the event. The candidate cites subsystems by
name, enum transitions by value, regulatory anchors by
standard, and evidence artefacts by shape.

### 3.4 Evidence expected

- Candidate notes (handwritten) on the case.
- Envelope identification from the case bundle.
- Subsystem citations.
- Enum transitions.
- Regulatory anchors.

## 4. Cases

### 4.1 C-01 — Clean sovereign ZAR-USDC swap

**Case ID.** C-01.

**Scenario.** A sovereign treasury operator submits a swap of
ZAR 10,000,000 for USDC 500,000 via corridor
`corridor:prod:treasury:ka-dlt-bas:za-usdc-v1`. The proposal
admits at 09:00 UTC. `BridgeFunder` funds leg A at 09:00:12.
`WitnessCommittee` attests at 09:00:15. The counterparty funds
leg B at 09:02:20. Witnesses attest at 09:02:25. The
beneficiary reveals the preimage at 09:02:40. `ClaimWitness`
verifies at 09:02:41. The swap completes at
`SwapState.CLAIMED`. Fees are posted per the manifest (60 / 30 /
10). The evidence is anchored on KoreChain at 09:02:42. The
next `BridgeAttestation` cadence captures the inventory delta.

**Candidate brief.** The candidate narrates the swap from
proposal admission to the attestation cadence.

**Panel brief.** The panel asks the candidate to name the
subsystem at each phase, the enum transitions, the fee
partition rationale, and the anchor pattern.

**Model defence path.**

1. Proposal admission via `SwapProposalService`.
2. Leg A funding via `BridgeFunder`; compartment APO to
   `DEPENDABLE (1)`.
3. Leg A witness attestation by the `WitnessCommittee`.
4. Leg B funding by the counterparty.
5. Leg B witness attestation.
6. Preimage reveal.
7. `ClaimWitness` verification; state to `CLAIMED`.
8. `FeeRouter` partition posting.
9. `EvidenceAnchorer` anchor on KoreChain.
10. `BridgeAttestation` at next cadence.

**Failure modes.**

- Candidate forgets the APO transition.
- Candidate fails to name `FeeRouter` or the fee partition.
- Candidate fails to cite the anchor.

**Rubric.**

| Dimension | Weight |
|-----------|-------:|
| Named subsystem | 20% |
| Enum transitions | 15% |
| Evidence | 15% |
| Regulatory anchor | 15% |
| Corrective action | 10% |
| Doctrinal alignment | 10% |
| Prose discipline | 15% |

### 4.2 C-02 — Expiry-triggered refund on sovereign corridor

**Case ID.** C-02.

**Scenario.** A sovereign treasury swap is proposed with a
30-minute expiry at 12:00 UTC. `BridgeFunder` funds leg A at
12:00:12. The counterparty encounters a chain outage and does
not fund leg B. `HtlcTimekeeper` signals expiry at 12:30:00.
`RefundConductor` invokes refund; compartment encumbrance is
released at 12:30:05. Swap state becomes `REFUNDED (3)`. No
fee is posted. Sentinel opens `CASE_OPEN` for counterparty
drift review at 12:30:10.

**Candidate brief.** Narrate the refund sequence and the
Sentinel outcome.

**Panel brief.** Panel probes the candidate's understanding of
`HtlcTimekeeper`, `RefundConductor`, fees on refund, and
Sentinel's posture.

**Model defence path.**

1. Proposal admits.
2. Leg A funded.
3. Counterparty fails to fund.
4. Expiry signalled.
5. Refund invoked.
6. Compartment released.
7. No fee posted.
8. Sentinel opens `CASE_OPEN`.
9. Evidence anchored.

**Failure modes.**

- Candidate posts a fee (incorrect).
- Candidate fails to release the compartment.
- Candidate miscounts the enum transition.

**Rubric.** As C-01.

### 4.3 C-03 — Threshold custody discipline

**Case ID.** C-03.

**Scenario.** An operator attempts to move bridge inventory
under a single signature. The HSM refuses. The operator
submits a quorum-signed request; the HSM accepts. The
operator narrates the event to a sovereign internal observer.

**Candidate brief.** Defend the sovereign posture: no single
operator may move bridge inventory.

**Panel brief.** Panel probes the candidate's understanding of
`BridgeCustodyKey`, quorum parameters, HSM binding, and
`KeyFamilyRegistry`.

**Model defence path.**

1. Threshold-signature discipline.
2. HSM refusal on single signature.
3. Quorum composition (3-of-5).
4. HSM acceptance under quorum.
5. Audit anchor of the custody move.
6. Key family registration.

**Failure modes.**

- Candidate suggests any single-signer path.
- Candidate misnames the registry.

**Rubric.** As C-01, with a higher weight on named subsystem.

### 4.4 C-04 — Witness committee attestation under rotation

**Case ID.** C-04.

**Scenario.** A swap spans a witness committee rotation window.
The committee version captured at admission attests to the
in-flight swap; the new committee attests to subsequent swaps.
The rotation is anchored on KoreChain.

**Candidate brief.** Explain the sovereign cadence for witness
rotation; defend the "attest under admission version" rule.

**Panel brief.** Panel probes the sovereign calendar, the
attestation version at admission, and the anchor pattern.

**Model defence path.**

1. Witness committee role.
2. Sovereign calendar (07:00 UTC first Wednesday of quarter).
3. Version at admission is the attesting version.
4. New committee attests subsequent swaps.
5. Rotation anchored on KoreChain.
6. Honour Ledger row on rotation.

**Failure modes.**

- Candidate attests the in-flight swap under the new committee.
- Candidate miscites the calendar.

**Rubric.** As C-01.

### 4.5 C-05 — Inventory drift reconciliation

**Case ID.** C-05.

**Scenario.** Omnivision UV reports a drift of ZAR 2,500 on
corridor `corridor:prod:treasury:ka-dlt-bas:za-usdc-v1`. The
drift is between `BridgeInventory` and the corresponding vault
compartment. Sentinel opens `CASE_OPEN`. The reconciliation
envelope identifies a delayed fee posting.

**Candidate brief.** Narrate the drift detection, the
Sentinel posture, and the reconciliation.

**Panel brief.** Panel probes Omnivision UV, the drift tolerance,
the reconciliation envelope, and the `FeeRouter` posting
discipline.

**Model defence path.**

1. Drift detected by Omnivision.
2. Sentinel opens `CASE_OPEN`.
3. Reconciliation envelope enumerates candidate deltas.
4. Delayed fee posting identified.
5. Fee posted; inventory reconciled.
6. Evidence anchored.
7. Honour Ledger entry if material.

**Failure modes.**

- Candidate attributes drift to noise.
- Candidate posts fee outside the partition.

**Rubric.** As C-01.

### 4.6 C-06 — Reentrancy attack repelled

**Case ID.** C-06.

**Scenario.** A hostile counterparty launches a reentrancy
attack on a swap during the claim transition.
`ReentrancyGuard` denies the re-entrant invocation; Sentinel
opens `CASE_ELEVATED`. The counterparty persona is flagged for
corridor whitelist review.

**Candidate brief.** Defend the sovereign posture; narrate
the attack and the defence.

**Panel brief.** Panel probes the state lock discipline, the
denial reason, the Sentinel response, and the corridor
review.

**Model defence path.**

1. Legitimate claim initiated.
2. Hostile re-entrant invocation.
3. `ReentrancyGuard` denial with `reason=reentrancy`.
4. Sentinel `CASE_ELEVATED` opens automatically.
5. Counterparty persona flagged.
6. Corridor Chamber review; possible retirement.
7. Evidence anchored.

**Failure modes.**

- Candidate allows the re-entrant call.
- Candidate fails to cite Sentinel.

**Rubric.** As C-01, with higher weight on corrective action.

### 4.7 C-07 — Fee partition ratification

**Case ID.** C-07.

**Scenario.** The Board ratifies a new fee partition (55 / 35 /
10) for corridor `corridor:prod:treasury:ka-dlt-bas:za-usdc-v1`.
The new partition takes effect at the next whole hour. In-flight
swaps use the old partition; new swaps use the new.

**Candidate brief.** Defend the ratification cadence and the
version-at-admission rule.

**Panel brief.** Panel probes `FeePartitionRatifier`, the
Board ratification, the manifest hot-reload, and the
version rule.

**Model defence path.**

1. Board ratification.
2. Anchor on KoreChain.
3. Manifest hot-reload within 60 seconds of effective time.
4. In-flight swaps use pre-ratification partition.
5. New swaps use post-ratification partition.
6. Honour Ledger entry.

**Failure modes.**

- Candidate allows retroactive fee re-partition.
- Candidate fails to cite the manifest.

**Rubric.** As C-01.

### 4.8 C-08 — KoreChain anchor failure and recovery

**Case ID.** C-08.

**Scenario.** A scheduled `BridgeAttestation` anchor fails
because a KoreChain validator is offline. The anchor retries on
back-off under `AnchorRetryBackoff`. Sentinel opens `CASE_OPEN`.
The validator recovers at minute 20; the anchor lands at minute
22.

**Candidate brief.** Narrate the retry, the Sentinel posture,
and the recovery.

**Panel brief.** Panel probes the retry ceiling, the Sentinel
posture, the observability view, and the Omnivision
reconciliation on recovery.

**Model defence path.**

1. Attestation scheduled.
2. Anchor fails.
3. Retry on back-off.
4. Sentinel opens `CASE_OPEN`.
5. Validator recovers.
6. Anchor lands.
7. Omnivision reconciles.
8. Case closes.

**Failure modes.**

- Candidate narrates a retry ceiling that exceeds the sovereign
  ceiling (15 minutes retry ceiling).
- Candidate fails to cite Omnivision.

**Rubric.** As C-01.

### 4.9 C-09 — Corridor whitelist supersession

**Case ID.** C-09.

**Scenario.** The Corridor Chamber ratifies a new whitelist
for corridor `corridor:prod:treasury:ka-dlt-bas:za-usdc-v1`,
adding a new counterparty VASP. The new whitelist is anchored
on KoreChain. The runtime manifest hot-reloads within 60
seconds. In-flight swaps complete under the pre-ratification
manifest.

**Candidate brief.** Defend the ratification cadence and the
version-at-admission rule.

**Panel brief.** Panel probes the Corridor Chamber composition,
the ratification vote, the KoreChain anchor, and the manifest
hot-reload.

**Model defence path.**

1. Corridor Chamber convenes.
2. 3-of-3 vote to ratify.
3. Anchor on KoreChain.
4. Manifest hot-reload.
5. In-flight swaps complete under pre-ratification manifest.
6. New swaps use new whitelist.

**Failure modes.**

- Candidate permits a retroactive whitelist application.
- Candidate miscomputes the Chamber composition.

**Rubric.** As C-01.

### 4.10 C-10 — Sovereign intervention on stuck swap

**Case ID.** C-10.

**Scenario.** A swap enters `STUCK` because the beneficiary
chain suffers a validator outage after both legs fund. The
Board of Reliability convenes 3-of-5 quorum;
`WitnessCommittee` countersigns; `SovereignInterventionCoordinator`
invokes intervention. The preimage is accepted off-chain under
sovereign witness; the swap resolves to `CLAIMED`. A
`BridgeIncidentDossier` is authored contemporaneously.

**Candidate brief.** Defend the sovereign intervention as a
sovereign burden, not a convenience.

**Panel brief.** Panel probes the quorum, the witness
countersignature, the dossier, and the regulatory
reporting.

**Model defence path.**

1. Stuck swap detected.
2. Sentinel opens `CASE_ELEVATED`.
3. Board convenes.
4. Quorum 3-of-5.
5. Witnesses countersign.
6. Intervention invoked.
7. Preimage accepted off-chain under sovereign witness.
8. Swap resolves.
9. Dossier authored contemporaneously.
10. Evidence anchored.
11. Regulator observer (if present) records.

**Failure modes.**

- Candidate allows intervention without quorum.
- Candidate authors dossier retrospectively.
- Candidate misses the regulatory reporting.

**Rubric.** As C-01, with higher weight on doctrinal alignment.

## 5. Composite Defence Drill (advanced)

The composite drill is a 90-minute extended viva for Associates
advancing to Practitioner. It weaves cases C-01, C-05, and
C-10 into a single sovereign defence. Candidates narrate the
week-long arc of a sovereign treasury operator handling the
three events and defend the sovereign discipline across the
arc.

The composite drill is adjunct to the Associate credential; it
does not contribute to the Associate mark but is recorded on
the cohort evidence seal for Practitioner consideration.

## 6. Evidentiary Recording & Retention

- Viva is audio-recorded.
- Recording is LICK-signed and anchored on KoreChain.
- Retention: seven years.
- Candidate notes are retained in the cohort evidence seal.
- Panel marksheets are retained in the cohort evidence seal.

## 7. Closing Statement

The viva is the sovereign moment of the Associate credential.
The candidate stands before a sovereign panel and defends a
sovereign response under Bond of Honour. The Bond binds the
candidate and the panel. The Registrar observes. The Board of
Examiners receives the mark. The sovereign memory is anchored.

## 8. Appendix A — Additional cases (self-study)

### 8.1 C-11 — Certificate expiry mid-swap

A counterparty VASP certificate expires mid-swap. The swap is
paused; Corridor Chamber ratifies renewal; swap resumes.

### 8.2 C-12 — Partial-fill exploit

A counterparty submits partial funding; `PartialFillBuffer`
absorbs; claim is refused until full funding or refund.

### 8.3 C-13 — Witness complicity

A witness attests falsely; Bond Court retires the witness
persona; Honour Ledger row opens.

### 8.4 C-14 — Custody key rotation under load

A key family rotates; 30-minute grace window; new family in
effect post-window.

### 8.5 C-15 — Attestation digest mismatch

An attestation digest does not match recomputed value;
attestation invalid; retry required.

### 8.6 C-16 — Cross-jurisdictional conflict

Swap with EU originator and Singapore beneficiary; stricter
rule applies; Compliance chamber reviews.

### 8.7 C-17 — Operator persona retirement

Operator persona retired mid-swap; swap completes under
persona at admission; operator removed from sovereign
roles.

### 8.8 C-18 — Corridor retirement

Corridor retired; in-flight swaps complete; no new swaps
admitted.

### 8.9 C-19 — Fee ledger reversal

A fee row is reversed due to a subsequently-detected partition
error; `FeeRouter` posts a reversal; Honour Ledger entry.

### 8.10 C-20 — Regulator observation

A regulator observer attends a swap execution under sovereign
warrant; observation recorded; cohort evidence seal.

## 9. Appendix B — Canonical sovereign language for viva

- "The sovereign posture is …"
- "The named subsystem is …"
- "The enum transition is from `X` to `Y`."
- "The evidence artefact is …"
- "The regulatory anchor is …"
- "The Bond of Honour binds …"
- "The Sentinel response is …"
- "The Corrective action is …"

Candidates who use other phrasings are corrected gently in the
moment.

## 10. Appendix C — Panel scoring sheets

Panel scoring sheets are Academy-issued. They include:

- Case ID.
- Candidate persona.
- Rubric dimensions (6).
- Score per dimension (0–10).
- Weighted total.
- Narrative comment.
- Panel signature.

Scoring sheets are retained for seven years.

## 11. Appendix D — Viva atmosphere

The viva is formal but not adversarial. Panels probe
understanding, not confidence; they do not bait or trap.
Candidates who recognise uncertainty may say "I am uncertain
and the sovereign posture is to escalate to [chamber]"; this is
a mark-worthy answer. The sovereign discipline values honesty
over performance.

## 12. Appendix E — Post-sitting closeout

- Panel convenes for 15-minute deliberation.
- Mark is ratified by the sovereign observer.
- Registrar counter-seals.
- Candidate receives the mark within five working days.
- Appeals doctrine (see mock exam §9).

## 13. Appendix F — Casebook revision history

| Revision | Date | Summary |
|----------|------|---------|
| 001 | Inaugural | First authoring per AUTHORING_BRIEF.md |

Subsequent revisions ratified by the Board of Examiners (DLT
chamber).

## 14. Appendix G — Closing sovereign charge

The casebook closes on a sovereign charge. The Associate
credential is a sovereign instrument; the viva is the sovereign
act by which the instrument is conferred. The panel holds the
sovereign standard; the candidate meets it; the Board ratifies;
the Honour Ledger records. The sovereign discipline is
continuous; the casebook is its rehearsal.

## 15. Appendix H — Detailed rubric narrative

### 15.1 Named subsystem

The candidate names the specific production subsystem
responsible for each event. Full marks are awarded when every
event in the defence is tied to a named subsystem. Partial
marks are awarded for partial naming; no marks are awarded for
generic descriptions ("the system does X").

### 15.2 Enum transitions

The candidate narrates enum transitions by value. Full marks
are awarded when every transition is cited by enum name and
value (e.g., `SwapState.PROPOSED (0) → FUNDED (1)`). Partial
marks for missing values; no marks for fabricated values.

### 15.3 Evidence

The candidate identifies evidence artefacts. Full marks for
complete evidence chains (envelope → receipt → attestation →
anchor). Partial marks for partial chains; no marks when the
candidate hand-waves.

### 15.4 Regulatory anchor

The candidate cites the relevant regulatory standard. Full
marks for citation and sovereign interpretation. Partial
marks for citation only; no marks for absent or incorrect
citation.

### 15.5 Corrective action

The candidate states a sovereign corrective action. Full marks
for corrective action aligned with sovereign doctrine. Partial
marks for partial action; no marks for non-sovereign
workarounds.

### 15.6 Doctrinal alignment

The candidate aligns with the sovereign pillars. Full marks for
complete alignment and pillar citation. Partial marks for
partial alignment; no marks for doctrinal drift.

### 15.7 Prose discipline

The candidate maintains third-person, formal, British English
prose. Full marks for sustained discipline. Partial marks for
partial discipline; no marks for casual speech.

## 16. Appendix I — Faculty reminders

Faculty chairing the viva are reminded:

- The candidate is under Bond; the panel is under Bond.
- The sovereign observer chairs.
- The Registrar counter-seals.
- The Bond Court is the sovereign arbiter.
- The Academy's honour is in the discipline of the panel.

## 17. Appendix J — Cohort seal

The cohort seal is the sovereign evidence seal for the cohort.
It includes:

- Opening Bond affirmations.
- Pre-flight evidence.
- Lab evidence (L-01 through L-10 seals).
- Mock examination scripts.
- Viva recordings.
- Panel marksheets.
- Registrar closing certificate.

The cohort seal is anchored on KoreChain and retained for
seven years.

## 18. Appendix K — Final note

The Associate casebook is the sovereign rehearsal ground for
the viva. The candidate who carries it in study and in
defence is on track for the sovereign credential. The Bond of
Honour binds the rehearsal as it binds the sitting. The
sovereign standard is continuous.

## 19. Appendix L — Extended case C-11 treatment

### 19.1 Scenario restatement

A counterparty VASP certificate is due to expire in 48 hours.
A sovereign treasury swap is proposed within the expiry window;
mid-swap the certificate expires; Sentinel opens `CASE_ELEVATED`;
Corridor Chamber ratifies renewal; swap resumes.

### 19.2 Candidate defence

1. The admission check validated the certificate at admission;
   the certificate was valid.
2. The `CertificateWatcher` service observed the impending
   expiry and emitted the warning event to Sentinel.
3. Sentinel paused the swap at `FUNDED (1)` when the
   certificate expired.
4. The Corridor Chamber convened and ratified a renewal
   certificate (3-of-3 vote).
5. The certificate ratification was anchored on KoreChain.
6. The swap resumed under the renewed certificate.
7. The swap completed under the renewed certificate.

### 19.3 Panel questions

- Why does the swap pause rather than refund?
- What is the Corridor Chamber's composition?
- What happens if the Chamber refuses renewal?

### 19.4 Model answers

- The swap pauses because renewal is feasible within the
  sovereign window; refund is invoked only if renewal is
  refused or the expiry is reached.
- Chamber composition: Reliability representative, Compliance
  representative, Treasury representative.
- If renewal is refused, the swap proceeds to refund under
  `RefundConductor`.

## 20. Appendix M — Extended case C-12 treatment

### 20.1 Scenario restatement

A counterparty submits a partial funding of leg B at
60 percent. The counterparty attempts to claim as if leg B is
fully funded.

### 20.2 Candidate defence

1. `PartialFillBuffer` absorbs the partial funding.
2. Inventory is NOT updated.
3. The claim attempt is evaluated by `ClaimWitness`.
4. `ClaimWitness` refuses with `reason=leg_b_partial`.
5. The swap remains at `FUNDED (1)` at the Kore Nation side.
6. At expiry, `RefundConductor` invokes refund.
7. The partial fill in the buffer is returned to the
   counterparty.

### 20.3 Panel questions

- Why does inventory not update on partial fill?
- What happens to the partial fill on expiry?
- What Sentinel case opens?

### 20.4 Model answers

- Partial fills are buffered to prevent inventory corruption.
- The partial fill is refunded to the counterparty under
  `RefundConductor`.
- Sentinel opens `CASE_OPEN` for counterparty drift review.

## 21. Appendix N — Extended case C-13 treatment

### 21.1 Scenario restatement

A witness is observed attesting falsely to a dual-chain event.
The false attestation is detected by Omnivision UV cross-check.
The Bond Court convenes.

### 21.2 Candidate defence

1. Omnivision observes the discrepancy.
2. Sentinel opens `CASE_ELEVATED`.
3. Bond Court convenes under sovereign warrant.
4. The witness is retired from the sovereign persona roster.
5. Honour Ledger row opens.
6. A replacement witness is sworn.
7. Subsequent attestations proceed under the new witness.

### 21.3 Panel questions

- How is the false attestation detected?
- Who retires the witness persona?
- What is the Honour Ledger row?

### 21.4 Model answers

- Detected by Omnivision UV cross-check between witness
  attestations and actual chain events.
- The Bond Court retires the persona; the decision is anchored
  on KoreChain.
- The Honour Ledger row records the retirement, the cause, and
  the sanction.

## 22. Appendix O — Extended case C-14 treatment

### 22.1 Scenario restatement

A custody key family is scheduled to rotate at 05:00 UTC
first Tuesday of the quarter, 30-minute window. A swap is
in flight during the rotation.

### 22.2 Candidate defence

1. `BridgeKeyRotator` initiates rotation at scheduled time.
2. Both old and new families are valid for 30 minutes.
3. The in-flight swap's signature uses the old family; the
   HSM accepts.
4. The old family is retired at 05:30 UTC.
5. The rotation is anchored on KoreChain.
6. Subsequent swaps use the new family.

### 22.3 Panel questions

- What is the grace window and why?
- What is the anchor?
- What is the sovereign calendar for rotation?

### 22.4 Model answers

- The grace window prevents swaps in flight from failing at
  the HSM boundary during the rotation.
- The anchor is a `bridge.custody.rotation` anchor on
  KoreChain.
- Quarterly, first Tuesday, 05:00 UTC, 30-minute window.

## 23. Appendix P — Extended case C-15 treatment

### 23.1 Scenario restatement

A scheduled `BridgeAttestation` anchor is authored; at
verification the recomputed digest does not match the digest
in the attestation record.

### 23.2 Candidate defence

1. Attestation authored by the emitter.
2. Verification recomputes digest.
3. Mismatch observed.
4. Attestation marked invalid.
5. Sentinel opens `CASE_OPEN`.
6. Inventory and state captured.
7. Fresh attestation retried.
8. Mismatch resolved or escalated.

### 23.3 Panel questions

- What causes the mismatch?
- What is the retry cadence?
- What escalation occurs?

### 23.4 Model answers

- Causes include an in-flight write to the inventory table
  during digest computation (a rare concurrency condition
  protected by serializable isolation but historically
  observed), clock drift, or HSM partial-signature failure.
- Retry cadence is immediate (next scheduled cadence, 15
  minutes).
- If two consecutive retries fail, Sentinel escalates to
  `CASE_ELEVATED`.

## 24. Appendix Q — Extended case C-16 treatment

### 24.1 Scenario restatement

A swap is proposed with an EU originator (MiCAR regime) and a
Singapore beneficiary (MAS PS-N02 regime).

### 24.2 Candidate defence

1. Corridor ratified with both regimes in scope.
2. Admission checks originator attribution (FATF Rec 16).
3. MiCAR risk-management obligations enforced.
4. MAS PS-N02 DPT-gateway obligations enforced.
5. The stricter rule prevails where they conflict.
6. Compliance chamber reviews post-swap.

### 24.3 Panel questions

- What is the sovereign posture on conflicting regulations?
- Which chamber reviews?
- How is FATF Rec 16 anchored?

### 24.4 Model answers

- The stricter rule prevails; the Kore Nation's doctrine
  exceeds both regimes' floors.
- Compliance chamber reviews; Corridor Chamber ratified.
- FATF attribution is anchored by the swap-evidence bundle.

## 25. Appendix R — Extended case C-17 treatment

### 25.1 Scenario restatement

A sovereign operator persona is retired mid-swap due to a
personnel change. The swap is in flight.

### 25.2 Candidate defence

1. `PersonaRegistry` records the retirement at effective time.
2. In-flight swap continues under persona at admission.
3. Subsequent swaps require a different persona.
4. Honour Ledger records the retirement.
5. Cohort seal updated for any Academy exercises.

### 25.3 Panel questions

- Does the in-flight swap pause?
- Who enacts the retirement?
- What is the Honour Ledger entry?

### 25.4 Model answers

- The in-flight swap does not pause; the sovereign posture is
  that admission-version controls execution.
- The Registrar enacts retirement under Board authority.
- The Honour Ledger records persona, effective time, and
  cause.

## 26. Appendix S — Extended case C-18 treatment

### 26.1 Scenario restatement

A corridor is retired by Board minute.

### 26.2 Candidate defence

1. Board minutes ratified.
2. Retirement anchored on KoreChain.
3. In-flight swaps complete under the old manifest.
4. No new swaps admitted on the retired corridor.
5. Inventory at the retired corridor is unwound under
   sovereign supervision.

### 26.3 Panel questions

- What happens to inventory at the retired corridor?
- Who ratifies retirement?
- What is the sovereign oversight?

### 26.4 Model answers

- Inventory is unwound under sovereign supervision.
- The Board ratifies retirement.
- Sovereign oversight includes Compliance and Reliability
  chambers.

## 27. Appendix T — Extended case C-19 treatment

### 27.1 Scenario restatement

A fee row is discovered to be partitioned under a superseded
fee rule after the ratification. `FeeRouter` posts a reversal.

### 27.2 Candidate defence

1. Error detected by reconciliation.
2. Sentinel opens `CASE_OPEN`.
3. `FeeRouter` posts reversal.
4. New fee row posted under the correct partition.
5. Honour Ledger entry if material.
6. Evidence anchored.

### 27.3 Panel questions

- Why is reversal preferred over amendment?
- What Honour Ledger entry is opened?
- What is the reconciliation cadence?

### 27.4 Model answers

- Reversal preserves the sovereign append-only discipline.
- The Honour Ledger entry describes the partition error and
  the reversal.
- Fee ledger reconciliation cadence is 15 minutes.

## 28. Appendix U — Extended case C-20 treatment

### 28.1 Scenario restatement

A regulator observer attends a swap execution under sovereign
warrant. The observer is seated for the duration of the
execution.

### 28.2 Candidate defence

1. Warrant ratified by Board.
2. Observer seat provisioned with read-only persona.
3. Observer reads the telemetry, the evidence bundle, and the
   anchor references.
4. Candidate narrates the swap to the observer.
5. Observer records observations in the regulator's own
   system.
6. Cohort seal records the observation for Academy exercises.

### 28.3 Panel questions

- What is the observer's persona posture?
- What is observed?
- How is the observation anchored?

### 28.4 Model answers

- Read-only persona; sovereign warrant.
- Telemetry, evidence, anchors, envelope shapes.
- Observation is anchored in the cohort seal; the regulator's
  own records are separate.

## 29. Appendix V — Viva preparation tips

Candidates preparing for the viva are advised:

- Re-read the handbook §7 (concept catalogue) and §4 (module
  deep-dive).
- Re-walk the lab exercises in narrative form, speaking
  aloud.
- Rehearse case defences with a study partner.
- Attend faculty office hours for specific concepts.
- Pause and re-read rather than guess under panel pressure.
- Cite subsystems, enums, and standards with precision.
- Stay within the sovereign posture.

## 30. Appendix W — Mock viva protocol

A mock viva is scheduled in the final week. The mock follows
the live protocol exactly. The mock panel is Academy faculty;
the live panel is the Board of Examiners (DLT chamber). The
mock mark is feedback, not a credential bar.

## 31. Appendix X — Absolute end-of-cohort discipline

At the end of the cohort, candidates complete:

- Lab seal.
- Mock examination.
- Viva.
- Cohort reflection.
- Bond reaffirmation.

The sovereign discipline concludes with the mark being
conferred by the Board within two weeks; the Academy
issues the credential envelope under LICK signature; the
cohort seal is anchored on KoreChain.

## 32. Appendix Y — Sovereign closing line

The sovereign line closes the casebook: the viva is not a
performance, it is a sovereign act. The candidate who
understands this carries the credential with sovereign
weight.
