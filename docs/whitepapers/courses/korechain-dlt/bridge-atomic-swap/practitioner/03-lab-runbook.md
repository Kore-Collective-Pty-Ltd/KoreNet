# KoreChain-DLT — Bridge & Atomic Swap — Practitioner (KN-P-DLT-BAS)
# Laboratory Runbook — KN-CM-DLT-BAS-P-001-LR

## 1. Abstract

This laboratory runbook is the sovereign procedural companion to
the Bridge & Atomic Swap Practitioner credential (`KN-P-DLT-BAS`).
It carries the corridor topology the candidate operates on, the
pre-flight checklist the candidate executes before every sitting,
the fifteen laboratory exercises the candidate rehearses during
the cohort, the laboratory invariants that bound every exercise,
the incident doctrine the candidate honours when a sitting goes
off-nominal, the submission & evaluation rubric under which the
sitting is marked, and the reading companion for the self-study
hours. The runbook is administered by the Kore Academy laboratory
board and counter-signed by the Lead Faculty of the KoreChain-DLT
track.

Every exercise is authored from the production corridor of the
Kore Nation. No placeholder text is present. Every corridor, every
asset class, every ledger, every regulatory anchor is real. The
runbook is LICK-signed and anchored on KoreChain at issuance; any
amendment is issued as a new version under the annual review.

## 2. Sovereign Pillars

1. **Fail-closed discipline at ingress.** Every exercise opens
   with a CorridorWhitelist resolution; a whitelist miss is
   refused at the laboratory gate, not at the corridor gate.
2. **APO cross-ledger invariant.** Every exercise honours the
   cross-ledger APO invariant: SPENDABLE requires both legs.
3. **HTLC sovereignty.** Every exercise authors the HTLC with
   sovereign time-bounds and unilateral refund paths.
4. **Threshold custody.** Every custody operation honours the
   3-of-3 sovereign policy.
5. **Witness quorum.** Every attestation honours the 3-of-5
   quorum.
6. **Observer discipline.** Every regulator observer is silent
   and the exercise is cooperative.
7. **Anchor discipline.** Every stage anchors on KoreChain and on
   the external chain.
8. **Bond of Honour.** Every exercise opens and closes under the
   Bond.

## 3. Corridor Topology

### 3.1 Laboratory environment

The laboratory environment runs on the Kore Nation lab corridor
plane. Two regional AKS clusters (Johannesburg — `lab-jnb`;
Cape Town — `lab-cpt`) carry the lab KoreBridge, KoreVault, and
KoreChain replicas. External chain anchors run against testnets
(Bitcoin signet, Sepolia for Ethereum, Nile testnet for TRON).
Lab ZAR settles on a sovereign-operated SAMOS testbed; lab USD
settles on a sovereign-operated Fedwire testbed.

### 3.2 Lab corridor manifest

The primary lab corridor is `KE-BRIDGE-ZA-USDT-LAB`:

```yaml
corridor: KE-BRIDGE-ZA-USDT-LAB
jurisdiction:
  - ZA
  - US
bridge: korebridge-lab
asset_pair:
  leg_a:
    ledger: samos-testbed
    asset: ZAR
    iso_4217: "710"
  leg_b:
    ledger: tron-nile
    asset: USDT-TRC20
    contract: "TXYZLgcHE..."
timebound:
  minimum_minutes: 15
  buffer_minutes: 10
fee_split:
  kore_nation: 0.40
  corridor: 0.40
  operator: 0.20
witness_quorum: 3-of-5
anchor:
  bitcoin-signet: required
  ethereum-sepolia: optional
  tron-nile: required
regulatory:
  - fatf_rec_16
  - iso_20022
  - micar
whitelisted_counterparties:
  - persona:lab-alice
  - persona:lab-bob
  - persona:lab-carol
  - persona:lab-dan
```

The lab corridor shortens the time-bound to 15 minutes (with a
10-minute buffer) to enable the fifteen exercises to run within
a three-day sitting.

### 3.3 Counterparty roster

The lab roster carries four counterparties:

- `persona:lab-alice` — ZAR-side originator.
- `persona:lab-bob` — USDT-side counterparty.
- `persona:lab-carol` — CBDC-side counterparty (for CBDC
  exercises).
- `persona:lab-dan` — adversarial counterparty (used for the
  re-entrancy and partial-fill exercises).

Each persona is BAS-scoped and KoreID-bound with a lab-specific
Hummingbird baseline.

## 4. Pre-Flight Checklist

