# KoreChain-DLT — Bridge & Atomic Swap — Practitioner (KN-P-DLT-BAS)
# Handbook — KN-CM-DLT-BAS-P-001-HB

## 1. Abstract

This handbook is the sovereign study companion to the Bridge &
Atomic Swap Practitioner credential (`KN-P-DLT-BAS`). It is
authored from the production codebase of KoreBridge, KoreVault,
KoreChain, and the KoreNation corridor plane, and from the
sovereign operating doctrine of the Kore Nation. The handbook
carries the deep-dive on every anchor module, the cross-module
flows the candidate must narrate, the regulatory anchors the
candidate must weave through every corridor, the concept
catalogue the candidate must hold in working memory, the worked
exemplars the candidate must rehearse, the common pitfalls the
candidate must refuse, and the exam preparation map the candidate
must execute. The handbook is the instrument against which the
candidate is measured in the written paper and in the viva.

The handbook sits under the authority of the Kore Academy faculty
board within Kore Collective (Pty) Ltd, registration 2020/118214/07.
It is counter-signed by the Lead Faculty of the KoreChain-DLT
track, LICK-signed, and anchored on KoreChain. No placeholder
text is present. Every component is named; every regulatory
anchor is real; every flow is authored from the production
corridor.

## 2. Sovereign Pillars

The Practitioner holds to the following sovereign pillars at all
times. Each pillar is narrated in the handbook, rehearsed in the
lab runbook, examined in the mock paper, and defended in the case
book.

1. **HTLC under sovereign time-bounds.** Every atomic swap is
   governed by a hashed time-locked contract whose time-bounds
   are authored under sovereign discipline.
2. **Threshold-held bridge custody keys.** Bridge custody keys
   never exist in full; they are reconstituted under FROST/Schnorr
   threshold shares.
3. **Four-stage swap lifecycle.** Propose, fund, claim, refund.
   The stages are exhaustive; the gates are evidentiary.
4. **Bridge observability.** SwapTelemetry, BridgeInventory,
   drift vectors. Observability is a sovereign discipline.
5. **Defence architecture.** ReentrancyGuard, PartialFillBuffer,
   WitnessCommittee, sovereign observer protocol.
6. **SovereignIntervention.** The quorum-gated primitive for
   stuck swaps; the BridgeIncidentDossier is its ledger.
7. **Corridor whitelisting.** No counterparty operates outside
   the CorridorWhitelist.
8. **Fee discipline.** FeeRouter splits are authored, not
   negotiated.

## 3. Historical & Doctrinal Context

### 3.1 Why the BAS track exists

The Kore Nation operates a cross-ledger corridor plane because
sovereign settlement requires the ability to discharge an
obligation on a ledger other than the one the obligation
originated on. The SWIFT rail discharges ZAR-to-USD on
correspondent banking; the TARGET2 rail discharges EUR-to-EUR on
the ECB ledger; the PASA rail discharges ZAR-to-ZAR on the SARB
ledger. None of these rails discharges a crypto-asset-to-fiat
obligation. The BAS corridor is the sovereign instrument for
precisely that discharge. The Practitioner is the operator of the
corridor.

The BAS corridor is authored on KoreBridge. KoreBridge is not a
trading venue; it is not an exchange; it is not a broker. It is
a sovereign discharge instrument. A swap on KoreBridge is a
sovereign discharge of an obligation, with the sovereign
counter-sign of the Kore Nation, the sovereign observer of the
regulator (where attached), and the sovereign anchor of KoreChain.
The candidate must hold this distinction clearly: a swap is not a
trade.

### 3.2 Why HTLC, threshold, and attestation are indispensable

A cross-ledger swap is an atomicity problem. If Alice sends the
ZAR leg and Bob fails to send the USDT leg, Alice's leg is
stranded. If Bob sends the USDT leg and Alice fails to send the
ZAR leg, Bob's leg is stranded. The HTLC resolves the atomicity
problem: both legs are either claimed (both counterparties produce
the preimage before the time-bound expires) or both legs are
refunded (the time-bound expires, the refund path discharges the
legs). There is no third outcome under sovereign discipline.

A cross-ledger swap is also a custody problem. The bridge holds
the in-flight inventory between the propose and claim stages. A
custody compromise on a bridge is a sovereign crisis. Threshold
cryptography resolves the custody problem: no single custody
holds the full key; a compromise on one custody does not expose
the bridge. KoreVault holds the sovereign custody share; the
Sovereign Auditor holds the audit share; the Bridge Convenor
holds the operational share. Reconstitution is quorum-gated and
ephemeral.

A cross-ledger swap is also an observability problem. The
corridor is examined by the Sovereign Assessment Authority and by
regulators. A swap that has no witness is a swap that cannot be
adjudicated. The BridgeAttestation is the sovereign witness: a
periodic, LICK-signed cryptographic attestation of the bridge
state. The WitnessCommittee counter-signs every BridgeAttestation.

### 3.3 Why the Practitioner operates the corridor

The Practitioner is the on-shift operator of the corridor. The
Associate has held the primitives in isolation; the Engineer
authors the corridor plane; the Practitioner operates the
corridor. Operation is not engineering: a Practitioner does not
amend a corridor manifest, does not author a new Sentinel state,
does not engineer a new HTLC primitive. A Practitioner witnesses,
dispatches, reconciles, and adjudicates the live corridor under
sovereign observer pressure. The credential is the sovereign
notice to the Kore Nation that the candidate can be trusted on
the live bridge.

### 3.4 Why the Practitioner sits between Associate and Engineer

The Associate knows the primitives; the Engineer writes the
corridor plane; the Practitioner operates. This is not a
gradient; it is a structural discipline. A corridor that is
operated by an Engineer (who is also the author) is a corridor
that has no independent witness; a corridor that is operated by
an Associate (who has not sat the Practitioner) is a corridor
that has no sovereign witness. The Practitioner is the
independent sovereign witness of the corridor, and the credential
is the sovereign notice of that witness authority.

## 4. Module Deep-Dive

### 4.1 KoreBridge — the corridor engine

KoreBridge is the corridor engine. It accepts a SwapProposal,
authors an HTLC, routes the legs across the two ledgers,
witnesses the claim window, observes the refund path, and emits
the BridgeAttestation on a sovereign cadence.

#### 4.1.1 SwapProposal

A SwapProposal carries:

- **Originator identity.** KoreID persona reference, with
  behavioural factor (Hummingbird) signal.
- **Counterparty identity.** Counterparty persona reference (on
  the counterparty side of the corridor).
- **Leg A.** Ledger, asset, amount, recipient, ledger-specific
  address format.
- **Leg B.** Ledger, asset, amount, recipient, ledger-specific
  address format.
- **Preimage commitment.** SHA-256 hash of the preimage; the
  preimage itself is held by the originator and not broadcast.
- **Time-bound.** Sovereign-authored time-bound; the expiry of
  the HTLC. Always longer than the longer of the two ledger
  confirmation windows, plus a sovereign buffer.
- **Refund path.** Deterministic refund path: where Leg A refunds
  to and where Leg B refunds to.
- **Fee split.** FeeRouter split envelope.
- **LICK signature.** HMAC-SHA256 signature over the canonicalised
  proposal, with the KoreID persona as signer.

#### 4.1.2 HTLC construction

KoreBridge constructs two on-chain HTLCs — one per ledger — with
the same preimage commitment and matching time-bounds. The
construction is sovereign:

- **Preimage commitment.** A SHA-256 hash. The preimage must be
  32 bytes of random data generated by the originator and held
  until claim.
- **Time-bound.** The expiry is absolute (a block height on
  Bitcoin, an absolute timestamp on Ethereum/TRON/CBDC rails).
  The expiry is computed under sovereign discipline: the longer
  ledger's confirmation window plus a 60-minute buffer.
- **Refund path.** The refund output in the Bitcoin HTLC; the
  `refund()` path in the Solidity contract; the refund instruction
  in the CBDC HTLC.

#### 4.1.3 Four-stage lifecycle

The four-stage lifecycle is exhaustive.

**Stage 1 — Propose.** The originator authors the SwapProposal.
KoreBridge validates the proposal, authors the two HTLCs,
anchors the proposal on KoreChain. Sentinel state:
`SWAP_PROPOSED`. No leg is funded yet.

**Stage 2 — Fund.** The originator funds Leg A (or the
counterparty funds Leg B, depending on who originates). KoreBridge
witnesses the funding on both ledgers. Sentinel state:
`SWAP_BOTH_LEGS_FUNDED`. Both legs are now committed under the
HTLCs.

**Stage 3 — Claim.** The originator reveals the preimage by
claiming one leg; the counterparty uses the revealed preimage to
claim the other leg. KoreBridge witnesses both claims. Sentinel
state: `SWAP_BOTH_LEGS_CLAIMED`. KoreChain anchor recorded.
BridgeAttestation emitted.

**Stage 4 — Refund.** If the time-bound expires without a claim,
each party executes the refund path on their own leg. KoreBridge
witnesses both refunds. Sentinel state: `SWAP_REFUNDED`. KoreChain
anchor recorded. BridgeAttestation emitted (refund variant).

#### 4.1.4 Sentinel states on the bridge

The bridge carries the following Sentinel states that extend the
core `TransactionState` (0..12) enum for the corridor plane:

- `SWAP_PROPOSED` — proposal authored, HTLCs published.
- `SWAP_LEG_A_FUNDED` — Leg A funded on its ledger.
- `SWAP_LEG_B_FUNDED` — Leg B funded on its ledger.
- `SWAP_BOTH_LEGS_FUNDED` — both legs committed.
- `SWAP_PREIMAGE_REVEALED` — preimage revealed by originator
  claim.
- `SWAP_BOTH_LEGS_CLAIMED` — both claims settled.
- `SWAP_REFUNDED` — both legs refunded after time-bound.
- `SWAP_STUCK` — one leg claimed, the other stranded; requires
  SovereignIntervention.
- `SWAP_FROZEN` — external authority has frozen the swap.

These states are examined in Section A of the mock paper.

#### 4.1.5 BridgeAttestation

