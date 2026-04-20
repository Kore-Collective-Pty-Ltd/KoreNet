# KoreChain-DLT — Bridge & Atomic Swap — Practitioner (KN-P-DLT-BAS)
# Mock Examination — KN-CM-DLT-BAS-P-001-MX

## 1. Abstract

This mock examination is the sovereign rehearsal paper for the
Bridge & Atomic Swap Practitioner credential (`KN-P-DLT-BAS`). It
is authored from the production codebase and sovereign operating
doctrine of the Kore Nation corridor plane, not from any
illustrative or paraphrased source. It carries four sections —
Short-Answer (Section A), Scenario (Section B), Artefact
Inspection (Section C), and Doctrinal Essay (Section D) — that
together cover the sovereign pillars, regulatory anchors, and
concept catalogue of the handbook. The paper is sat under
examination conditions: three hours, closed book except for the
corridor manifest and the sovereign observer channel handle list.
The pass band is 65 marks; the distinction band is 82 marks.

The paper is LICK-signed and anchored on KoreChain at issuance.
Any amendment is issued as a new version under the annual review.

## 2. Sovereign Pillars Reminder

Before turning to Section A, the candidate reads and silently
reaffirms the eight sovereign pillars of the BAS Practitioner:

1. HTLC construction with sovereign time-bounds and unilateral
   refund paths.
2. Bridge custody keys under threshold cryptography; 3-of-3
   sovereign policy.
3. Atomic swap lifecycle — propose, fund, claim, refund.
4. Bridge observability — SwapTelemetry, BridgeInventory,
   BridgeAttestation, OmniView drift.
5. Defence against re-entrancy and partial-fill exploits.
6. Recovery via SovereignIntervention under quorum.
7. CorridorWhitelist and CorridorManifest discipline.
8. FeeRouter splits and BondCourtDossier composition.

## 3. Examination Instructions

- Duration: three hours.
- Sections: four. A, B, C, D.
- Closed book. Permitted artefacts: the printed corridor manifest
  for `KE-BRIDGE-ZA-USDT`, a printed copy of the observer-channel
  handle list, and a sovereign-issued pen. No personal device.
- Total marks: 100. Pass 65. Distinction 82.
- Every answer is narrated in sovereign institutional prose — no
  abbreviations below the three-letter convention; no colloquial
  phrasing.
- No emojis; no graphics beyond numeric tables.
- The candidate signs the paper at the top with their KoreID
  persona handle; the paper is LICK-bound on submission.

## 4. Section A — Short-Answer (35 questions, 35 marks)

Each question carries 1 mark; model answer provided for
calibration. Questions are numbered A.01 through A.35.

### A.01
**Q.** Name the four ledger classes on which a bridge HTLC is
authored in the Kore Nation corridor.

**Model.** Bitcoin-class (Bitcoin, BCH, LTC); EVM-class
(Ethereum, Polygon, BSC); TRON-class (TRX, USDT-TRC20); CBDC-
class (rail-specific primitives invoked through the CBDC rail's
sovereign API).

### A.02
**Q.** What is the structural form of a Bitcoin-class HTLC?

**Model.** An output script combining `OP_IF` with
`OP_SHA256 <preimage_hash> OP_EQUALVERIFY` and `OP_CHECKSIG` on
the claim path, and `OP_ELSE` with
`<timelock> OP_CHECKLOCKTIMEVERIFY OP_DROP` and `OP_CHECKSIG` on
the refund path.

### A.03
**Q.** What is the SHA-256 preimage commitment length?

**Model.** 32 bytes.

### A.04
**Q.** What is the `nonReentrant` modifier in an EVM-class HTLC?

**Model.** The ReentrancyGuard — the contract property that
prevents a re-entrant call into the claim or refund function
before the previous invocation has settled.

### A.05
**Q.** What is the minimum HTLC time-bound on the production
corridor?

**Model.** The longer ledger's confirmation window plus the
sovereign buffer. For a ZAR-TRON swap: 57 seconds TRON + 60
minutes sovereign buffer = a minimum of 60 minutes plus 57
seconds, rounded up to 61 minutes. In practice, 90 minutes is
the default.

### A.06
**Q.** What is the four-stage swap lifecycle?

**Model.** Propose, fund, claim, refund.