Every sitting opens with the following pre-flight checklist.
Any check that fails halts the sitting at the gate; the candidate
does not progress until the check resolves.

1. [ ] Lab KoreBridge pod in both regions is READY.
2. [ ] Lab KoreVault share replicas in both regions are ACTIVE.
3. [ ] Lab KoreChain nodes in both regions are SYNCED.
4. [ ] Bitcoin signet node is at the current best height.
5. [ ] Ethereum Sepolia node is at the current best height.
6. [ ] TRON Nile node is at the current best height.
7. [ ] SAMOS testbed is accepting proposals.
8. [ ] LICK key in lab Azure Key Vault is reachable.
9. [ ] FROST/Schnorr threshold shares on all three signatories are
   present and valid.
10. [ ] Sovereign NTP pool is within 50 ms drift on the lab node.
11. [ ] CorridorManifest `KE-BRIDGE-ZA-USDT-LAB` resolves cleanly.
12. [ ] CorridorWhitelist is loaded and cached.
13. [ ] Candidate KoreID persona is BAS-scoped and not expired.
14. [ ] Candidate Hummingbird baseline is present.
15. [ ] OmniView drift vector reads zero across all six layers.
16. [ ] SwapTelemetry stream is mirrored to the cohort dashboard.
17. [ ] KorePulse stream is mirrored to the cohort dashboard.
18. [ ] Arbiter rubric card is printed and issued.

A candidate who misses more than two checks on the pre-flight is
re-scheduled; the laboratory arbiter records the miss in the
cohort log.

## 5. Laboratory Exercises — L-01 through L-10

### 5.1 L-01 — Swap proposal and happy-path dispatch

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice` (originator);
`persona:lab-bob` (counterparty).
**Objective.** The candidate authors a SwapProposal, authors both
HTLCs, funds both legs, reveals the preimage, and claims both
legs. The SPENDABLE APO promotion is observed.

**Procedure.**

1. Candidate authors a SwapProposal envelope for ZAR 10,000 to
   USDT 560. Preimage is a 32-byte random generated on the
   candidate's lab workstation under the candidate's persona.
2. SwapProposal is LICK-signed and submitted to
   `bridge.proposal.submit` API.
3. KoreBridge authors the two HTLCs; the Bitcoin-class SAMOS HTLC
   and the TRON TRC-20 USDT HTLC. Candidate observes the HTLC
   script (SAMOS side) and the HTLC contract (TRON side).
4. Candidate funds the SAMOS leg from the candidate's SAMOS
   lab account.
5. Counterparty (lab-bob) funds the TRON leg from the
   counterparty's lab account.
6. Candidate observes Sentinel transition to
   `SWAP_BOTH_LEGS_FUNDED`.
7. Counterparty claims the SAMOS leg by presenting the preimage.
8. Candidate claims the TRON leg by presenting the revealed
   preimage.
9. Candidate observes Sentinel transition to
   `SWAP_BOTH_LEGS_CLAIMED`.
10. Candidate observes BridgeAttestation emission with 4-of-5
    WitnessCommittee quorum.
11. Candidate observes APO promotion to SPENDABLE under treasury
    counter-signature.
12. Candidate records the exercise in the cohort Honour Ledger.

**Evidence pack.** SwapProposal envelope, two HTLC artefacts,
two fund transactions, two claim transactions, BridgeAttestation
envelope, APO trace, KoreChain anchor references, Honour Ledger
entry.

### 5.2 L-02 — Proposal refused under persona expiry

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice` (expired);
`persona:lab-bob`.
**Objective.** The candidate rehearses the persona expiry
fail-closed.

**Procedure.**

1. Candidate's persona certificate is deliberately expired by the
   arbiter (the arbiter holds the expiry dial).
2. Candidate attempts to author a SwapProposal.
3. KoreBridge refuses under `persona.expired`. KorePulse emits
   `bridge.policy.denied`.
4. Candidate narrates the fail-closed aloud and composes the
   re-enrolment envelope through KoreID.
5. KoreID re-enrols the persona; certificate is re-issued.
6. Candidate re-attempts the proposal; it resolves.

**Evidence pack.** policy.denied envelope, re-enrolment envelope,
successful proposal envelope, KoreChain anchors.

### 5.3 L-03 — Idempotent proposal retransmission

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses idempotent retransmission.
A SwapProposal is retransmitted with an identical idempotency
ticket; KoreBridge refuses the duplicate authoring while returning
the original proposal envelope.

**Procedure.**

1. Candidate authors a SwapProposal with a fresh idempotency
   ticket.