The BridgeAttestation is emitted on a sovereign cadence (every
fifteen minutes under steady state; on every swap close under
operational load). It carries:

- The bridge state hash (root of all bridge ledgers).
- The BridgeInventory root hash.
- The open-swap count and their aggregate at-risk value.
- The WitnessCommittee counter-signature quorum (minimum 3 of 5).
- A LICK signature.
- A KoreChain anchor reference.

#### 4.1.6 BridgeInventory

The BridgeInventory is the live inventory ledger of the bridge.
Each row carries:

- Asset class (fiat, crypto, CBDC, stablecoin).
- Ledger.
- Corridor.
- Available balance.
- Committed-to-swap balance.
- Refunded-pending balance.

The BridgeInventory is reconciled against the KoreChain anchor
at every BridgeAttestation; any drift is recorded in the
BridgeIncidentDossier.

#### 4.1.7 SwapTelemetry

SwapTelemetry is the live telemetry of the bridge. It exposes:

- Live swap count by stage.
- Live swap at-risk aggregate.
- Mean time in stage (propose, fund, claim, refund).
- ReentrancyGuard counter (invocations refused).
- PartialFillBuffer occupancy.

SwapTelemetry feeds OmniView, KorePulse, and the Sovereign
Dashboard. Faculty exercise SwapTelemetry in Week 4 of the cohort.

### 4.2 KoreVault — the sovereign custody surface

KoreVault is the sovereign custody surface. On the bridge,
KoreVault holds:

#### 4.2.1 The bridge custody key share

KoreVault holds the sovereign share of the bridge custody key.
The Sovereign Auditor holds the audit share; the Bridge Convenor
holds the operational share. Reconstitution requires all three
shares under the FROST/Schnorr threshold scheme (3-of-3 under
sovereign discipline; the scheme technically supports t-of-n but
the sovereign policy is 3-of-3 for the bridge). The ephemeral
reconstituted key is destroyed immediately after the signing
operation; no long-lived reconstituted key is ever held.

#### 4.2.2 The cross-ledger APO pipeline

APO on the bridge is cross-ledger. A swap's SPENDABLE state
depends on:

- Both legs claimed (not one).
- BridgeAttestation LICK-signed for the settlement window.
- KoreChain anchor recorded.
- Treasury counter-signature (as on the core platform).
- Regulatory observer silence (where a regulator observer is
  attached).

A swap that has claimed one leg but not the other is not
DEPENDABLE on either leg until the other leg claims. This is the
sovereign invariant.

#### 4.2.3 PayLockX on the bridge

PayLockX holds the in-flight encumbrance on a bridge swap. The
encumbrance is released at claim or at refund; it is never
released on a one-leg claim.

### 4.3 KoreChain — the sovereign anchor

KoreChain is the sovereign anchor. On the bridge:

#### 4.3.1 Double-anchoring discipline

Every swap stage is double-anchored:

- **Internal write.** PostgreSQL write on the Kore Nation ledger.
- **KoreChain hash.** Hash of the stage artefact written on
  KoreChain.
- **External anchor.** Hash written on one external chain
  (Bitcoin `OP_RETURN`, Ethereum `AnchorContract`, TRON `TIP-7`).

A stage that is single-anchored is a fail-closed gate: the stage
does not close until all three anchor channels complete.

#### 4.3.2 External anchor ledgers

The three external anchor ledgers are Bitcoin, Ethereum, TRON.
Each one is governed by its own anchoring cadence:

- **Bitcoin.** Every six confirmations; roughly one hour.
- **Ethereum.** Every 32 confirmations; roughly 6.4 minutes.
- **TRON.** Every 19 confirmations; roughly 57 seconds.

A bridge swap's anchoring cadence is the longest of the two
legs' ledgers plus the KoreChain cadence.

#### 4.3.3 AnchorTx — the canonical anchor artefact

The AnchorTx carries the hash, the timestamp, the corridor
reference, the LICK signature, and the counter-signatures. It
is immutable once written. A Practitioner reads AnchorTx
cover-to-cover in the mock examination.

### 4.4 KoreNation (corridor plane) — the corridor authority

KoreNation operates the corridor plane. It publishes:

#### 4.4.1 CorridorManifest

A CorridorManifest is a YAML-declared triple of (jurisdiction,
rail, asset class). On the bridge, the triples are extended to
(jurisdiction, bridge corridor, asset class pair). A corridor
manifest entry for a stablecoin–fiat bridge reads:

```yaml
corridor: KE-BRIDGE-ZA-USDT
jurisdiction:
  - ZA
  - US
bridge: korebridge
asset_pair:
  leg_a: { ledger: tron, asset: USDT }
  leg_b: { ledger: samos, asset: ZAR }
timebound_buffer_minutes: 60
fee_split:
  kore_nation: 0.40
  corridor: 0.40
  operator: 0.20
witness_quorum: 3-of-5
whitelisted_counterparties:
  - persona:capiteus
  - persona:investec-nostro
```

#### 4.4.2 CorridorWhitelist

The CorridorWhitelist is the enforced whitelist of counterparties
per corridor. A counterparty not on the whitelist is refused at
ingress. A whitelist update is authored at the KoreNation
Convenor board, LICK-signed, anchored, and published through the
sovereign observer channel.

#### 4.4.3 WitnessCommittee

The WitnessCommittee is the sovereign committee that
counter-signs every BridgeAttestation. It comprises five
sovereign signatories: three KoreNation Convenors, the Sovereign
Auditor, and the Bridge Convenor. The quorum for the attestation
is 3-of-5. A BridgeAttestation that lands with less than 3 is
refused under fail-closed.

## 5. Cross-Module Flows

The Practitioner narrates the following cross-module flows under
panel pressure. Each flow is exercised in the laboratory block
and examined in the mock paper.

### 5.1 Flow A — A happy-path ZAR-to-USDT swap

The originator (Alice, persona `persona:alice-za`) funds a ZAR
leg on SAMOS; the counterparty (Bob, persona `persona:bob-us`)
funds a USDT leg on TRON. The preimage is revealed by Bob's
claim on the ZAR leg; Alice uses the revealed preimage to claim
the USDT leg. The flow:

- **T+0.** Alice authors the SwapProposal. KoreBridge validates.
  Sentinel: `SWAP_PROPOSED`. Anchor emitted.
- **T+30 s.** Alice funds the ZAR leg on SAMOS (the SAMOS rail
  is T+0 instant). SwapTelemetry records `SWAP_LEG_A_FUNDED`.
- **T+60 s.** Bob funds the USDT leg on TRON. Sentinel:
  `SWAP_BOTH_LEGS_FUNDED`. Anchor emitted.
- **T+90 s.** Bob claims the ZAR leg by presenting the preimage.
  SwapTelemetry records `SWAP_PREIMAGE_REVEALED`.
- **T+120 s.** Alice claims the USDT leg by presenting the
  preimage revealed by Bob's claim. Sentinel:
  `SWAP_BOTH_LEGS_CLAIMED`. BridgeAttestation emitted. Anchor
  emitted. APO: `SPENDABLE` on both legs (with treasury counter-
  signature).

### 5.2 Flow B — A refund-path swap

The originator authors the proposal. Both legs fund. The
counterparty does not claim within the time-bound. The
originator does not reveal the preimage. Both legs refund. The
flow:

- **T+0.** Alice authors the SwapProposal. Sentinel:
  `SWAP_PROPOSED`.
- **T+30 s.** Alice funds the ZAR leg. `SWAP_LEG_A_FUNDED`.
- **T+60 s.** Bob funds the USDT leg. `SWAP_BOTH_LEGS_FUNDED`.
- **T+60 min + buffer.** Time-bound expires. Bob does not claim;
  Alice does not reveal. Both legs refund via the refund path.
  Sentinel: `SWAP_REFUNDED`. BridgeAttestation emitted (refund
  variant). KoreChain anchor recorded.

### 5.3 Flow C — A stuck-swap SovereignIntervention

The originator reveals the preimage; Bob claims the ZAR leg. A
network partition isolates Alice from the TRON ledger before she
can claim the USDT leg. The time-bound expires. The USDT leg
does not refund (because the preimage has already been revealed
and the refund path is conditional on the time-bound being
reached without a claim — which is the case — but Alice cannot
submit the refund transaction due to the partition). The flow:

- **T+0 through T+90 s.** As Flow A.
- **T+90 s.** Bob claims the ZAR leg; preimage revealed.
- **T+60 min + buffer.** Time-bound expires. Alice has not
  claimed the USDT leg; the refund path is usable but Alice
  cannot reach it. Sentinel: `SWAP_STUCK`.
- **T+60 min + buffer + 15 min.** The Bridge Convenor convenes
  a SovereignIntervention. Quorum: Bridge Convenor + Sovereign
  Auditor + KoreVault sovereign custody. The intervention
  authors the refund transaction on Alice's behalf, signed under
  the threshold-reconstituted bridge custody key. BridgeIncidentDossier
  opened; resolution anchored.

### 5.4 Flow D — A BreakGlass freeze of a swap under external
authority

A court order (the Western Cape High Court) attaches to the
swap during the fund stage. The swap is frozen under external
authority. The flow:

- **T+0 through T+60 s.** As Flow A. Both legs funded.
- **T+61 s.** External authority envelope arrives. Sentinel:
  `SWAP_FROZEN`. Both HTLCs are witnessed as frozen on their
  respective ledgers. Neither leg can claim; neither leg can
  refund.
- **T+N.** External authority is discharged (court order
  concluded). BreakGlass procedure lifts the freeze. Quorum:
  operator + Convenor + Sovereign Auditor. Sentinel:
  `SWAP_BOTH_LEGS_FUNDED` (returns to prior state). Swap
  resumes.

### 5.5 Flow E — A regulator-observed audit replay

A regulator (FSCA) attaches as a CC-only observer on a closed
swap. The observer requests a replay of the swap for forensic
purposes. The flow:

- **T+0.** Observer attaches. Sentinel: `SWAP_REGULATOR_OBSERVING`.
- **T+0.** Practitioner composes a replay envelope with
  `replay:true`.