### A.07
**Q.** Is "refund" always taken?

**Model.** No. Refund is only taken when the time-bound has
elapsed without both legs being claimed.

### A.08
**Q.** What threshold scheme secures the bridge custody key?

**Model.** FROST/Schnorr 3-of-3.

### A.09
**Q.** Who are the three signatories of the bridge custody key?

**Model.** KoreVault sovereign custody; Sovereign Auditor;
Bridge Convenor.

### A.10
**Q.** Is the full bridge custody private key ever assembled?

**Model.** No. Under threshold signing, the private key shares
sign independently; shares are aggregated into a single Schnorr
signature. No signatory ever holds the full key.

### A.11
**Q.** Name three bridge-specific Sentinel states.

**Model.** `SWAP_PROPOSED`; `SWAP_LEG_A_FUNDED`;
`SWAP_LEG_B_FUNDED`; `SWAP_BOTH_LEGS_FUNDED`;
`SWAP_PREIMAGE_REVEALED`; `SWAP_BOTH_LEGS_CLAIMED`;
`SWAP_REFUNDED`; `SWAP_STUCK`; `SWAP_FROZEN`. (Any three accepted.)

### A.12
**Q.** What triggers the transition to `SWAP_STUCK`?

**Model.** The time-bound expiry after preimage reveal but
before the second claim lands.

### A.13
**Q.** What triggers the transition to `SWAP_FROZEN`?

**Model.** An external-authority attach (court order, regulator
order, counterparty sovereign custody attach).

### A.14
**Q.** Is `LEGAL_HOLD` a Sentinel state?

**Model.** No. Sentinel carries two real enums — `TransactionState`
(0..12, CREATED..FROZEN) and `SentinelState` (tier escalation).
`LEGAL_HOLD` is not a member.

### A.15
**Q.** What is the APO pipeline?

**Model.** The four-state spendability pipeline:
VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE. It is enforced by
RailSync on the core platform and mirrored on the bridge for
cross-ledger APO.

### A.16
**Q.** How many layers does OmniView expose on the bridge?

**Model.** Six: edge, core, vault, chain, bridge, external.

### A.17
**Q.** What is a non-zero `chain` component on the OmniView drift
vector?

**Model.** A KoreChain drift — the internal ledger write has not
propagated to KoreChain. This is a sovereign signal and triggers
a BridgeAttestation refusal until resolved.

### A.18
**Q.** What is the sovereign quorum for a BridgeAttestation?

**Model.** 3-of-5 WitnessCommittee.

### A.19
**Q.** Name the five WitnessCommittee signatories (roles).

**Model.** Three Kore Nation Convenors; one Sovereign Auditor;
one Bridge Convenor.

### A.20
**Q.** What is BridgeInventory?

**Model.** The live inventory ledger per asset class per
corridor. A Practitioner reconciles BridgeInventory against
KoreChain anchors and against the external chain state.

### A.21
**Q.** What is a distributed key generation (DKG) ceremony?

**Model.** A sovereign ceremony at bridge bootstrap in which
three signatories produce a threshold private key without any
party ever holding the full key. Each signatory emerges with a
share; the public key is computed from the shares.

### A.22
**Q.** How does a Practitioner verify a BridgeInventory snapshot?

**Model.** Compute the Merkle root of the snapshot; compare
against the inventory root in the BridgeAttestation; verify the
attestation LICK signature; verify the KoreChain anchor.

### A.23
**Q.** What is a CorridorManifest?

**Model.** A YAML-declared triple of jurisdiction, rail, and
asset-class, authored by the Engineer rung, read by the
Practitioner. The manifest resolves every dispatch on the
corridor.

### A.24
**Q.** Where is a CorridorManifest authored?

**Model.** In the corridor plane of KoreNation. The manifest is
LICK-signed and anchored on KoreChain at issuance.

### A.25
**Q.** What is a CorridorWhitelist breach?

**Model.** A counterparty persona not on the whitelist for the
corridor attempts ingress. The ingress is refused at the gate;
`bridge.policy.denied` emits; a Sentinel case opens.

### A.26
**Q.** What is the default FeeRouter split?

**Model.** 40% Kore Nation; 40% corridor Convenor; 20% operator.

### A.27
**Q.** Who authorises a FeeRouter split amendment?