2. Candidate submits the proposal; it resolves.
3. Candidate re-submits the identical proposal (same idempotency
   ticket).
4. KoreBridge returns the original proposal envelope; no second
   authoring.
5. Candidate observes SwapTelemetry counter on idempotent hits.

**Evidence pack.** First proposal envelope, second submission
record, IdempotencyTicket emission, SwapTelemetry counter.

### 5.4 L-04 — CorridorWhitelist refusal

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`;
`persona:lab-unknown` (not on whitelist).
**Objective.** The candidate rehearses the whitelist fail-closed.

**Procedure.**

1. Candidate authors a SwapProposal naming the unknown
   counterparty.
2. KoreBridge refuses at the ingress gate. `bridge.policy.denied`
   emits.
3. Candidate narrates the refusal aloud and composes the observer-
   channel notice to the Convenor.
4. Candidate enters the refusal in the cohort Honour Ledger.

**Evidence pack.** Proposal envelope, policy.denied envelope,
observer channel notice, Sentinel case record.

### 5.5 L-05 — Refund-path swap

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-dan`
(non-claiming).
**Objective.** The candidate rehearses the refund path. The
counterparty does not claim; the time-bound expires; both legs
refund.

**Procedure.**

1. Candidate authors and funds the SAMOS leg.
2. Counterparty funds the TRON leg.
3. Time-bound elapses without claim from either side (the arbiter
   enforces the counterparty silence).
4. Candidate refunds the SAMOS leg via the refund path.
5. Counterparty refunds the TRON leg.
6. Candidate observes Sentinel transition to `SWAP_REFUNDED`.
7. BridgeAttestation (refund variant) emits.

**Evidence pack.** Both fund transactions, both refund
transactions, BridgeAttestation (refund variant), KoreChain
anchors.

### 5.6 L-06 — SovereignIntervention rescue

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses SovereignIntervention.

**Procedure.**

1. Candidate and counterparty author and fund the swap.
2. Counterparty claims the SAMOS leg; preimage revealed.
3. The arbiter enforces a network partition on the TRON side
   before the candidate can claim.
4. Time-bound expires. Sentinel transitions to `SWAP_STUCK`.
5. Candidate requests SovereignIntervention.
6. Quorum assembles: Bridge Convenor (arbiter proxy), Sovereign
   Auditor (faculty proxy), KoreVault sovereign custody (lab
   share).
7. Bridge custody key reconstituted under 3-of-3 threshold.
8. Refund transaction authored on TRON; submitted; confirmed.
9. BridgeIncidentDossier opens; resolution narrative composed.
10. Sentinel transitions to `SWAP_REFUNDED` (sovereign-
    intervention variant).

**Evidence pack.** Fund transactions, partition log, claim
transaction, SovereignIntervention quorum record, reconstitution
log (ephemeral), refund transaction, BridgeIncidentDossier,
KoreChain anchor.

### 5.7 L-07 — BridgeAttestation inspection

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate inspects a BridgeAttestation and
verifies the LICK signature and WitnessCommittee quorum.

**Procedure.**

1. Candidate dispatches a swap (any of L-01 shape).
2. Candidate waits for the next attestation window (5 minutes
   in lab).
3. Candidate fetches the attestation envelope from the lab
   KoreChain.
4. Candidate verifies the LICK signature under the lab LICK key.
5. Candidate verifies each of the WitnessCommittee signatures.
6. Candidate confirms the quorum at 3-of-5 or above.
7. Candidate confirms the inventory root against the lab
   BridgeInventory snapshot.

**Evidence pack.** Attestation envelope, verification transcript,
inventory snapshot.

### 5.8 L-08 — WitnessCommittee quorum shortfall

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses a quorum shortfall.

**Procedure.**

1. The arbiter disables two of the five WitnessCommittee
   signatories.
2. Candidate dispatches a swap.
3. At the next attestation window, the attestation lands with
   2-of-5 signatures.
4. Candidate refuses the attestation. Window held.
5. Candidate opens a BridgeIncidentDossier.
6. The arbiter re-enables the signatories; next window closes.

**Evidence pack.** Attestation envelope (refused), dossier,
next-window attestation envelope.

### 5.9 L-09 — FeeRouter split audit

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate inspects the FeeRouter splits on a
completed swap.

**Procedure.**

1. Candidate dispatches a swap (L-01 shape).
2. Candidate fetches the FeeRouter receipt.
3. Candidate verifies the split matches the manifest (40/40/20).
4. Candidate verifies the receipt LICK signature.
5. Candidate records the receipt in the cohort Honour Ledger.