- **T+0 through T+N.** Replay runs read-only. No ledger write;
  no APO promotion; no KoreChain double-write. The ReplayLedger
  records the replay event. The OmniView drift vector reads
  zero.
- **T+N.** Replay transcript delivered to the observer through
  the sovereign observer channel.

## 6. Regulatory & Standards Anchors

The Practitioner narrates the following regulatory and standards
anchors. Each anchor is woven through the flow and the laboratory
exercises.

1. **ISO 20022 asset-tokenisation messaging.** The bridge uses
   ISO 20022 message shapes for the fiat leg.
2. **FATF Recommendation 16.** Originator and beneficiary data
   under the Travel Rule, VASP-to-VASP. The bridge is authored
   to produce the originator/beneficiary record at proposal
   time.
3. **MiCAR — CASP requirements.** Crypto-asset service provider
   requirements under Regulation (EU) 2023/1114. The bridge's
   CASP posture is authored in the CorridorManifest.
4. **MAS PS-N02 DPT.** Digital Payment Token rules under the
   Monetary Authority of Singapore. Relevant for swaps touching
   SG jurisdictions.
5. **UK JMLSG guidance.** Cryptoasset onboarding guidance;
   relevant for UK counterparties.
6. **BIS Principles for Financial Market Infrastructures.** The
   bridge is authored to honour PFMI principles for settlement
   finality, segregation, and operational risk.
7. **SWIFT CSP.** Where the fiat leg traverses SWIFT.
8. **FATF Rec 10.** Customer due diligence; honoured through
   KoreID.

## 7. Concept Catalogue

The Practitioner holds the following concepts in working memory.
Each is narrated in the handbook deep-dive and examined in the
mock paper.

### 7.1 HTLC

Hashed time-locked contract. Two legs; same preimage commitment;
same time-bound; refund path on expiry.

### 7.2 SwapProposal

Originator proposal describing both legs, the preimage commitment,
the time-bound, and the refund path.

### 7.3 BridgeCustodyKey

Threshold-signed custody key holding bridge inventory. 3-of-3
sovereign policy; FROST/Schnorr t-of-n scheme.

### 7.4 ClaimProofWindow

Window within which claim proofs must be presented. Equal to the
HTLC time-bound minus the sovereign buffer.

### 7.5 ReentrancyGuard

Defence preventing re-entrant claim or refund attempts on the
same HTLC. Counters are exposed on SwapTelemetry.

### 7.6 SovereignIntervention

Quorum-gated primitive for stuck swaps. Bridge Convenor +
Sovereign Auditor + KoreVault sovereign custody; threshold-
reconstituted bridge custody key used to author the refund.

### 7.7 BridgeInventory

Live inventory ledger per asset class and corridor.

### 7.8 SwapTelemetry

Telemetry stream exposing bridge health metrics.

### 7.9 PartialFillBuffer

Transient buffer holding partially-filled swaps; discharged at
claim or at refund.

### 7.10 FeeRouter

Splits fees across Kore Nation, corridor, and operator accounts.

### 7.11 BridgeAttestation

Periodic cryptographic attestation of bridge state. LICK-signed;
WitnessCommittee counter-signed (3-of-5).

### 7.12 CorridorWhitelist

Whitelist of permitted bridge corridors per counterparty.
Enforced at ingress.

### 7.13 SwapRefundPath

Deterministic refund path if the counterparty fails.

### 7.14 WitnessCommittee

Committee validating bridge swap evidence. 5 signatories; 3-of-5
quorum.

### 7.15 BridgeIncidentDossier

Canonical dossier for bridge incidents and resolutions.

### 7.16 LICK (on the bridge)

HMAC-SHA256 signing envelope used on every bridge call. HSM-
backed in Azure Key Vault; never plaintext.

### 7.17 UETR (on the bridge)

UUIDv4 formatted as 36-character continuous alphanumeric (no
hyphens) propagated through every stage of the swap.

### 7.18 Sentinel enums (on the bridge)

TransactionState (0..12) extended with the nine swap states in
§4.1.4.

## 8. Worked Exemplars

### 8.1 Exemplar A — A stablecoin swap under normal load

Alice (ZAR) and Bob (USDT) swap at the market-making desk rate.
Propose; fund; claim; fund releases. Full trace:

```
T+0.000 s  SwapProposal authored; LICK signature valid; corridor
           KE-BRIDGE-ZA-USDT resolves.
T+0.120 s  HTLCs authored on SAMOS and TRON.
T+0.200 s  KoreChain anchor recorded.
T+30.00 s  Alice funds ZAR leg on SAMOS.
T+60.00 s  Bob funds USDT leg on TRON.
T+60.01 s  Sentinel SWAP_BOTH_LEGS_FUNDED; anchor recorded.
T+90.00 s  Bob claims ZAR leg; preimage revealed.
T+120.0 s  Alice claims USDT leg.
T+120.5 s  Sentinel SWAP_BOTH_LEGS_CLAIMED; BridgeAttestation
           emitted; WitnessCommittee quorum 4-of-5; KoreChain
           anchor recorded.
T+121.0 s  APO SPENDABLE on both legs under treasury counter-
           signature.
```

Evidence pack: SwapProposal envelope, two HTLC transactions
(SAMOS, TRON), two claim transactions, two KoreChain anchors,
BridgeAttestation envelope, WitnessCommittee signatures,
treasury counter-signature envelope.

### 8.2 Exemplar B — A refund-path swap

Alice and Bob propose a swap; Alice funds; Bob does not fund.
Time-bound expires. Alice refunds her leg. No preimage revealed.
Full trace:

```
T+0.000 s  SwapProposal authored.
T+30.00 s  Alice funds ZAR leg on SAMOS.
T+30.01 s  Sentinel SWAP_LEG_A_FUNDED.
T+60 min   Time-bound on Leg A nears; Bob has not funded. Alice
           refunds her leg via the refund path.
T+60 min+  Sentinel SWAP_REFUNDED (unilateral-refund variant);
           BridgeAttestation emitted; KoreChain anchor recorded.
```

Evidence pack: SwapProposal envelope, one HTLC transaction
(SAMOS), refund transaction (SAMOS), KoreChain anchor,
BridgeAttestation envelope.

### 8.3 Exemplar C — A SovereignIntervention rescue

Alice and Bob fund a swap. Bob claims. A network partition
strands Alice. SovereignIntervention is invoked. The bridge
custody key is reconstituted under the threshold scheme. The
refund is authored on Alice's behalf. BridgeIncidentDossier is
published. Full trace:

```
T+0.000 s  SwapProposal authored.
T+60.00 s  Both legs funded.
T+90.00 s  Bob claims ZAR leg; preimage revealed.
T+60 min+  Time-bound expires. Alice has not claimed. Sentinel
           SWAP_STUCK. SovereignIntervention convened.
T+60 min+15  Bridge custody key reconstituted (3-of-3 threshold).
             Refund transaction authored. TRON refund submitted.
T+60 min+20  Refund confirms on TRON. Sentinel SWAP_REFUNDED
             (sovereign-intervention variant). BridgeIncidentDossier
             published. KoreChain anchor recorded.
```

### 8.4 Exemplar D — A CBDC-to-stablecoin swap

Where the fiat leg is a CBDC (say, the Bank of China digital
yuan) and the crypto leg is a stablecoin (say, USDT), the swap
shape is structurally identical; the difference is that the CBDC
leg's HTLC is authored in the CBDC rail's HTLC primitive and the
confirmation window is the CBDC's instant finality (sub-second).

### 8.5 Exemplar E — A regulator-observed closed-corridor replay

A closed swap is replayed under regulator observation. The
replay is read-only. No ledger write; no APO promotion; no
KoreChain double-write. The observer receives the replay
transcript.

## 9. Common Pitfalls

The Practitioner refuses the following pitfalls. Each is a
sovereign doctrinal breach and is grounds for a panel fail.

1. **Treating a swap as a trade.** A swap is a sovereign
   discharge; it is not a market order.
2. **Authoring a time-bound shorter than the longer ledger's
   confirmation window.** Invariable refund-path failure.
3. **Reconstituting the bridge custody key under less than the
   3-of-3 policy quorum.** Sovereign custody breach.
4. **Promoting APO on a single-leg claim.** Sovereign invariant
   breach.
5. **Emitting a BridgeAttestation without the 3-of-5
   WitnessCommittee quorum.** Fail-closed breach.
6. **Admitting a counterparty not on the CorridorWhitelist.**
   Fail-closed ingress breach.
7. **Treating a regulator observer as an instructor.** Sovereign
   observer protocol breach.
8. **Skipping the KoreChain double-anchor on any stage.** Audit
   integrity breach.
9. **Reusing a preimage across swaps.** Catastrophic cryptographic
   breach.
10. **Authoring a refund path that depends on counterparty
    action.** Sovereign discipline breach; refund paths are
    unilaterally executable.
11. **Promoting APO without the treasury counter-signature.**
    Sovereign invariant breach.
12. **Treating SwapTelemetry noise as a swap-health anomaly
    without corroboration.** Excessive alerting discipline.
13. **Authoring a corridor manifest as a Practitioner.**
    Credential-scope breach; corridor manifests are authored at
    Engineer rung or above.
14. **Dispatching a swap on a corridor whose fee split is
    inconsistent with the manifest.** FeeRouter discipline breach.
15. **Closing a SwapIncidentDossier without sovereign counter-
    signature.** Dossier integrity breach.

## 10. Exam Preparation Map

The Practitioner prepares for the written paper against the
following map. The mock examination executes the map; the
candidate should sit the mock paper at Week 10 and again at Week
11 before the live sitting.

| Section | Coverage | Handbook reference |
|---|---|---|
| A.01–A.10 | Swap primitives, HTLC, SwapProposal | §4.1, §7.1–§7.5 |
| A.11–A.20 | Threshold custody, APO on the bridge | §4.2, §7.3 |
| A.21–A.35 | Sentinel states, regulatory anchors | §4.1.4, §6 |
| B.01–B.15 | Scenario adjudication | §5, §9 |
| C.01–C.05 | Artefact inspection | §8 |
| D.01–D.03 | Sovereign essay | §3 |