**Model.** The corridor Convenor board under a 3-of-5 quorum;
the amendment is authored on the CorridorManifest with LICK
signature and KoreChain anchor.

### A.28
**Q.** Name the ISO 20022 anchor for the fiat leg of a bridge
swap.

**Model.** PACS.008/009 MX (CBPR+ adapted). The Practitioner
does NOT label a non-SEPA source bank's envelope as a SEPA
Credit Transfer; PACS.008/009 MX is the direct format.

### A.29
**Q.** Name the FATF recommendation that governs Travel Rule on
a bridge swap.

**Model.** FATF Recommendation 16. On the bridge, the rule
requires the originator's name, account reference, address, and
national identification; and the beneficiary's name and account
reference. The fields are carried on the SwapProposal and
propagated on BridgeAttestation.

### A.30
**Q.** What is MiCAR?

**Model.** Regulation (EU) 2023/1114 — the EU framework
governing Crypto-Asset Service Providers (CASPs). The bridge
operates as a CASP where the corridor touches an EU jurisdiction.

### A.31
**Q.** What is MAS PS-N02?

**Model.** The Monetary Authority of Singapore's rulebook
governing Digital Payment Token (DPT) services; the bridge
honours the DPT posture where the corridor touches SG.

### A.32
**Q.** What is the UK JMLSG?

**Model.** The Joint Money Laundering Steering Group's guidance
on cryptoasset onboarding in the UK.

### A.33
**Q.** What is SovereignIntervention?

**Model.** A quorum-gated sovereign primitive to rescue a stuck
swap. The quorum is the Bridge Convenor, the Sovereign Auditor,
and KoreVault sovereign custody; the bridge custody key is
reconstituted ephemerally under the 3-of-3 threshold; a refund
or claim is authored and submitted.

### A.34
**Q.** What is the Bond of Honour?

**Model.** The sovereign undertaking countersigned at enrolment.
The Bond binds the candidate to the sovereign posture above any
commercial pressure, to refuse coercion, and to escalate to the
Convenor on any sovereign breach.

### A.35
**Q.** What is the sovereign registration of Kore Collective?

**Model.** 2020/118214/07.

## 5. Section B — Scenario (10 questions, 20 marks)

Each scenario carries 2 marks. Scenarios are numbered B.01
through B.10.

### B.01
**Scenario.** A candidate authors a SwapProposal for ZAR 50,000
to USDT 2,800 on corridor `KE-BRIDGE-ZA-USDT`. Counterparty is
`persona:lab-bob`. Time-bound set to 5 minutes. KoreBridge
refuses the proposal.

**Q.** Why?

**Model.** The 5-minute time-bound is shorter than the longer
ledger's confirmation window (TRON at 57 seconds) plus the
sovereign buffer (60 minutes). The sovereign minimum is 61
minutes; the proposal is fail-closed under
`timebound.below_minimum`.

### B.02
**Scenario.** A candidate authors a SwapProposal with
`fee_split: { kore_nation: 0.20, corridor: 0.50, operator: 0.30 }`.

**Q.** How does KoreBridge respond?

**Model.** KoreBridge refuses under `fee_split.mismatch` — the
proposal's split does not resolve against the CorridorManifest's
split (40/40/20). A candidate may only use the manifest split;
any deviation is fail-closed.

### B.03
**Scenario.** A candidate attempts to ingress a swap naming
counterparty `persona:unknown-desk` on the corridor.

**Q.** What is the sovereign response?

**Model.** KoreBridge refuses at the ingress gate; emits
`bridge.policy.denied`; opens a Sentinel case as
`SWAP_INGRESS_REFUSED`; anchors the refusal on KoreChain;
notifies the corridor Convenor through the sovereign observer
channel. The candidate narrates the refusal aloud and enters it
in the cohort Honour Ledger.

### B.04
**Scenario.** A swap has transitioned to
`SWAP_PREIMAGE_REVEALED`; the time-bound expires before the
second claim.

**Q.** What is the immediate posture?

**Model.** Sentinel transitions to `SWAP_STUCK`. The candidate
requests a SovereignIntervention. The quorum assembles; the
bridge custody key is reconstituted under the 3-of-3 threshold;
a refund (or a claim, depending on the direction) is authored.

### B.05
**Scenario.** The counterparty attempts a second claim against
the already-claimed leg.