**Evidence pack.** FeeRouter receipt, manifest excerpt,
verification transcript.

### 5.10 L-10 — OmniView drift reconciliation

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses OmniView drift
reconciliation.

**Procedure.**

1. The arbiter injects a `vault`-layer drift (fake inventory
   mismatch) into the lab OmniView.
2. Candidate reads the OmniView drift vector; `vault` component
   non-zero.
3. Candidate composes a reconciliation envelope: cite the
   expected state, cite the observed state, cite the
   BridgeInventory snapshot, cite the KoreChain anchor.
4. Candidate submits the envelope for arbiter review.
5. Arbiter clears the drift; candidate confirms zero vector.

**Evidence pack.** Drift reading, reconciliation envelope,
arbiter adjudication, next drift reading.

## 6. Advanced Laboratory Exercises — L-11 through L-15

### 6.1 L-11 — CBDC-to-stablecoin swap

**Corridor.** `KE-BRIDGE-CBDC-USDT-LAB`.
**Counterparties.** `persona:lab-alice` (CBDC originator);
`persona:lab-bob` (USDT).
**Objective.** The candidate rehearses a CBDC-leg swap. The
CBDC HTLC is invoked through the lab CBDC rail's sovereign API.

**Procedure.** (Structurally identical to L-01 with the CBDC
leg substituted for the ZAR leg. The confirmation window is
sub-second; the time-bound is still set to the lab default of
15 minutes for rehearsal consistency.)

### 6.2 L-12 — Regional failover under active swap

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses regional failover.

**Procedure.**

1. Candidate dispatches a swap under steady state.
2. The arbiter induces a regional failure on `lab-jnb` after the
   fund stage but before the claim stage.
3. Traffic Manager fails over to `lab-cpt`.
4. Candidate observes SwapTelemetry reflecting the failover.
5. Candidate continues the claim; the swap closes on the
   surviving region.
6. Candidate reads OmniView post-failover; zero vector.

**Evidence pack.** Swap trace, failover log, SwapTelemetry
excerpt, OmniView post-trace.

### 6.3 L-13 — External-authority freeze and BreakGlass lift

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB`.
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses a BreakGlass lift.

**Procedure.**

1. Candidate dispatches a swap through the fund stage.
2. The arbiter attaches a mock court order; Sentinel transitions
   to `SWAP_FROZEN`.
3. Candidate composes a BondCourtDossier.
4. The arbiter discharges the court order.
5. Candidate composes a BreakGlass lift envelope with quorum
   (operator + Convenor proxy + Sovereign Auditor proxy).
6. Lift submitted; Sentinel transitions back to
   `SWAP_BOTH_LEGS_FUNDED`.
7. Swap resumes; both legs claim.

**Evidence pack.** Freeze record, BondCourtDossier, BreakGlass
lift envelope, quorum record, resumption trace.

### 6.4 L-14 — GBCC posture on Capitec

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB` (with Capitec as the
ZAR bank).
**Counterparties.** `persona:lab-alice`; `persona:lab-bob`.
**Objective.** The candidate rehearses the Capitec 2-hour SLA
and the GBCC posture.

**Procedure.**

1. Candidate dispatches a swap with a ZAR leg traversing the
   Capitec lab FSP.
2. Arbiter induces a 2-hour SLA miss on the fiat leg.
3. GBCC_FORCE_WITHDRAWAL_PREP triggers at T+2h (accelerated in
   lab to 2 minutes).
4. Candidate executes the withdrawal preparation, narrating the
   posture aloud.
5. Candidate composes the regulator pack (SARB, FSCA) at the
   T+24h milestone (accelerated to 5 minutes).
6. Candidate records the exercise in the cohort Honour Ledger.

**Evidence pack.** SLA trace, GBCC posture trace, withdrawal
envelope, regulator pack, Honour Ledger entry.

### 6.5 L-15 — Regulator-observed audit replay

**Corridor.** `KE-BRIDGE-ZA-USDT-LAB` (closed swap).
**Counterparties.** Previous `persona:lab-alice`;
`persona:lab-bob`.
**Objective.** The candidate rehearses an audit replay under
regulator observation.

**Procedure.**

1. A mock FSCA observer attaches to a previously-closed swap.
2. Sentinel transitions to `SWAP_REGULATOR_OBSERVING`.
3. Candidate composes a replay envelope with `replay:true`.
4. Replay runs read-only; no ledger write; no APO promotion; no
   KoreChain double-write.