### 10.A Exam technique for the BAS sitting

The BAS sitting is narrative-heavy. Candidates should practise:

- **Naming the HTLC primitive.** Candidates who use "the
  contract" rather than "the HTLC" lose precision marks.
- **Naming the threshold.** 3-of-3 under sovereign policy, even
  though the scheme is t-of-n.
- **Narrating the quorum.** Bridge Convenor + Sovereign Auditor
  + KoreVault sovereign custody.
- **Citing the regulatory anchor.** Each scenario touches at
  least one regulatory anchor; candidates should cite by name
  and by article/section.

## 11. Reading List

1. KoreBridge whitepaper (current edition).
2. KoreVault whitepaper.
3. KoreChain whitepaper.
4. KoreNation corridor plane whitepaper.
5. KoreChain-Certification whitepaper.
6. Kore Academy Charter.
7. ISO 20022 asset-tokenisation messaging.
8. FATF Recommendation 16 (Travel Rule; VASP-to-VASP adapted).
9. MiCAR — Regulation (EU) 2023/1114.
10. MAS PS-N02 — Digital Payment Token guidance.
11. UK JMLSG cryptoasset guidance.
12. BIS Principles for Financial Market Infrastructures.
13. SWIFT CSP framework.
14. FATF Rec 10 — Customer due diligence.
15. Lightning BOLT-3 HTLC specification (cross-reference for
    HTLC construction).
16. FROST/Schnorr threshold signature specification.
17. Bitcoin `OP_RETURN` specification.
18. Ethereum `AnchorContract` interface specification.
19. TRON TIP-7 anchoring specification.
20. SARB-RTGS participant manual (where ZAR leg on SAMOS).
21. TARGET2 participant manual (where EUR leg on TARGET2).
22. Sovereign Examinations Board standing orders (2024 edition).
23. Sovereign Assessment Authority moderator handbook (2024
    edition).
24. KoreChain anchoring cadence specification.
25. SwapTelemetry schema reference.
26. BridgeInventory layout reference.
27. SovereignIntervention primitive specification.
28. WitnessCommittee standing orders.
29. CorridorWhitelist maintenance protocol.
30. BridgeIncidentDossier reference.

## 12. Extended Concept Catalogue

### 12.1 HonourLedger

The HonourLedger is the sovereign ledger of candidate standing.
On the bridge, an HonourLedger entry records:

- Every swap the Practitioner has witnessed.
- Every SovereignIntervention the Practitioner has participated
  in.
- Every BridgeIncidentDossier the Practitioner has counter-signed.
- Every observer comment the Practitioner has responded to.

### 12.2 KoreIdPersona

The KoreID persona is the sovereign identity of the operator.
On the bridge, the persona carries:

- The operator's sovereign identity factor (KoreID identity
  document).
- The operator's knowledge factor (sovereign passphrase).
- The operator's behavioural factor (Hummingbird signal).

### 12.3 OmniView on the bridge

OmniView on the bridge exposes a six-layer drift vector:

- `edge` — the ingress gateway.
- `core` — the corridor engine.
- `vault` — the custody ledger.
- `chain` — the KoreChain anchor.
- `bridge` — the BridgeInventory.
- `external` — the external chain anchors.

A non-zero drift on any layer is a Sentinel signal.

### 12.4 PasaNodeDeskCrossing

Where the fiat leg traverses PASA, the PasaNodeDeskCrossing
witness event is required before the fiat leg's APO can promote.

### 12.5 Hummingbird behavioural match

The Hummingbird signal is the KoreID behavioural factor. On the
bridge, a mis-match is treated as a persona re-enrolment trigger.

### 12.6 PayLockX encumbrance

PayLockX holds the in-flight encumbrance on a bridge swap. It is
released at claim or at refund.

### 12.7 SovereignCorridorConvenor

The KoreNation Convenor of the corridor. A Practitioner does not
override the Convenor; a Practitioner counter-signs the Convenor
on a BreakGlass lift.

### 12.8 BondCourtDossier

The sovereign dossier compiled for a BreakGlass lift under
external authority. On the bridge, it carries the court order,
the Sentinel case history, the BridgeIncidentDossier, and the
KoreChain anchor reference.

### 12.9 KorePulse event envelope

KorePulse is the sovereign event bus; every bridge event is
mirrored on KorePulse with a LICK signature.

### 12.10 KoreChain double-anchor

On the bridge, the double-anchor expands to a triple-anchor:
PostgreSQL, KoreChain, external chain.

## 13. Doctrinal Reading Companion

Each handbook section is paired with a reading anchor. The
companion is intended for the self-study hours.

| Section | Reading anchor |
|---|---|
| §1 Abstract | KoreChain-Certification whitepaper |
| §2 Sovereign Pillars | Kore Academy Charter |
| §3 Historical context | KoreBridge whitepaper §1 |
| §4 Module deep-dive | KoreBridge §2–§5; KoreVault §4; KoreChain §3; KoreNation corridor plane whitepaper |
| §5 Flows | Lab runbook §5–§6 |
| §6 Regulatory | FATF Rec 16; MiCAR; MAS PS-N02; UK JMLSG |
| §7 Concepts | Threshold scheme specification; HTLC specification |
| §8 Exemplars | Lab runbook L-01 through L-15 |
| §9 Pitfalls | Case scenarios §4 |
| §10 Exam map | Mock examination |
| §11 Reading list | N/A |

## 13.A Deep-dive — HTLC mechanics per ledger

The HTLC primitive is authored on three ledger classes on the
corridor: Bitcoin-class (Bitcoin, BCH, LTC), EVM-class (Ethereum,
Polygon, BSC), and TRON-class (TRX, USDT-TRC20). Each carries a
ledger-specific HTLC shape that the Practitioner must be able to
narrate.

### 13.A.1 Bitcoin-class HTLC

A Bitcoin-class HTLC is an output script of the form:

```
OP_IF
    OP_SHA256 <preimage_hash> OP_EQUALVERIFY
    OP_DUP OP_HASH160 <recipient_pubkey_hash> OP_EQUALVERIFY
    OP_CHECKSIG
OP_ELSE
    <timelock> OP_CHECKLOCKTIMEVERIFY OP_DROP
    OP_DUP OP_HASH160 <refund_pubkey_hash> OP_EQUALVERIFY
    OP_CHECKSIG
OP_ENDIF
```

- `<preimage_hash>` is the SHA-256 of the 32-byte preimage.
- `<timelock>` is the absolute block height at which the refund
  path opens.
- `<recipient_pubkey_hash>` is the counterparty's address hash.
- `<refund_pubkey_hash>` is the originator's address hash.

The Bitcoin-class HTLC is irrevocable once mined; the refund
path is only usable after the `<timelock>` block height. A
Practitioner computes the `<timelock>` as: the current block
height plus the confirmation window plus the sovereign buffer.

### 13.A.2 EVM-class HTLC

An EVM-class HTLC is a Solidity contract of the canonical form:

```solidity
contract BridgeHTLC {
    bytes32 public immutable preimageHash;
    address public immutable recipient;
    address public immutable refundTo;
    uint256 public immutable timebound;
    bool public claimed;
    bool public refunded;

    constructor(bytes32 _h, address _r, address _f, uint256 _t) payable {
        preimageHash = _h;
        recipient = _r;
        refundTo = _f;
        timebound = _t;
    }

    function claim(bytes32 preimage) external nonReentrant {
        require(!claimed && !refunded, "settled");
        require(sha256(abi.encode(preimage)) == preimageHash, "preimage");
        claimed = true;
        (bool ok, ) = recipient.call{value: address(this).balance}("");
        require(ok);
    }

    function refund() external nonReentrant {
        require(!claimed && !refunded, "settled");
        require(block.timestamp >= timebound, "early");
        refunded = true;
        (bool ok, ) = refundTo.call{value: address(this).balance}("");
        require(ok);
    }
}
```

The `nonReentrant` modifier is the ReentrancyGuard; the
`preimage` argument must hash to `preimageHash` under SHA-256;
the `timebound` is an absolute UNIX timestamp.

### 13.A.3 TRON-class HTLC

TRON carries its own HTLC primitive (TRC-20 with HTLC overlay).
The mechanics are structurally the same as EVM-class with TRX as
the native token. For USDT-TRC20 swaps, the HTLC is written
against the USDT contract with an approve-and-transferFrom
choreography.

### 13.A.4 CBDC-class HTLC

CBDC rails (e.g. BoC digital yuan, SARB Project Khokha CBDC
prototype) publish their own HTLC primitives. On the Kore corridor,
a CBDC HTLC is invoked through the CBDC rail's sovereign API. The
construction is not open-source; the Practitioner relies on the
rail's published primitive and trusts the rail's sovereign
custody. The confirmation window is typically sub-second.

## 13.B Deep-dive — threshold signature mechanics

The bridge custody key is held under a 3-of-3 FROST/Schnorr
threshold scheme. The scheme in operation:

### 13.B.1 Key generation

At bridge bootstrap, three signatories — KoreVault sovereign
custody, Sovereign Auditor, Bridge Convenor — participate in a
distributed key generation (DKG) ceremony. Each signatory emerges
with a share `s_i` of the private key; the public key is computed
from the shares and published as the bridge custody key. No
signatory holds the full private key.

### 13.B.2 Signing

To sign a transaction (typically a SovereignIntervention refund),
each signatory produces a nonce commitment, then a signature
share over the message. The shares are aggregated into a single
Schnorr signature. The aggregated signature is indistinguishable
on-chain from a single-signer signature.

### 13.B.3 Reconstitution discipline

Under sovereign policy, the signing operation is single-use: a
fresh nonce is generated for each signing; the signature shares
are destroyed after aggregation; the aggregated signature is
published and anchored; the private key shares are preserved (they
are long-lived). There is no ephemeral full-key reconstitution;
the scheme is threshold-signing, not threshold-encryption.

### 13.B.4 Revocation and rotation