**Q.** What refuses the attempt?

**Model.** The ReentrancyGuard. The `claimed` flag on the EVM-
class HTLC has already been set; the second attempt fails under
`require(!claimed && !refunded, "settled")`.

### B.06
**Scenario.** A BridgeAttestation lands with 2-of-5
WitnessCommittee signatures.

**Q.** What is the sovereign response?

**Model.** The attestation is refused. The open-swap window is
held. A BridgeIncidentDossier opens with classification
`WitnessCommittee quorum failure`. The Convenor is notified. The
candidate waits for the next window; if the quorum is recovered,
the window closes.

### B.07
**Scenario.** OmniView reads `bridge=0.18, external=0.07`.

**Q.** Which component is a hard signal?

**Model.** The `bridge` component at 0.18. It is a non-zero
bridge-layer drift — BridgeInventory has diverged from the last
attestation. The candidate composes a reconciliation envelope;
if unresolved within one attestation window, a
BridgeIncidentDossier opens. The `external` component at 0.07 is
typically benign (delayed external anchor); it resolves on the
next anchoring window.

### B.08
**Scenario.** A court order attaches to an open swap at fund
stage.

**Q.** What does the candidate compose?

**Model.** The candidate freezes the swap (Sentinel transitions
to `SWAP_FROZEN`); composes a BondCourtDossier carrying the
order, the swap references, and the freeze narrative; awaits
discharge; on discharge, composes a BreakGlass lift envelope
under quorum (operator + Convenor + Sovereign Auditor); the
swap resumes.

### B.09
**Scenario.** A candidate requests a SovereignIntervention with
only two signatories available (Bridge Convenor + Sovereign
Auditor; KoreVault unreachable).

**Q.** What is the sovereign response?

**Model.** The intervention is refused under `quorum.shortfall`.
The 3-of-3 threshold is sovereign; an intervention cannot
proceed without all three signatories. The candidate escalates
to the Lead Faculty; the lead faculty authorises a sovereign
recovery drill to restore KoreVault reachability.

### B.10
**Scenario.** The candidate's KoreID persona certificate expires
mid-swap (between fund and claim).

**Q.** What is the sovereign response?

**Model.** The claim authored under the expired persona is
refused at the gate with `persona.expired`. The candidate re-
enrols the persona through KoreID, receives a fresh certificate,
re-authors the claim, submits it. The time-bound must still be
honoured.

## 6. Section C — Artefact Inspection (5 questions, 15 marks)

Each artefact carries 3 marks. The candidate inspects the
artefact and returns a sovereign observation.

### C.01
**Artefact.** The following HTLC contract constructor:

```solidity
constructor(bytes32 _h, address _r, address _f, uint256 _t) payable {
    preimageHash = _h;
    recipient = _r;
    refundTo = _f;
    timebound = _t;
}
```

**Q.** Identify any sovereign concern.

**Model.** The constructor accepts `_t` without validation. A
candidate's dispatch must ensure `_t` is at least
`block.timestamp + 61 minutes` at construction; the contract
itself does not enforce a floor. This is a sovereign concern:
the floor enforcement is authored at the KoreBridge dispatch
layer, not at the HTLC layer. A Practitioner narrates that
defence-in-depth would add a constructor guard.

### C.02
**Artefact.** A BridgeAttestation envelope with
`witness_committee` carrying four signatures.

**Q.** Is this envelope acceptable?

**Model.** Yes. The sovereign quorum is 3-of-5; four signatures
are above quorum and the attestation stands. The candidate
verifies each signature against the published signing keys and
verifies the quorum count.

### C.03
**Artefact.** A SwapProposal with a 36-character UETR
`2a8bd4f6e00040d7a8c6d1e2f3456789abcdef` (37 characters).

**Q.** Identify any sovereign concern.

**Model.** The UETR is 37 characters, not 36. The sovereign
invariant is 36 characters, continuous alphanumeric, no hyphens.
The proposal is fail-closed under `uetr.invalid_length`. The
candidate narrates that UETRs are immutable once generated; a
fresh UUIDv4 must be authored and the UETR formatted correctly
before re-submission.

### C.04
**Artefact.** A BridgeInventory snapshot showing
`zar_balance: 1,000,000.00; usdt_balance: 55,000.00; unclaimed_swap_count: 12`.