5. ReplayLedger records the replay event.
6. Replay transcript delivered to the observer through the
   sovereign observer channel.
7. Candidate observes OmniView drift vector; zero.

**Evidence pack.** Observer attach envelope, replay envelope,
ReplayLedger entry, replay transcript, OmniView reading.

## 7. Laboratory Invariants

Every exercise is bounded by the following invariants. An
exercise that appears to satisfy its objective but violates an
invariant is a fail.

1. **LICK everywhere.** Every envelope is LICK-signed.
2. **UETR everywhere.** Every swap carries a 36-character UETR
   with no hyphens.
3. **KoreChain anchor everywhere.** Every stage anchors.
4. **Double-anchor everywhere.** PostgreSQL + KoreChain +
   external chain.
5. **Threshold quorum honoured.** 3-of-3 for bridge custody;
   3-of-5 for WitnessCommittee.
6. **CorridorWhitelist honoured.** No counterparty outside the
   whitelist.
7. **Time-bound sovereign.** Never shorter than the longer
   ledger's confirmation window plus the sovereign buffer.
8. **Refund unilateral.** Never dependent on counterparty action.
9. **Preimage single-use.** Never reused across swaps.
10. **APO invariant.** SPENDABLE requires both legs.
11. **Observer silent.** Regulator observer receives
    correspondence, never instructs.
12. **Bond of Honour.** Every exercise opens and closes under the
    Bond.

## 8. Incident Doctrine

When a sitting goes off-nominal, the candidate executes the
following doctrine:

1. **Halt.** Stop the current step. Do not proceed.
2. **Narrate.** Announce the observation aloud to the arbiter.
3. **Classify.** Identify the incident classification (see §13.W
   of handbook).
4. **Anchor.** Anchor the observation on KoreChain with
   `incident:opened`.
5. **Escalate.** Notify the arbiter; if the incident is a
   sovereign doctrinal breach, the arbiter escalates to the Lead
   Faculty.
6. **Dossier.** Open a BridgeIncidentDossier.
7. **Resolve.** Execute the resolution under sovereign discipline.
8. **Close.** Close the dossier with sovereign counter-signature.
9. **Honour Ledger.** Record the incident and the resolution in
   the cohort Honour Ledger.
10. **Retrospective.** Narrate the incident at the end-of-day
    faculty review.

## 9. Submission & Evaluation Rubric

### 9.1 Submission pack

At the close of every exercise, the candidate submits:

- The exercise's evidence pack.
- A narration note (one paragraph) on any sovereign posture the
  candidate took.
- Any incident classifications and dossiers opened.

### 9.2 Rubric

Each exercise is marked on four axes, each out of 25, total 100.

1. **Posture.** Sovereign posture narrated and honoured. 25 marks.
2. **Execution.** Correct procedure executed in order. 25 marks.
3. **Evidence.** Evidence pack complete and LICK-signed. 25
   marks.
4. **Narration.** Candidate narration precise and under the
   sovereign style. 25 marks.

### 9.3 Bands

- Distinction: ≥ 82 per exercise on average.
- Pass: ≥ 65 per exercise on average.
- Fail: < 65 per exercise on average.

A candidate who fails any single exercise may re-sit the
individual exercise in a remedial slot in Week 9 of the cohort.

### 9.4 Moderation

Arbiter marks are moderated at the end of every laboratory
session by the Lead Faculty. Marking discrepancies between
arbiters on the same exercise (across cohorts) greater than 5
marks are reviewed at the faculty board.

## 10. References

1. KoreBridge Whitepaper.
2. KoreVault Whitepaper.
3. KoreChain Whitepaper.
4. KoreNation corridor plane Whitepaper.
5. Sentinel Whitepaper.
6. OmniView Whitepaper.
7. KorePulse Whitepaper.
8. FATF Recommendation 16.
9. ISO 20022 asset-tokenisation guidance.
10. MiCAR (Regulation (EU) 2023/1114).
11. MAS PS-N02 DPT guidance.
12. UK JMLSG guidance.
13. BIS PFMI.
14. Lightning BOLT-3 HTLC specification.
15. FROST/Schnorr specification.
16. Bitcoin BIP-65 (OP_CLTV).
17. Ethereum canonical HTLC reference.
18. TRON TIP-20 overlay.
19. SARB-RTGS participant manual.
20. KoreChain anchoring cadence specification.
21. SwapTelemetry schema reference.
22. BridgeInventory layout reference.
23. SovereignIntervention primitive specification.
24. WitnessCommittee standing orders.
25. BridgeIncidentDossier reference.