The bridge custody key is rotated every twelve sovereign months
or on any sovereign compromise event. Rotation is a fresh DKG
with a new public key; the old key is revoked; all in-flight
swaps under the old key are completed or recovered before
rotation.

## 13.C Deep-dive — CorridorManifest syntax

A CorridorManifest is YAML. The Practitioner reads it but does
not author it; authorship is reserved to the Engineer rung.

```yaml
corridor: KE-BRIDGE-ZA-USDT
jurisdiction:
  - ZA
  - US
bridge: korebridge
asset_pair:
  leg_a:
    ledger: samos
    asset: ZAR
    iso_4217: "710"
  leg_b:
    ledger: tron
    asset: USDT
    contract: "TXYZLgcHE..."
timebound:
  minimum_minutes: 60
  buffer_minutes: 60
confirmation_windows:
  samos: { seconds: 1 }
  tron: { confirmations: 19, seconds_est: 57 }
fee_split:
  kore_nation: 0.40
  corridor: 0.40
  operator: 0.20
witness_quorum: 3-of-5
anchor:
  bitcoin: required
  ethereum: optional
  tron: required
regulatory:
  - fatf_rec_16
  - iso_20022
  - mas_ps_n02
  - uk_jmlsg
  - micar
whitelisted_counterparties:
  - persona:capiteus
  - persona:investec-nostro
  - persona:usdt-desk-us
```

The Practitioner reads the manifest on every corridor dispatch
and refuses a dispatch that does not resolve against the manifest.

## 13.D Deep-dive — BridgeAttestation envelope

The BridgeAttestation envelope is JSON:

```json
{
  "attestation_id": "ba-01JBCAF8RBMG9J4PGEEP9RZ0XP",
  "corridor": "KE-BRIDGE-ZA-USDT",
  "window_start": "2026-04-20T12:00:00Z",
  "window_end":   "2026-04-20T12:15:00Z",
  "bridge_state_root": "0x9a1f...",
  "inventory_root":    "0x73c2...",
  "open_swap_count": 14,
  "at_risk_zar": 104500.00,
  "at_risk_usdt": 5890.00,
  "witness_committee": [
    { "signer": "korenation-convenor-a", "sig": "..." },
    { "signer": "korenation-convenor-b", "sig": "..." },
    { "signer": "korenation-convenor-c", "sig": "..." },
    { "signer": "sovereign-auditor",     "sig": "..." },
    { "signer": "bridge-convenor",       "sig": "..." }
  ],
  "lick": "...",
  "korechain_anchor": "kc-01JBCAFDEF..."
}
```

The Practitioner reads the envelope, verifies the LICK signature,
verifies the WitnessCommittee quorum (3-of-5 minimum), and
verifies the KoreChain anchor. A BridgeAttestation that fails any
of these checks is fail-closed.

## 13.E Deep-dive — BridgeIncidentDossier

A BridgeIncidentDossier is the canonical dossier for a bridge
incident. It carries:

1. The incident classification (re-entrancy, partial-fill,
   stuck-swap, SovereignIntervention, CorridorWhitelist breach,
   WitnessCommittee quorum failure).
2. The affected swap references (UETR, corridor, ledgers, amounts).
3. The BridgeAttestation envelope for the affected window.
4. The SwapTelemetry snapshot.
5. The BridgeInventory snapshot.
6. The resolution narrative.
7. The Sentinel case references.
8. The KoreChain anchor reference.
9. The regulatory observer correspondence (if any).
10. The sovereign counter-signatures.

The dossier is LICK-signed, anchored on KoreChain, retained for
the credential duration plus five sovereign years.

## 13.F Deep-dive — Sentinel doctrine on the bridge

Sentinel on the bridge carries nine states that extend the core
`TransactionState` enum. The transitions are:

- `SWAP_PROPOSED` → `SWAP_LEG_A_FUNDED` (on Leg A fund
  confirmation) or `SWAP_LEG_B_FUNDED` (on Leg B fund
  confirmation).
- `SWAP_LEG_A_FUNDED` + `SWAP_LEG_B_FUNDED` → `SWAP_BOTH_LEGS_FUNDED`.
- `SWAP_BOTH_LEGS_FUNDED` → `SWAP_PREIMAGE_REVEALED` (on first
  claim).
- `SWAP_PREIMAGE_REVEALED` → `SWAP_BOTH_LEGS_CLAIMED` (on second
  claim).
- `SWAP_BOTH_LEGS_FUNDED` → `SWAP_REFUNDED` (on time-bound
  expiry with unilateral refunds).
- `SWAP_PREIMAGE_REVEALED` → `SWAP_STUCK` (on time-bound expiry
  after preimage reveal but before second claim).
- Any state → `SWAP_FROZEN` (on external-authority attach).
- `SWAP_STUCK` → `SWAP_BOTH_LEGS_CLAIMED` (on successful
  SovereignIntervention claim) or `SWAP_REFUNDED` (on successful
  SovereignIntervention refund).

The Practitioner narrates these transitions under panel pressure.

## 13.G Deep-dive — OmniView drift on the bridge

OmniView on the bridge exposes six layers (see §12.3). The drift
vector is computed per swap per anchoring window:

```
drift = [edge, core, vault, chain, bridge, external]
```

Each component is the hash delta between the expected state and
the observed state. A zero vector is steady state. A non-zero
component is a Sentinel signal; the Practitioner reconciles the
component, composes a reconciliation envelope, and anchors it.

A non-zero `chain` component indicates a KoreChain drift; this is
a serious sovereign signal (the internal write has not propagated
to KoreChain) and triggers a BridgeAttestation refusal until
resolved.

A non-zero `external` component indicates a delayed external
anchor; this is typically benign (the Bitcoin cadence is
every hour) and resolves on the next anchoring window.

## 13.H Deep-dive — FeeRouter discipline

The FeeRouter splits swap fees into three accounts:

1. **Kore Nation.** Default 40%. Accrued on the Kore Treasury
   account.
2. **Corridor.** Default 40%. Accrued on the corridor Convenor
   account.
3. **Operator.** Default 20%. Accrued on the operator account
   registered on the CorridorManifest.

The split is authored in the CorridorManifest; a dispatch that
resolves against a split inconsistent with the manifest is
fail-closed. The FeeRouter emits a fee receipt per swap; the
receipts are aggregated weekly under a sovereign treasury
reconciliation.

A Practitioner may propose a split amendment at the Convenor
board; the amendment is adopted under a 3-of-5 Convenor quorum
and published on the manifest with LICK signature and KoreChain
anchor.

## 13.I Deep-dive — regulatory anchors expanded

### 13.I.1 ISO 20022 asset-tokenisation

ISO 20022 asset-tokenisation messaging is the canonical message
shape for tokenised assets. On the bridge, the fiat leg's message
is a PACS.008/009 MX (or CBPR+ adapted) envelope; the crypto
leg's message is an ISO 20022 asset-tokenisation record. The
Practitioner narrates the message shape at the mock paper and
reads the message in the laboratory block.

### 13.I.2 FATF Recommendation 16

FATF Rec 16 is the Travel Rule. On the bridge, the rule requires
originator and beneficiary data to travel with the swap. The
SwapProposal includes the originator and beneficiary records; the
records are propagated in the BridgeAttestation and anchored on
KoreChain.

The Travel Rule adaptation for VASP-to-VASP (under the FATF 2019
update) requires the originator's name, account reference,
address, and national identification; the beneficiary's name and
account reference. The bridge is authored to honour these fields
at proposal time.

### 13.I.3 MiCAR (Regulation (EU) 2023/1114)

MiCAR governs crypto-asset service providers (CASPs) in the EU.
The bridge is authored as a CASP where the corridor touches an
EU jurisdiction; the CASP posture is recorded in the
CorridorManifest. Requirements include:

- CASP authorisation.
- Own funds requirements.
- Marketing restrictions.
- Ongoing transparency.
- Market integrity discipline.

### 13.I.4 MAS PS-N02

MAS PS-N02 governs Digital Payment Token services under the
Monetary Authority of Singapore. Swaps touching SG jurisdictions
honour the DPT posture. Requirements include:

- DPT service provider licensing.
- Customer due diligence.
- Technology risk management.
- Wallet security requirements.

### 13.I.5 UK JMLSG

JMLSG is the Joint Money Laundering Steering Group's guidance on
cryptoasset onboarding. UK counterparties are onboarded under
JMLSG discipline; the posture is recorded in the
CorridorManifest.

### 13.I.6 BIS PFMI

The Bank for International Settlements publishes the Principles
for Financial Market Infrastructures (PFMI). The bridge is
authored to honour PFMI principles for settlement finality,
segregation, and operational risk. The WitnessCommittee is the
PFMI sovereign body for the corridor.

## 13.J Additional worked exemplars

### 13.J.1 Exemplar F — A CBPR+ MX PACS.008 fiat leg

Where the fiat leg on a swap is an ISO 20022 CBPR+ MX PACS.008,
the envelope is authored by KoreBridge (not by KoreNet.API
directly), and is signed under a bridge-specific LICK scope. The
envelope carries:

```xml
<Document xmlns="urn:iso:std:iso:20022:tech:xsd:pacs.008.001.10">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>KNB-UETR-36-CHAR-NO-HYPHENS</MsgId>
      <CreDtTm>2026-04-20T12:00:00Z</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>KNB-INSTR-...</InstrId>
        <EndToEndId>KNB-E2E-...</EndToEndId>
        <UETR>36charalphanumnohyphens01JBCAFRT</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy="ZAR">104500.00</IntrBkSttlmAmt>
      <ChrgBr>SLEV</ChrgBr>
      <Dbtr>...</Dbtr>
      <DbtrAgt>...</DbtrAgt>
      <CdtrAgt>...</CdtrAgt>
      <Cdtr>...</Cdtr>
      <RmtInf>
        <Ustrd>Bridge leg A: corridor KE-BRIDGE-ZA-USDT</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>
```

The UETR is formatted as a 36-character continuous alphanumeric
string (no hyphens). The envelope is PACS.008/009 MX — not a
SEPA SCT — because the source bank is a non-SEPA participant.