**Q.** What does the candidate do next?

**Model.** The candidate reconciles the snapshot against the
last BridgeAttestation inventory root, against the KoreChain
anchor, against the external chain state (SAMOS for ZAR; TRON
for USDT). Any drift is a sovereign signal; the candidate
composes a reconciliation envelope.

### C.05
**Artefact.** A FeeRouter receipt with
`kore_nation: 1,000; corridor: 1,500; operator: 500`.

**Q.** Is this consistent with the standard manifest?

**Model.** No. The standard manifest split is 40/40/20. On a
total fee of 3,000: 40% = 1,200; 40% = 1,200; 20% = 600. The
receipt shows 1,000 / 1,500 / 500 = 33.3% / 50% / 16.7%. The
candidate flags the mismatch; composes a FeeRouter anomaly
BridgeIncidentDossier; routes to the Convenor board.

## 7. Section D — Doctrinal Essay (3 questions, 30 marks)

Each essay carries 10 marks. Model answer provided for
calibration. The candidate chooses any three; or may write on
all three for moderation practice (only the best three are
counted).

### D.01
**Q.** Defend the sovereign time-bound discipline as a primary
defence against counterparty failure on an atomic swap.

**Model.** A sovereign time-bound is the deterministic
refund-path opening. Without it, a swap whose counterparty has
funded but refuses to claim would trap the counterparty's funds
indefinitely. The time-bound guarantees that, after the window,
the refund path opens unilaterally — the Practitioner can
recover without the counterparty's cooperation. The sovereign
minimum (the longer ledger's confirmation window plus the
buffer) ensures the refund path cannot race with a legitimate
late claim; the sovereign buffer is sized to absorb network
partitions, confirmation delays, and counterparty discipline
windows. A shorter time-bound is a sovereign concern because it
risks a claim/refund race; a longer time-bound is operational
acceptable but imposes capital-efficiency cost. The Practitioner
narrates the time-bound as the sovereign guarantee of
unilateral recovery — the swap's fundamental defence against
counterparty failure. Together with the ReentrancyGuard, the
CorridorWhitelist, the preimage commitment, and the
SovereignIntervention, the time-bound anchors the atomicity of
the swap under the worst-case counterparty posture. It is not
optional; it is the sovereign artefact.

### D.02
**Q.** Narrate the sovereign quorum architecture of the bridge,
and defend the 3-of-3 threshold on custody and the 3-of-5
threshold on witness as proportionate sovereign postures.

**Model.** The bridge's custody key holds the bridge inventory;
its compromise is a catastrophic sovereign event. The 3-of-3
threshold — three signatories, unanimous — is the sovereign
posture that guarantees no one signatory can author a custody
transaction. The three signatories — KoreVault sovereign
custody, Sovereign Auditor, Bridge Convenor — represent
three distinct sovereign roles with distinct sovereign
accountabilities; the unanimous threshold is the strongest
defence against insider compromise. A lower threshold (2-of-3)
would permit a coerced majority; a higher threshold (3-of-5) is
operationally fragile (a single unreachable signatory halts
custody operations). The 3-of-3 is the sovereign optimum for
the custody key.

The WitnessCommittee, by contrast, signs BridgeAttestations —
the periodic sovereign attestation of bridge state. The
attestation is a high-frequency event (every 15 minutes); a 3-
of-3 threshold would halt attestations on any single unreachable
signatory. The 3-of-5 threshold — five signatories, quorum of
three — is the sovereign posture that guarantees attestation
liveness even under two signatory failures, without weakening
the sovereign attestation to a single signatory. The five
signatories — three Kore Nation Convenors, Sovereign Auditor,
Bridge Convenor — represent the sovereign breadth across
the corridor. The 3-of-5 is the sovereign optimum for
attestation.

The two thresholds together — 3-of-3 on custody, 3-of-5 on
witness — are sovereign postures fit for their respective
artefacts.

### D.03
**Q.** The Bond of Honour is the sovereign undertaking
countersigned at enrolment. Defend the Bond as the sovereign
discipline of the BAS Practitioner.