## 10.A Corridor-to-regulator cross-reference

| Corridor | Rail(s) | Regulatory anchor |
|---|---|---|
| KE-BRIDGE-ZA-USDT-LAB | SAMOS + TRON | FATF Rec 16; ISO 20022; UK JMLSG (if UK counterparty) |
| KE-BRIDGE-CBDC-USDT-LAB | CBDC + TRON | FATF Rec 16; ISO 20022; MAS PS-N02 (if SG touching) |
| KE-BRIDGE-EUR-USDT-LAB | TARGET2 + TRON | FATF Rec 16; ISO 20022; MiCAR; BIS PFMI |
| KE-BRIDGE-US-USDT-LAB | Fedwire + TRON | FATF Rec 16; ISO 20022; OCC/FED |
| KE-BRIDGE-GB-USDT-LAB | CHAPS + TRON | FATF Rec 16; ISO 20022; UK JMLSG |

## 10.B Candidate pre-read

Before the laboratory block, the candidate is expected to have
read:

- Handbook §4.1 through §4.4 (modules).
- Handbook §5 (flows).
- Handbook §6 (regulatory).
- Handbook §13.A (HTLC mechanics).
- Handbook §13.B (threshold mechanics).
- Handbook §13.D (BridgeAttestation envelope).
- Handbook §13.CC (sovereign narration scripts).

## 10.C Arbiter standing orders

Arbiters honour the following standing orders during laboratory
sessions:

1. **Silence until prompted.** Arbiters observe; they do not
   coach during an exercise.
2. **Halt on sovereign breach.** Arbiters halt an exercise when a
   sovereign doctrinal breach is observed, and record the halt.
3. **Uniform timekeeping.** Arbiters use the sovereign lab clock;
   no personal stopwatches.
4. **Rubric card in hand.** Arbiters hold the rubric card in hand
   throughout.
5. **End-of-day review.** Arbiters debrief with the Lead Faculty
   at end of day.

## 10.D Cohort laboratory calendar

| Day | Session | Exercise(s) | Arbiter |
|---|---|---|---|
| Day 1 AM | Ingress | L-01, L-02 | Arbiter A |
| Day 1 PM | Idempotency | L-03, L-04 | Arbiter B |
| Day 2 AM | Refund | L-05, L-06 | Arbiter C |
| Day 2 PM | Attestation | L-07, L-08 | Arbiter A |
| Day 3 AM | Fees + drift | L-09, L-10 | Arbiter B |
| Day 3 PM | Advanced | L-11, L-12, L-13, L-14, L-15 | Arbiter C + Case Master |

The calendar compresses fifteen exercises into three sitting days;
a remedial sitting on Day 4 accommodates any candidate who has
not acquitted an exercise on first pass.

## 10.E Laboratory hygiene

Laboratory hygiene is a sovereign discipline:

- **Workstation.** The candidate uses only the lab-issued
  workstation; no personal devices.
- **Network.** The candidate connects only through the lab
  corridor VPN; no public internet.
- **Print.** The candidate prints only on the sovereign printer;
  the arbiter collects the prints at end of session.
- **Disposal.** The candidate disposes of paper in the sovereign
  shredder; no paper leaves the lab.
- **Clean desk.** The candidate leaves the desk clean at end of
  session; any artefact left behind is forfeit.

## 10.F Exercise-to-subsystem cross-reference

| Exercise | Primary subsystem(s) | Secondary subsystem(s) |
|---|---|---|
| L-01 | KoreBridge; HTLC (Bitcoin-class and TRC-20); SwapTelemetry | KoreVault; KoreChain; FeeRouter; APO pipeline |
| L-02 | KoreID persona lifecycle; FailClosedInterceptor | KorePulse; Sentinel `persona.expired` |
| L-03 | IdempotencyTicket; SwapTelemetry | KoreBridge; KoreChain |
| L-04 | CorridorWhitelist; FailClosedInterceptor | Sentinel; KorePulse `bridge.policy.denied`; sovereign observer channel |
| L-05 | HTLC refund path; SwapRefundPath | Sentinel `SWAP_REFUNDED`; BridgeAttestation (refund variant) |
| L-06 | SovereignIntervention; BridgeCustodyKey; FROST/Schnorr threshold | KoreVault sovereign custody; Sovereign Auditor; BridgeIncidentDossier |
| L-07 | BridgeAttestation; WitnessCommittee | LICK verification; BridgeInventory |
| L-08 | WitnessCommittee quorum; BridgeAttestation | BridgeIncidentDossier; Sentinel |
| L-09 | FeeRouter; CorridorManifest | Honour Ledger |
| L-10 | OmniView (six layers); BridgeInventory | KoreChain anchor; Sentinel |
| L-11 | CBDC rail sovereign API; HTLC (CBDC-class) | KoreBridge; SwapTelemetry |
| L-12 | ActiveActiveTopology; Azure Traffic Manager | OmniView regional drift; SwapTelemetry |
| L-13 | BreakGlassProcedure; BondCourtDossier | Sentinel `SWAP_FROZEN`; sovereign quorum |
| L-14 | GBCC Authority (Capitec 2-hour SLA); RailSync | Regulator pack; SARB/FSCA |
| L-15 | ReplayLedger; sovereign observer channel | OmniView; KoreChain |