### 13.J.2 Exemplar G — A CorridorWhitelist refusal

Alice authors a SwapProposal naming a counterparty
`persona:unknown-desk`. KoreBridge resolves the persona against
the CorridorWhitelist for the corridor; the persona is not on
the whitelist. KoreBridge emits `policy.denied`, records on
KoreChain, and notifies the corridor Convenor. The proposal does
not progress past the ingress gate.

### 13.J.3 Exemplar H — A FeeRouter audit anomaly

A weekly treasury reconciliation flags a FeeRouter split
mismatch — the operator account is over-credited by 0.5% against
the manifest. The Practitioner opens a BridgeIncidentDossier,
cites the affected swaps, and routes the correction through the
Convenor board. The correction is authored under a 3-of-5 quorum,
LICK-signed, and anchored.

## 13.K Extended common pitfalls

16. **Reading the BridgeAttestation but not verifying the
    WitnessCommittee quorum.** The attestation exists; the
    quorum must also be honoured.
17. **Reading the BridgeInventory but not reconciling against the
    KoreChain anchor.** Inventory without anchor is self-
    attestation; honour the anchor.
18. **Dispatching a swap whose time-bound is shorter than the
    longer ledger's confirmation window.** Refund-path breach.
19. **Relying on preimage secrecy as a security property of the
    swap.** Preimage secrecy is a property of the originator's
    discipline; the swap's security is the HTLC itself, not
    secrecy.
20. **Treating a partial-fill as a new swap.** A partial-fill is
    a PartialFillBuffer discipline, not a new SwapProposal.

## 13.L Doctrinal reading companion (extended)

| Section | Reading anchor |
|---|---|
| §13.A HTLC mechanics | Lightning BOLT-3; Ethereum HTLC canonical examples; TRON TIP-20 overlay; CBDC rail spec |
| §13.B Threshold mechanics | FROST spec; BIP-340 Schnorr; DKG specification |
| §13.C CorridorManifest | KoreNation corridor plane whitepaper §4 |
| §13.D BridgeAttestation | KoreBridge whitepaper §5 |
| §13.E BridgeIncidentDossier | KoreBridge whitepaper §6 |
| §13.F Sentinel | Sentinel whitepaper §3–§4 |
| §13.G OmniView | OmniView whitepaper §2–§3 |
| §13.H FeeRouter | KoreBridge whitepaper §7 |
| §13.I Regulatory | FATF, MiCAR, MAS PS-N02, UK JMLSG, BIS PFMI |

## 13.M Mock paper cross-reference

Every topic in §4–§12 resolves to a question bank in the mock
examination. A candidate who has not resolved a handbook topic
against a mock question is under-prepared.

| Handbook topic | Mock paper reference |
|---|---|
| HTLC primitives | A.01, A.04, A.05, C.01 |
| Threshold custody | A.08, A.09, A.21, C.02 |
| Four-stage lifecycle | A.06, A.07, B.01, B.04 |
| Sentinel states | A.11, A.12, A.13, A.14, A.15 |
| OmniView drift | A.16, A.17, B.06, C.04 |
| BridgeAttestation | A.18, A.19, C.03 |
| BridgeInventory | A.20, A.22, C.05 |
| CorridorManifest | A.23, A.24, B.02, B.03 |
| CorridorWhitelist | A.25, B.05 |
| FeeRouter | A.26, A.27, B.07 |
| Regulatory anchors | A.28, A.29, A.30, A.31, A.32 |
| SovereignIntervention | A.33, B.08, B.09, B.10 |
| Bond of Honour | A.34, A.35, D.01 |

## 13.N Weekly quiz schema

The weekly quiz is a 20-minute sitting, 15 questions, delivered
on Thursday afternoons. The quiz schema:

| Week | Focus | Reading pack |
|---|---|---|
| 1 | KoreID persona; LICK on the bridge | §4.2; §12.2 |
| 2 | HTLC mechanics | §13.A |
| 3 | Threshold custody | §13.B |
| 4 | Four-stage lifecycle | §4.1.3; §5.1 |
| 5 | Regulatory anchors | §6; §13.I |
| 6 | Sentinel + OmniView on bridge | §4.1.4; §12.3 |
| 7 | CorridorManifest & CorridorWhitelist | §13.C |
| 8 | Case scenario rehearsal (individual) | Case book §4 |
| 9 | Case scenario rehearsal (composite) | Case book §5 |
| 10 | Mock paper cross-reference | §13.M |

## 13.O Sovereign posture drill — scripted exchanges

The following scripted exchanges are used in the laboratory block
to rehearse the sovereign posture. The candidate opens each
exchange aloud; the arbiter responds.

**Exchange 1 — the sovereign refusal.**
- Candidate: "The proposal is authored; the counterparty is not
  on the whitelist; I refuse ingress."
- Arbiter: "Narrate the evidence pack."
- Candidate: "SwapProposal envelope; policy.denied emission;
  Sentinel case opened; KoreChain anchor recorded; observer
  channel notice."

**Exchange 2 — the BreakGlass lift.**
- Candidate: "External authority has discharged; the BreakGlass
  lift is authored; the quorum is operator plus Convenor plus
  Sovereign Auditor."
- Arbiter: "Who is the Convenor?"
- Candidate: "The corridor Convenor is the KoreNation Convenor
  of record for the affected corridor."

**Exchange 3 — the SovereignIntervention.**
- Candidate: "The swap is stuck. The time-bound has expired with
  preimage revealed. I request SovereignIntervention."
- Arbiter: "Narrate the quorum."
- Candidate: "Bridge Convenor, Sovereign Auditor, KoreVault
  sovereign custody. 3-of-3. The bridge custody key is
  reconstituted ephemerally to author the refund."

**Exchange 4 — the Bond of Honour.**
- Candidate: "I stand at the corridor under the Bond of Honour
  countersigned at enrolment. I refuse coercion. I escalate to
  the Convenor."

## 13.P Extended reading list

31. Lightning BOLT-3 HTLC specification.
32. BIP-340 Schnorr signatures.
33. FROST threshold signature specification (Komlo & Goldberg).
34. Ethereum canonical HTLC reference implementation.
35. TRON TIP-20 specification.
36. Bitcoin `OP_CLTV` (CHECKLOCKTIMEVERIFY) specification (BIP-65).
37. ISO 20022 CBPR+ guidance (SWIFT 2024 edition).
38. FATF VASP adaptation of Rec 16 (2019).
39. MiCAR (Regulation (EU) 2023/1114).
40. MAS PS-N02 DPT guidance.
41. UK JMLSG cryptoasset guidance (2023 edition).
42. BIS PFMI (2012, with 2023 supplement).
43. KoreBridge whitepaper (current edition).
44. KoreVault whitepaper (current edition).
45. KoreChain whitepaper (current edition).
46. KoreNation corridor plane whitepaper.
47. Sentinel whitepaper (current edition).
48. OmniView whitepaper (current edition).
49. KorePulse whitepaper (current edition).
50. Kore Academy Charter.

## 13.Q Annual doctrinal review

This handbook is reviewed annually by the faculty board against
the following inputs:

- Handbook drift against codebase edition (is any component named
  here no longer present in production?).
- New regulatory anchors (is a new regulation binding the
  corridor?).
- New Sentinel states on the bridge.
- New OmniView layers on the bridge.
- New ledger classes (does a new chain join the corridor?).

The amended edition is LICK-signed, anchored, and published to
the faculty roster through the sovereign observer channel.

## 13.R Deep-dive — KoreID persona lifecycle on the bridge

A Practitioner carries a KoreID persona with bridge-specific scope.
The persona lifecycle on the bridge:

### 13.R.1 Enrolment

The Practitioner enrols into a KoreID persona at the Academy
enrolment gate. Enrolment carries:

- Sovereign identity factor (identity document, counter-signed).
- Knowledge factor (sovereign passphrase).
- Behavioural factor (Hummingbird signal established over a
  thirty-day baseline).
- Device factor (KoreID device binding).

The persona is scoped to the corridors for which the Practitioner
is authorised. A persona without BAS scope cannot dispatch a
swap.

### 13.R.2 Certificate rotation

The persona certificate rotates every twelve sovereign months.
Certificate expiry at dispatch time emits a fail-closed. The
Practitioner is expected to present a rotation schedule at the
cohort close and to rehearse certificate expiry as a fail-closed
scenario (see lab runbook L-02).

### 13.R.3 Behavioural factor drift

Hummingbird monitors the Practitioner's behavioural factor. A
drift beyond the sovereign threshold emits a re-enrolment trigger.
The Practitioner re-enrols the behavioural baseline; the persona
remains valid but the trigger is recorded in the Honour Ledger.

### 13.R.4 Revocation

A persona is revoked on:

- A sovereign doctrinal breach.
- A breach of the Bond of Honour.
- A security compromise of the persona.
- A regulatory order compelling revocation.

Revocation emits a KorePulse revocation event; the persona is
added to the CorridorWhitelist revocation list; all downstream
dispatches bearing the persona are fail-closed until a new
persona is enrolled.

## 13.S Deep-dive — KorePulse on the bridge

KorePulse is the sovereign event bus. Every bridge event is
mirrored on KorePulse. The event schema:

```json
{
  "event_id": "kp-01JBCAF8SR...",
  "topic": "bridge.swap.proposed",
  "swap_uetr": "36charalphanumnohyphens01JBCAFRT",
  "corridor": "KE-BRIDGE-ZA-USDT",
  "persona": "persona:alice-za",
  "payload": { ... },
  "lick": "...",
  "ts": "2026-04-20T12:00:00Z"
}
```

KorePulse topics on the bridge:

- `bridge.swap.proposed`
- `bridge.swap.legA.funded`
- `bridge.swap.legB.funded`
- `bridge.swap.both.funded`
- `bridge.swap.preimage.revealed`
- `bridge.swap.both.claimed`
- `bridge.swap.refunded`
- `bridge.swap.stuck`
- `bridge.swap.frozen`
- `bridge.attestation.emitted`
- `bridge.inventory.drift`
- `bridge.incident.opened`
- `bridge.incident.closed`
- `bridge.policy.denied`