**Model.** The Bond of Honour is the sovereign discipline that
binds the Practitioner to the sovereign posture above any
commercial, counterparty, or operator pressure. The Bond is not
rhetorical; it is a sovereign undertaking, counter-signed at
enrolment, retained in the Honour Ledger, and invoked on every
sitting. The Bond commits the Practitioner to refuse a
counterparty not on the whitelist, even when the originator is
on the Practitioner's own account list; to refuse an under-
quorum SovereignIntervention, even under treasury pressure; to
refuse a time-bound below the sovereign minimum, even under
commercial pressure; to escalate to the Convenor on any
coercion; to anchor every stage on KoreChain; and to stand at
the corridor under panel observation without degradation.

The Bond is the sovereign answer to the question "what does the
Practitioner do when the commercial posture conflicts with the
sovereign posture?" The Bond is unambiguous: the sovereign
posture prevails. A Practitioner who breaches the Bond is
referred to the Sovereign Assessment Authority; the credential
is suspended pending adjudication; the breach is recorded in
the Honour Ledger; the sponsoring institution is notified.

The Bond is the sovereign insurance for the corridor — it is
the discipline that the counterparty, the regulator observer,
the originator, and the Convenor can all rely on when they see
the Practitioner's persona on an envelope. It is not a legal
fiction; it is a sovereign instrument.

## 8. Marking Matrix

| Section | Questions | Marks |
|---|---|---|
| A (Short-Answer) | 35 | 35 |
| B (Scenario) | 10 | 20 |
| C (Artefact) | 5 | 15 |
| D (Essay) | 3 (best) | 30 |
| **Total** | **53** | **100** |

- **Distinction:** ≥ 82.
- **Pass:** ≥ 65.
- **Fail:** < 65.

### Per-section distinction thresholds

| Section | Distinction threshold |
|---|---|
| A | ≥ 28 |
| B | ≥ 16 |
| C | ≥ 12 |
| D | ≥ 25 |

A candidate who meets the overall 82 but falls below any
per-section distinction threshold is placed in the Pass band.

## 9. Moderator Commentary Exemplars

### 9.1 Section A — calibration of A.14

A candidate who answers A.14 with "No — the Sentinel enum does
not have a `LEGAL_HOLD` member; the real enums are
`TransactionState` (0..12, CREATED..FROZEN) and `SentinelState`"
is at 1 mark. A candidate who answers "Yes, `LEGAL_HOLD` is a
Sentinel state" is at 0 marks and is flagged for sovereign
concept review.

### 9.2 Section B — calibration of B.04

A candidate who narrates SovereignIntervention with the correct
quorum, the correct threshold reconstitution, the correct
sovereign artefacts (BridgeIncidentDossier, KoreChain anchor,
Honour Ledger), and the correct final Sentinel state is at 2
marks. A candidate who names SovereignIntervention but omits the
quorum or the threshold is at 1 mark. A candidate who does not
name SovereignIntervention is at 0 marks and is flagged for
sovereign posture review.

### 9.3 Section C — calibration of C.03

A candidate who identifies the 37-character length as the
sovereign concern and narrates the 36-character invariant with
the no-hyphen rule is at 3 marks. A candidate who identifies
the length issue but does not narrate the no-hyphen rule is at 2
marks. A candidate who does not identify the length issue is at
0 marks.

### 9.4 Section D — calibration of D.03

A candidate who narrates the Bond as the sovereign discipline
with at least three worked clauses (counterparty refusal,
quorum refusal, time-bound refusal), the sovereign posture
supremacy, and the escalation posture is at 8–10 marks. A
candidate who narrates the Bond rhetorically without clauses is
at 4–6 marks. A candidate who treats the Bond as a legal
fiction is at 0–3 marks.

## 10. Appeals Doctrine

A candidate who disputes a marking may appeal through the
following doctrine:

1. **Written appeal.** The candidate composes a written appeal
   citing the question, the candidate's answer, the model
   answer, and the candidate's sovereign reading.
2. **Moderator re-mark.** A second moderator (not the original)
   re-marks the disputed section.
3. **Lead Faculty adjudication.** If the re-mark differs by more
   than 3 marks from the original, the Lead Faculty adjudicates.
4. **Sovereign Examinations Board.** If the appeal concerns a
   sovereign doctrinal matter (e.g. a dispute over whether a
   named Sentinel member exists), the Sovereign Examinations
   Board adjudicates.