## 10.G Incident-classification reference card

The candidate carries the following card into every sitting:

| Classification | Trigger | First action |
|---|---|---|
| Re-entrancy | Re-entrant claim or refund attempt refused | Anchor refusal; log forensic |
| Partial-fill | Partially-filled swap buffered | Read PartialFillBuffer; discharge on close |
| Stuck-swap | Preimage revealed; time-bound expired | SovereignIntervention |
| SovereignIntervention recovery | Recovery complete | Compose recovery narrative |
| CorridorWhitelist breach | Counterparty not on whitelist | Policy.denied; Convenor notice |
| WitnessCommittee quorum failure | Attestation < 3-of-5 | Hold window; Convenor notice |
| External-authority freeze | Court/regulator attach | Freeze; BondCourtDossier |
| BridgeAttestation drift | Attestation missed | Re-anchor; reconciliation |
| FeeRouter anomaly | Split vs. manifest mismatch | Correction under Convenor quorum |
| KoreChain drift | Anchor missed | Re-anchor; reconciliation |

## 10.H Sovereign clock reference

- **UTC.** All laboratory timestamps are UTC.
- **Monotonic.** Lab node timestamps are monotonic.
- **NTP drift threshold.** 50 ms (as in production).
- **Lab HTLC time-bound.** 15 minutes absolute (accelerated from
  the production 60-minute minimum for rehearsal throughput).
- **Lab attestation window.** 5 minutes (accelerated from the
  production 15-minute window).
- **Lab block cadence.** 12 seconds (unchanged from production).
- **Lab GBCC SLA.** Accelerated: FNB 6 min, Capitec 2 min, ABSA
  24 min.

## 10.I Lab-to-production invariants

Exercises in the laboratory environment honour the same sovereign
invariants as the production corridor, with the following
exceptions:

1. **Accelerated clocks.** Time-bound, attestation window, and
   GBCC SLA are compressed to enable a three-day sitting.
2. **Lab LICK key.** A distinct LICK key is used in the lab; the
   production LICK key is never reachable from the lab.
3. **Lab witnesses.** The lab WitnessCommittee comprises faculty
   members acting under an explicit lab role; the production
   WitnessCommittee is never involved.
4. **Lab chain anchors.** External chain anchors resolve against
   testnets (Bitcoin signet, Ethereum Sepolia, TRON Nile) rather
   than mainnet.
5. **Lab regulator observer.** A faculty proxy plays the role of
   the regulator observer in L-15.

No invariant beyond those listed is relaxed. The candidate
practises production discipline in every other respect.

## 10.J Sovereign artefact retention

Every envelope authored in the laboratory is retained in the
cohort Honour Ledger for the credential duration plus five
sovereign years. The retention policy:

- Envelopes are LICK-signed at issuance.
- Envelopes are anchored on lab KoreChain.
- The Honour Ledger is read-only after cohort close.
- A candidate may request a read copy of their own ledger for
  interview purposes; a read copy is also LICK-signed.

## 10.K Narration cadence reference

The candidate narrates aloud throughout every exercise. The
arbiter marks the narration under axis 4 of the rubric. The
sovereign cadence:

- **Open.** "I open exercise L-XX under the Bond of Honour on
  corridor KE-BRIDGE-ZA-USDT-LAB."
- **Each step.** Brief (one-sentence) announcement before taking
  the step; brief (one-sentence) confirmation after.
- **Each envelope.** Name the envelope; cite the LICK scope; cite
  the KoreChain anchor reference on success.
- **Each refusal.** Name the refusal; cite the sovereign posture
  that compels it; cite the downstream notification.
- **Close.** "I close exercise L-XX with evidence pack
  transmitted; I stand at the corridor under the Bond."

## 10.L Sovereign dress and bearing