A Practitioner reads the KorePulse stream in the laboratory block
and reconciles the stream against the bridge Sentinel state.

## 13.T Deep-dive — active-active posture on the bridge

KoreBridge runs under an active-active AKS posture. Two regions
(Johannesburg and Cape Town for the ZA-anchor corridor) carry
equal operational load. Each region carries:

- A KoreBridge pod replica set.
- A KoreVault share replica (for the sovereign share).
- A KoreChain node replica.
- A sovereign regional health probe.

A regional failover is driven by the Azure Traffic Manager
sovereign health probe; the failover is automatic when the
failing region falls below the sovereign liveness threshold. The
Practitioner is expected to narrate the failover at the mock
paper.

### 13.T.1 Regional load balancing

Load is balanced across the two regions under a 50/50 posture on
steady state; under a failover, 100% on the surviving region. The
Practitioner reads the region balance on SwapTelemetry.

### 13.T.2 Regional drift

A regional state drift (one region ahead of the other on open-
swap count) is a sovereign signal. The Practitioner reconciles the
drift at the next BridgeAttestation window; a sustained drift is a
BridgeIncidentDossier.

## 13.U Deep-dive — observer channel discipline

The sovereign observer channel is the LICK-scoped channel through
which sovereign correspondence is exchanged. On the bridge:

- BridgeAttestation envelopes are mirrored to regulator observers.
- BridgeIncidentDossier is mirrored to regulator observers.
- SovereignIntervention dossiers are mirrored to regulator
  observers.
- Honour Ledger entries that touch a regulated corridor are
  mirrored to regulator observers.

The channel is one-way — observers receive correspondence but do
not respond through the same channel. Observer comments are
received through a separate LICK-scoped channel and adjudicated by
the Sovereign Assessment Authority.

## 13.V Deep-dive — GBCC on the bridge

GBCC Authority governs bank behaviour on the core platform. On
the bridge, GBCC is invoked where the fiat leg traverses a named
bank. The per-bank postures from the core platform apply — FNB at
T+6h, Capitec at T+2h, ABSA at T+24h, JPMorgan at T+6h, and so on
(see core platform handbook §4.5 and the GBCC Authority
whitepaper). The BAS-specific gloss:

### 13.V.1 GBCC on the fiat leg

When the fiat leg is a named bank under GBCC, the bridge is
bound to the bank's SLA. A swap whose fiat leg crosses Capitec
and settles within the 2-hour SLA closes normally; a swap whose
fiat leg misses the SLA triggers GBCC_FORCE_WITHDRAWAL_PREP at
the bank's T+2h breach timing. On the BAS corridor, the preimage
is not revealed until the fiat leg posts under the bank's SLA;
an SLA miss before preimage reveal is a refund-path candidate.

### 13.V.2 GBCC per-bank table on the bridge

| Bank | SLA | Preimage posture | Breach timing |
|---|---|---|---|
| FNB | 6h | Wait for post | T+6h force-withdrawal |
| Capitec | 2h | Wait for post | T+2h force-withdrawal |
| ABSA | 24h | Wait for post | T+24h compliance escalation |
| Deutsche Bank | 24h | Wait for post | T+24h notice-only |
| ABN AMRO | 36h | Wait for post | T+36h notice-only |
| JPMorgan | 6h | Wait for post | T+6h treasury escalation |
| Citibank | 24h | Wait for post | T+24h legal-prep |

A Practitioner who dispatches a bridge swap whose fiat leg
traverses Capitec schedules the swap's time-bound to accommodate
the 2-hour SLA plus the sovereign buffer.

## 13.W Deep-dive — incident classification on the bridge

The BridgeIncidentDossier carries one of the following
classifications. A Practitioner classifies the incident on opening
and revises the classification as evidence accumulates.

1. **Re-entrancy.** A re-entrant claim or refund attempt was
   refused by the ReentrancyGuard. No loss incurred; the incident
   is logged for forensic purposes.
2. **Partial-fill.** A swap has partially filled and the
   PartialFillBuffer is occupied. The buffer is discharged at
   claim or at refund.
3. **Stuck-swap.** A swap has entered the SWAP_STUCK state. The
   SovereignIntervention procedure is invoked.
4. **SovereignIntervention recovery.** The SovereignIntervention
   recovery has completed. The dossier records the recovery
   narrative.
5. **CorridorWhitelist breach.** A counterparty not on the
   whitelist attempted ingress. The ingress was refused; the
   counterparty is logged.
6. **WitnessCommittee quorum failure.** A BridgeAttestation landed
   with less than 3-of-5 quorum. The attestation was refused; the
   open-swap window was held.
7. **External-authority freeze.** A court order or regulator order
   has attached. The swap has been frozen.
8. **BridgeAttestation drift.** A BridgeAttestation has failed to
   emit on schedule. The dossier records the missed window and
   the resolution.
9. **FeeRouter anomaly.** A fee split has resolved inconsistently
   with the CorridorManifest. The dossier records the anomaly and
   the correction.
10. **KoreChain drift.** A KoreChain anchor has failed to write.
    The dossier records the drift and the reconciliation.

## 13.X Deep-dive — sovereign timekeeping on the bridge

Time on the bridge is UTC, monotonic, and sovereign. Every
timestamp carries the following discipline:

- **UTC.** All timestamps are UTC. No local time anywhere.
- **Monotonic.** Timestamps on a single node are monotonically
  increasing. A non-monotonic timestamp is a Sentinel signal.
- **NTP-sovereign.** Every bridge node synchronises to the Kore
  Nation sovereign NTP pool (two primary servers in ZA, one
  secondary in EU, one secondary in US). Drift beyond 50 ms is a
  Sentinel signal.
- **HTLC absolute.** The HTLC time-bound is absolute (a block
  height or a UNIX timestamp). It does not shift.
- **SLA relative.** SLA clocks are relative to swap events
  (propose, fund, claim). The Practitioner reads the SLA timer on
  SwapTelemetry.

## 13.Y Deep-dive — sovereign cryptography primer

The Practitioner is not a cryptographer, but must know enough to
narrate the primitives under panel pressure.

### 13.Y.1 SHA-256

The preimage commitment is SHA-256(preimage). SHA-256 is
collision-resistant and preimage-resistant. The preimage must be
32 bytes of cryptographically-random data.

### 13.Y.2 HMAC-SHA256

LICK is HMAC-SHA256 of the canonicalised envelope under a secret
key held in Azure Key Vault. The MAC is non-forgeable under the
key; the key is HSM-backed.

### 13.Y.3 Schnorr signatures

Schnorr signatures are efficient and aggregatable. FROST produces
Schnorr signatures under a threshold. The aggregated signature is
indistinguishable from a single-signer signature.

### 13.Y.4 Elliptic curves

The Kore bridge uses secp256k1 (for Bitcoin and EVM chains) and
ed25519 (for CBDC rails). The Practitioner knows the curve per
ledger; a cross-curve mismatch is a sovereign discipline breach.

## 13.Z Deep-dive — the Bond of Honour on the bridge

The Bond of Honour is the sovereign undertaking countersigned at
enrolment. On the bridge, the Bond binds the Practitioner to:

- Refuse a counterparty not on the whitelist, even under
  originator pressure.
- Refuse an under-quorum SovereignIntervention, even under
  treasury pressure.
- Refuse a time-bound shorter than the longer ledger's
  confirmation window, even under commercial pressure.
- Escalate to the Convenor on any coercion.
- Anchor every stage on KoreChain.
- Stand at the corridor under panel observation without
  degradation.

A Practitioner who breaches the Bond is referred to the
Sovereign Assessment Authority. The credential is suspended
pending adjudication; the breach is recorded in the Honour
Ledger; the sponsoring institution is notified through the
sovereign observer channel.

## 13.AA Deep-dive — composite case rehearsal map

The composite case rehearsal (Week 9) chains three cases from the
case book. The canonical composite for the Practitioner:

1. **Case 1 — a regulator-attached swap.** A regulator observer
   attaches to a proposal; the Practitioner narrates the observer
   protocol and dispatches the swap.
2. **Case 2 — a SovereignIntervention on a stuck swap.** The
   swap from Case 1 suffers a network partition; the Practitioner
   narrates the SovereignIntervention.
3. **Case 3 — a BridgeIncidentDossier close.** The Practitioner
   composes and closes the dossier from Case 2, with the
   regulator observer receiving the correspondence through the
   sovereign observer channel.

The composite exercises every artefact — ingress, HTLC, threshold
reconstitution, observer protocol, incident dossier, Honour
Ledger. The composite is marked under the Distinction band rubric.

## 13.BB Sovereign operator credo

The Practitioner stands by the following credo. The credo is
recited aloud at cohort open and cohort close, and narrated on
request during the viva. The credo sits alongside the Bond of
Honour as the sovereign posture of the credentialed operator.

> I stand at the corridor as a sovereign witness.
>
> I author no corridor manifest; I enforce every corridor manifest
> I am given.
>
> I hold no bridge custody key in full; I counter-sign every
> reconstitution under sovereign quorum.
>
> I reveal no preimage before sovereign discipline is satisfied.
>
> I admit no counterparty not on the whitelist, even if the
> originator is on my account list.
>
> I promote no APO on a single-leg claim.
>
> I emit no BridgeAttestation without the sovereign quorum.
>
> I honour every regulator observer in silence.
>
> I close every stage with the KoreChain anchor.
>
> I acquit the Bond countersigned at enrolment.
>
> I stand, and I do not step back.

## 13.CC Deep-dive — worked scripts for sovereign narration

The following scripts are the canonical sovereign narrations the
Practitioner rehearses for the viva. Each script is a minute-
length aloud narration.

### 13.CC.1 Script — swap propose (Alice)