5. **Honour Ledger entry.** The final adjudication is recorded
   in the cohort Honour Ledger.

The appeal window is 14 sovereign days from the marking
notification; after that, the marking is final.

## 11. Closing Statement

This mock examination is the sovereign rehearsal paper for the
Bridge & Atomic Swap Practitioner credential. A candidate who
has sat this paper under examination conditions, achieved the
65-mark Pass or the 82-mark Distinction, and demonstrated
sovereign narration across all four sections is ready for the
live sitting. The paper is LICK-signed and anchored on KoreChain
at issuance; amendments are issued as new versions under the
annual review by the Sovereign Examinations Board.

## 11.A Extended short-answer supplement

The following ten additional short-answer questions (A.36–A.45)
are issued as a supplementary calibration block. They are not
marked under the 35-question section A but are circulated for
cohort rehearsal.

### A.36
**Q.** What is the KoreChain block cadence?

**Model.** 12 sovereign seconds.

### A.37
**Q.** Name the three external anchor ledgers used for triple-
anchoring bridge artefacts.

**Model.** Bitcoin mainnet (via OP_RETURN), Ethereum mainnet (via
AnchorContract), TRON mainnet (via TIP-7 anchor record).

### A.38
**Q.** What does OP_RETURN anchor on Bitcoin mainnet carry?

**Model.** The SHA-256 hash of the stage artefact, LICK-signed,
carried as the output of an unspendable OP_RETURN script.

### A.39
**Q.** What is the sovereign attestation cadence on the bridge?

**Model.** Every 15 minutes in production (5 minutes in the
laboratory).

### A.40
**Q.** What is the sovereign NTP drift threshold?

**Model.** 50 ms. A lab node or bridge node whose sovereign NTP
drift exceeds 50 ms emits a Sentinel signal and is quarantined.

### A.41
**Q.** What is Hummingbird?

**Model.** The sovereign behavioural match signal — the
Practitioner's KoreID persona carries a behavioural baseline
established over a thirty-day enrolment window; the baseline is
monitored during live sessions and drift emits a re-enrolment
trigger.

### A.42
**Q.** Name the three FROST/Schnorr signatories of the bridge
custody key.

**Model.** KoreVault sovereign custody; Sovereign Auditor;
Bridge Convenor.

### A.43
**Q.** What is PayLockX?

**Model.** The sovereign encumbrance primitive. On the bridge,
PayLockX is invoked when a swap's fiat leg must be encumbered
for a specific settlement window ahead of the swap's close.

### A.44
**Q.** What is the sovereign anchor posture on KoreChain?

**Model.** Triple-anchor: PostgreSQL write + KoreChain hash +
external anchor (Bitcoin, Ethereum, TRON).

### A.45
**Q.** What is the sovereign retention posture for an evidence
pack from the laboratory?

**Model.** The credential duration plus five sovereign years.

## 11.B Extended scenario supplement

### B.11
**Scenario.** A candidate dispatches a ZAR-to-USDT swap on
corridor `KE-BRIDGE-ZA-USDT`, fiat leg traversing Capitec; at
T+125 minutes the fiat leg has not posted.

**Q.** What is the posture?

**Model.** Capitec's SLA is 2 hours; the breach triggered
GBCC_FORCE_WITHDRAWAL_PREP at T+2h. At T+125 minutes, the
candidate is 5 minutes past the escalation; the candidate has
composed the withdrawal envelope, has notified SARB/FSCA, and
is preparing the regulator pack. The preimage has NOT been
revealed — the USDT leg is not claimed — and the refund-path
remains viable. At T+24h, the full regulator pack is composed.

### B.12
**Scenario.** A candidate observes a partial-fill on a
`persona:lab-dan` counterparty — 60% of the TRON leg has
funded; 40% has not.

**Q.** What is the posture?

**Model.** The PartialFillBuffer holds the 60%. The candidate
does NOT treat the partial-fill as a new swap; the candidate
waits for the remaining 40% until the time-bound. If the
remaining 40% lands, the swap proceeds. If it does not, the
refund-path returns the 60% to the counterparty on time-bound
expiry.

### B.13
**Scenario.** A candidate's KoreID persona's Hummingbird
behavioural baseline has drifted beyond the sovereign threshold
during a laboratory sitting.

**Q.** What is the posture?