The laboratory sitting is a sovereign rehearsal. The candidate
presents in sovereign dress (dark suit; Kore Nation lapel pin if
awarded). The bearing is composed: spine straight, feet planted,
voice level. The candidate does not apologise for a refusal; a
refusal under sovereign posture is correct, not regrettable.

## 10.M Observer-channel formatting

When the candidate composes an observer-channel notice (e.g. a
CorridorWhitelist refusal notice to the Convenor), the format is:

```
To: <convenor-handle>
From: <candidate-persona>
Cc: <sovereign-auditor-handle>
Ref: <corridor>:<swap-uetr>:<incident-classification>
Subject: <one-line summary>

1. Observation: <what was observed>
2. Posture: <what sovereign posture was taken>
3. Artefacts: <attestation, dossier, anchor refs>
4. Proposed next step: <recommendation>

Counter-sign: <candidate-lick>
Anchor: <korechain-anchor-ref>
```

The notice is LICK-signed; the Convenor counter-signs on
receipt; the counter-sign is anchored.

## 10.N Laboratory post-mortem

At the end of each laboratory day, the arbiter convenes a post-
mortem with the candidate. The post-mortem covers:

1. Exercises attempted and acquittal status.
2. Any sovereign posture breaches observed.
3. Any invariant violations observed.
4. Any incident dossiers opened.
5. The candidate's self-assessment.
6. The arbiter's marks-in-progress (not final until moderation).

The post-mortem is a sovereign debrief; it is not adversarial.

## 10.O Per-exercise evidence pack schema

Every evidence pack is a directory submitted to the arbiter at
the close of the exercise. The schema:

```
L-XX-<candidate-persona>/
  00-narration.md              # candidate's narration note
  01-corridor-manifest.yaml    # excerpt in force
  02-proposal.json             # SwapProposal envelope
  03-htlc-legA.txt             # HTLC script or contract for Leg A
  04-htlc-legB.txt             # HTLC script or contract for Leg B
  05-fund-legA.tx              # Leg A fund transaction
  06-fund-legB.tx              # Leg B fund transaction
  07-claim-legA.tx             # Leg A claim (if happy-path)
  08-claim-legB.tx             # Leg B claim (if happy-path)
  09-refund-legA.tx            # Leg A refund (if refund-path)
  10-refund-legB.tx            # Leg B refund (if refund-path)
  11-attestation.json          # BridgeAttestation envelope
  12-attestation-verify.txt    # verification transcript
  13-inventory.json            # BridgeInventory snapshot
  14-fee-receipt.json          # FeeRouter receipt
  15-telemetry.json            # SwapTelemetry excerpt
  16-omniview.json             # OmniView drift reading
  17-korechain-anchors.txt     # anchor references per stage
  18-incident-dossier.md       # BridgeIncidentDossier (if any)
  19-observer-notice.md        # observer-channel notice (if any)
  20-honour-ledger.md          # cohort Honour Ledger entry
```

An evidence pack missing more than two artefacts is marked as
incomplete and carries a 10-mark penalty on axis 3.

## 10.P Arbiter rubric card

The arbiter rubric card is a single A4 sheet the arbiter holds
throughout an exercise. The card carries:

```
Exercise: L-XX
Candidate: <persona>
Corridor: <corridor>
Start: <UTC>        End: <UTC>

Axis 1 — Posture        [  /25]
Axis 2 — Execution      [  /25]
Axis 3 — Evidence       [  /25]
Axis 4 — Narration      [  /25]
Total                   [  /100]
Band: [ Distinction | Pass | Fail ]

Observed sovereign postures:
  - [ ] Fail-closed honoured
  - [ ] CorridorWhitelist honoured
  - [ ] Threshold quorum honoured
  - [ ] WitnessCommittee quorum honoured
  - [ ] Refund unilateral
  - [ ] APO invariant honoured
  - [ ] Observer silent honoured
  - [ ] Bond of Honour honoured

Incidents opened:
Dossiers opened:

Arbiter counter-sign: _____________
```

## 11. Closing Statement

This laboratory runbook is the sovereign procedural companion to
the Bridge & Atomic Swap Practitioner credential. The candidate
who has executed every exercise in the runbook under the
sovereign pillars, honoured the laboratory invariants, rehearsed
the incident doctrine, and submitted to the rubric has
demonstrated that they can operate the corridor under live
conditions. The runbook is administered by the Kore Academy
laboratory board, LICK-signed, anchored on KoreChain, and
reviewed annually by the Sovereign Examinations Board.