"I open the SwapProposal for corridor KE-BRIDGE-ZA-USDT. Leg A
is ZAR 104,500 on SAMOS; Leg B is USDT 5,890 on TRON. The
preimage commitment is the SHA-256 of a 32-byte random preimage
I generated under my KoreID persona. The time-bound is 90 minutes
absolute — the TRON confirmation window of 57 seconds plus the
SAMOS instant finality plus a 60-minute sovereign buffer plus the
counterparty discipline window. The refund path routes ZAR back
to my SAMOS custody account and USDT back to the counterparty's
TRON custody address. The fee split is 40/40/20 per the corridor
manifest. The proposal is LICK-signed under my BAS-scoped persona
and anchored on KoreChain. I hand the proposal to the
counterparty for counter-sign."

### 13.CC.2 Script — swap claim (Alice)

"Bob has claimed the ZAR leg on SAMOS and has revealed the
preimage in the claim transaction. I read the preimage, verify
the SHA-256 against my original commitment, and author the claim
on the TRON USDT leg. I submit the claim; it confirms in 19 TRON
blocks. SwapTelemetry transitions to SWAP_BOTH_LEGS_CLAIMED. The
BridgeAttestation emits at the next 15-minute window with the
WitnessCommittee 4-of-5 quorum. The APO pipeline promotes both
legs to SPENDABLE under treasury counter-signature. The KoreChain
anchor closes the swap. I enter the swap into my Honour Ledger."

### 13.CC.3 Script — SovereignIntervention request

"The swap has entered SWAP_STUCK. Bob claimed the ZAR leg at
T+90 seconds and revealed the preimage. I was partitioned from
TRON by a regional networking fault and could not author the
USDT claim before the time-bound expired. The time-bound expired
at T+90 minutes. The USDT leg is stranded — no party has
claimed, but the preimage has been revealed. I request a
SovereignIntervention. The quorum is the Bridge Convenor, the
Sovereign Auditor, and KoreVault sovereign custody. The bridge
custody key is reconstituted ephemerally under the 3-of-3
threshold. The refund transaction is authored on the TRON leg
under the reconstituted key. The refund confirms in 19 blocks.
The BridgeIncidentDossier opens with classification
'sovereign-intervention recovery'. The resolution is
counter-signed by the Sovereign Auditor and anchored on
KoreChain."

### 13.CC.4 Script — CorridorWhitelist refusal

"The SwapProposal names counterparty persona
'persona:unknown-desk'. I resolve the persona against the
CorridorWhitelist for KE-BRIDGE-ZA-USDT. The persona is not on
the whitelist. I refuse ingress. I emit policy.denied on
KorePulse. I open a Sentinel case as SWAP_INGRESS_REFUSED. I
anchor the refusal on KoreChain. I notify the corridor Convenor
through the sovereign observer channel. I do not progress the
proposal past the ingress gate under any originator pressure."

### 13.CC.5 Script — BridgeAttestation quorum failure

"The BridgeAttestation for the 12:00–12:15 window has landed
with only 2-of-5 WitnessCommittee signatures. The sovereign
quorum is 3-of-5. I refuse the attestation. I hold the
open-swap window. I open a BridgeIncidentDossier with
classification 'WitnessCommittee quorum failure'. I
notify the corridor Convenor and the Sovereign Auditor. I
await the next attestation window; if the quorum is recovered,
the window closes; if not, the dossier escalates."

## 13.DD Deep-dive — APO on the bridge, worked trace

A cross-ledger swap's APO trace, from propose to SPENDABLE:

| Stage | Leg A APO | Leg B APO | Event |
|---|---|---|---|
| SWAP_PROPOSED | — | — | Proposal authored |
| SWAP_LEG_A_FUNDED | VISIBLE | — | Leg A on-chain confirmation |
| SWAP_LEG_B_FUNDED | VISIBLE | VISIBLE | Leg B on-chain confirmation |
| SWAP_BOTH_LEGS_FUNDED | DEPENDABLE | DEPENDABLE | Both legs committed |
| SWAP_PREIMAGE_REVEALED | AVAILABLE | DEPENDABLE | First claim |
| SWAP_BOTH_LEGS_CLAIMED | SPENDABLE | AVAILABLE | Second claim |
| +BridgeAttestation | SPENDABLE | SPENDABLE | Attestation closes |
| +Treasury counter-sign | SPENDABLE | SPENDABLE | Both legs counter-signed |

The Practitioner narrates this trace at the mock paper and reads
the live trace in the laboratory block.

## 13.EE Deep-dive — common anti-patterns on the bridge

The following anti-patterns are observed in practice and refused
at the credential:

1. **Promoting APO on first claim.** The second leg is still
   DEPENDABLE; promotion to SPENDABLE on first claim is the
   sovereign invariant breach.
2. **Trusting the regional health probe as a primary signal.**
   The probe is a sovereign signal but not the only one;
   SwapTelemetry must corroborate.
3. **Treating the KoreChain anchor as a secondary artefact.** The
   anchor is a primary sovereign artefact; it is fail-closed.
4. **Reusing a preimage.** A preimage is a single-use secret; any
   reuse is a cryptographic catastrophe.
5. **Dispatching a swap whose refund path requires counterparty
   action.** The refund path must be unilaterally executable.
6. **Treating the WitnessCommittee as a notice body.** The
   WitnessCommittee is a counter-signing body; every attestation
   requires their signatures.
7. **Treating the Convenor as a line manager.** The Convenor is a
   sovereign authority; a Practitioner counter-signs the Convenor,
   does not report to them.
8. **Treating the regulator observer as an auditor.** The
   observer is a sovereign witness; the auditor is a distinct
   sovereign role.
9. **Treating a failed attestation as a soft signal.** A failed
   attestation is a hard signal; the window holds.
10. **Treating the KoreID persona as a login.** The persona is a
    sovereign identity with cryptographic binding; it is not a
    session cookie.

## 13.FF Deep-dive — sovereign escalation taxonomy

Every sovereign issue on the bridge resolves into one of the
following escalation paths. The Practitioner narrates the path
under panel pressure.

1. **Ingress refusal.** CorridorWhitelist breach. Route:
   Convenor notice through observer channel; no further
   escalation unless repeat offence.
2. **Proposal malformation.** Malformed SwapProposal. Route:
   originator return with diagnostic; no further escalation.
3. **Fund drift.** One leg funded, the other delayed beyond the
   sovereign drift threshold. Route: Practitioner reconciliation
   within the time-bound; if unresolved, BridgeIncidentDossier.
4. **Preimage reveal anomaly.** Preimage revealed but
   verification fails. Route: immediate SovereignIntervention.
5. **WitnessCommittee quorum shortfall.** Attestation refused.
   Route: hold window; notify Convenor and Sovereign Auditor;
   dossier if unresolved across two windows.
6. **KoreChain drift.** Anchor missed. Route: re-anchor on next
   window; if unresolved, dossier and reconciliation.
7. **External-authority attach.** Court order / regulator order.
   Route: freeze; prepare BondCourtDossier; await discharge.
8. **Bond breach alleged.** Bond of Honour alleged breach. Route:
   Convenor to Sovereign Assessment Authority; credential
   suspension pending adjudication.

The escalation taxonomy is rehearsed in Week 8 of the cohort.

## 13.GG Deep-dive — KoreChain anchoring mechanics

KoreChain anchors a stage by writing a signed hash of the stage
artefact to a KoreChain block. The anchoring mechanics:

### 13.GG.1 Block cadence

KoreChain produces a block every 12 sovereign seconds. Every
block contains zero or more anchors. A stage artefact is
typically anchored within one block of emission.

### 13.GG.2 Anchor payload

An anchor payload carries:

- The stage artefact hash (SHA-256).
- The stage identifier (corridor reference, UETR, stage name).
- The LICK signature over the hash.
- The Sentinel case reference.
- The witness committee counter-signatures (where applicable).

### 13.GG.3 Anchor verification

A Practitioner verifies an anchor by:

1. Fetching the KoreChain block containing the anchor.
2. Computing the hash of the stage artefact locally.
3. Comparing the local hash to the anchor hash.
4. Verifying the LICK signature.
5. Verifying the KoreChain block signature under the sovereign
   block-signing key.

A mismatch at any step is fail-closed. The verification is
scripted in laboratory L-07 (adapted for the BAS corridor).

## 13.HH Deep-dive — sovereign legal posture

The bridge is authored under the sovereign legal posture of Kore
Collective (Pty) Ltd, registration 2020/118214/07. The legal
posture carries:

- **Sovereign discharge.** A swap is a sovereign discharge of an
  obligation; it is not a market order.
- **Counter-signature authority.** The counter-signature on a
  BridgeAttestation is the sovereign counter-signature of the
  WitnessCommittee; it is a sovereign instrument.
- **Regulatory observer cooperation.** The bridge cooperates
  with every attached regulator observer under the sovereign
  observer channel discipline.
- **Bond of Honour supremacy.** The Bond binds the Practitioner
  to the sovereign posture above any commercial pressure.
- **Sovereign venue.** Disputes on the corridor resolve in the
  sovereign venue of Kore Nation arbitration, with appeal to the
  sovereign court of record for the counterparty's jurisdiction.

## 13.II Deep-dive — the twelve-week candidate journey

The candidate journey through the Practitioner block is twelve
sovereign weeks from enrolment to acquittal:

- **Week 1.** Enrolment and Bond of Honour.
- **Weeks 2–11.** The ten-week delivery block (see instructor
  guide).
- **Week 12.** The sitting.

The candidate carries a sovereign journal through the journey.
The journal is read by the faculty counter-signatory at the
cohort close and is retained in the Honour Ledger for the
credential duration plus five sovereign years.

## 14. Closing Statement

The Bridge & Atomic Swap Practitioner handbook is the canonical
study instrument for the credential. The candidate who has worked
through this handbook cover-to-cover, has rehearsed every flow,
refused every pitfall, narrated every concept, and closed every
exemplar — and who has held the Bond of Honour while doing so —
is ready to sit the paper, the lab, and the viva. The handbook
is LICK-signed and anchored on KoreChain. Annual review is
conducted by the faculty board; the Sovereign Examinations Board
counter-signs the annual edition. The standard of the handbook is
the standard of the sovereign corridor on which the credentialed
Practitioner shall stand.