**Model.** Hummingbird emits a re-enrolment trigger; the persona
remains valid for the current sitting but the trigger is
recorded in the Honour Ledger; the candidate re-enrols the
behavioural baseline after the sitting. The sitting is not
halted.

### B.14
**Scenario.** A regulator observer attaches to a previously-
closed swap.

**Q.** What does the candidate compose?

**Model.** A replay envelope with `replay:true`. The replay runs
read-only; no ledger write; no APO promotion; no KoreChain
double-write. ReplayLedger records the replay event. The replay
transcript is delivered to the observer through the sovereign
observer channel.

### B.15
**Scenario.** A BridgeAttestation fails to emit at the 15-minute
window; OmniView `chain` component is non-zero.

**Q.** What is the posture?

**Model.** The candidate opens a BridgeIncidentDossier with
classification `BridgeAttestation drift`. The candidate composes
a KoreChain re-anchor; waits for the next attestation window;
if the re-anchor succeeds and the attestation emits, the dossier
closes. If not, the dossier escalates to the Convenor and the
Sovereign Auditor.

## 11.C Cohort leaderboard (for calibration)

Historical mock paper results from prior cohorts are published
(anonymised) for candidate calibration:

| Cohort | n | Distinction | Pass | Fail | Median |
|---|---|---|---|---|---|
| 2024-01 | 18 | 4 | 12 | 2 | 71 |
| 2024-02 | 22 | 5 | 15 | 2 | 72 |
| 2024-03 | 20 | 6 | 12 | 2 | 74 |
| 2025-01 | 25 | 7 | 16 | 2 | 76 |
| 2025-02 | 19 | 5 | 12 | 2 | 73 |

## 11.D Pre-paper candidate checklist

Before sitting the paper, the candidate rehearses:

- [ ] Handbook §4 deep-dives read.
- [ ] Handbook §5 flows narrated aloud.
- [ ] Handbook §6 regulatory anchors memorised.
- [ ] Handbook §7 concept catalogue memorised.
- [ ] Handbook §13.A HTLC mechanics per ledger memorised.
- [ ] Handbook §13.B threshold mechanics narrated aloud.
- [ ] Handbook §13.I regulatory anchors memorised.
- [ ] Handbook §13.CC sovereign narrations rehearsed.
- [ ] All Section A canonical answers memorised.
- [ ] All Section B canonical scenarios rehearsed.
- [ ] All Section C canonical artefacts inspected.
- [ ] All Section D canonical essay skeletons drafted.

## 12. References

1. KoreBridge whitepaper.
2. KoreVault whitepaper.
3. KoreChain whitepaper.
4. KoreNation corridor plane whitepaper.
5. Sentinel whitepaper (`TransactionState` and `SentinelState`
   enum reference).
6. OmniView whitepaper (six-layer drift).
7. KorePulse whitepaper.
8. FATF Recommendation 16 (2012; 2019 VASP update).
9. ISO 20022 (2024 edition; CBPR+ usage guidelines).
10. MiCAR (Regulation (EU) 2023/1114).
11. MAS PS-N02.
12. UK JMLSG (2023 edition).
13. BIS PFMI (2012; 2023 supplement).
14. Lightning BOLT-3 HTLC specification.
15. FROST/Schnorr threshold specification.
16. BIP-340 Schnorr.
17. BIP-65 CHECKLOCKTIMEVERIFY.
18. Ethereum canonical HTLC reference.
19. TRON TIP-20 overlay specification.
20. SARB-RTGS participant manual.
21. GBCC Authority per-bank posture table.
22. CorridorManifest specification.
23. CorridorWhitelist specification.
24. BridgeCustodyKey specification.
25. BridgeAttestation specification.
26. BridgeInventory specification.
27. SwapTelemetry specification.
28. FeeRouter specification.
29. WitnessCommittee standing orders.
30. BridgeIncidentDossier reference.
31. SovereignIntervention primitive specification.
32. Honour Ledger protocol.
33. Bond of Honour canonical text.
34. Kore Collective sovereign registration (2020/118214/07).
35. Kore Academy Charter.
36. KoreChain double-anchor to triple-anchor specification.
37. BondCourtDossier specification.
38. BreakGlassProcedure specification.
39. APO pipeline specification (cross-ledger).
40. Sovereign observer channel standing orders.
