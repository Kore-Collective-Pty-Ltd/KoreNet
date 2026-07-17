# KoreChain-DLT — Bridge & Atomic Swap — Associate (KN-A-DLT-BAS) — Syllabus

## 1. Abstract

This syllabus defines the sovereign institutional course of study
for the KoreChain-DLT Bridge & Atomic Swap Associate credential
(`KN-CM-DLT-BAS-A-001`, candidate notation `KN-A-DLT-BAS`). The
credential certifies that its holder possesses doctrinal grounding
and applied literacy in the Kore Nation's cross-ledger atomic swap
infrastructure, the KoreBridge custody plane, the KoreVault
compartment model as it applies to bridge inventory, the KoreChain
anchoring of bridge attestations, and the Kore Nation corridor
plane as it governs which counterparties, asset classes, and
time-locks a given swap corridor admits.

The credential is the first formal entry point into the
KoreChain-DLT Bridge & Atomic Swap track of the Kore Academy
ladder and is the prerequisite for the Bridge & Atomic Swap
Practitioner programme. It is authored from the production
codebase and sovereign operating doctrine of the Kore Nation, and
holders are trusted to operate, observe, and defend a bridge
corridor under supervision. Holders of this credential are
expected to understand the atomic swap lifecycle — proposal,
funding, claim, refund — and to recognise the sovereign
discipline that governs each phase: threshold-signed custody
keys, hashed time-locked contracts, witness-committee evidence,
reentrancy defence, and the SovereignIntervention primitive
which is the quorum-gated rescue path for stuck swaps.

This syllabus is the authoritative contract between candidate,
Academy, and Board of Examiners. It defines the learning
outcomes, the topic canon, the assessment architecture, the
evidence envelope, and the re-attestation cadence. Every element
is anchored to the real production codebase (KoreBridge,
KoreVault, KoreChain, the KoreNation corridor plane) and to real
regulatory standards (ISO 20022 tokenisation messaging,
FATF Recommendation 16 Travel Rule for VASPs, MiCAR,
MAS PS-N02 DPT, and the UK JMLSG cryptoasset guidance).

## 2. Sovereign Pillars

The credential is defended on the following sovereign pillars.
Each pillar is restated in the handbook and tested across the
assessment architecture.

1. **HTLC construction and sovereign time-bounds.** Every atomic
   swap is an HTLC (Hashed Time-Locked Contract) with a hash
   preimage known only to the sovereign claimant and a
   sovereign time-bound enforced by the bridge.
2. **Threshold-signed custody.** Bridge custody keys
   (`BridgeCustodyKey`) are threshold-signed; no single persona
   may move bridge inventory.
3. **Atomic swap lifecycle.** Every swap traverses
   proposal, funding, claim, refund — with deterministic state
   transitions and sovereign evidence at each step.
4. **Bridge observability.** Inventory, flow, drift, and
   attestations are continuously observable and anchored on
   KoreChain.
5. **Defence against reentrancy and partial-swap exploits.** The
   `ReentrancyGuard` invariant and the `PartialFillBuffer`
   discipline close the classic bridge exploits.
6. **Sovereign recovery.** Stuck swaps are rescued through the
   `SovereignIntervention` primitive under quorum control.
7. **Bond of Honour.** Every bridge operator acts under the
   Bond of Honour.

## 3. Credential Identification

| Field | Value |
|-------|-------|
| Credential reference | `KN-CM-DLT-BAS-A-001` |
| Candidate notation | `KN-A-DLT-BAS` |
| Programme | KoreChain-DLT |
| Track | Bridge & Atomic Swap (code `BAS`) |
| Level | Associate |
| Granting body | Kore Academy (Board of Examiners, DLT chamber) |
| Contact hours | 90 |
| Self-study hours | 120 |
| Duration | 6 weeks (standard) or 12 weeks (extended evening) |
| Assessment window | Semi-annual: Q2 and Q4 cohorts |
| Re-attestation cadence | Every 24 months |
| Bloom ceiling | Understand / Apply |
| Written weighting | 60% |
| Lab weighting | 30% |
| Viva weighting | 10% |
| Pass threshold | 60% aggregate |
| Distinction threshold | 80% aggregate |

## 4. Positioning & Prerequisites

### 4.1 Positioning in the ladder

The Associate is the entry tier of the KoreChain-DLT Bridge &
Atomic Swap track. The ladder progresses:

- Associate (this credential)
- Practitioner
- Engineer
- Architect
- Sovereign Auditor

Associate holders are trusted to operate a bridge corridor under
supervision; they do not unilaterally sign custody moves,
approve `SovereignIntervention`, or ratify `CorridorWhitelist`
changes. Those acts are reserved to Practitioner and higher
tiers.

### 4.2 Prerequisites

- KoreID enrolment at `CitizenOnly` tier or higher.
- Numeracy and written English at institutional tertiary level.
- A basic literacy in distributed-ledger concepts: transactions,
  blocks, signatures, cryptographic hashes. The candidate is
  expected to know what a SHA-256 hash is, what a digital
  signature is, and what a chain of blocks is. The Academy does
  not teach these fundamentals; candidates who lack them are
  directed to the Academy's pre-Associate bridging module.
- A reading familiarity with the Kore Nation sovereign
  operating doctrine (Kore Nation constitutional whitepaper,
  Bond of Honour affirmation).

### 4.3 Role family cross-walks

The credential is recognised across the following sovereign role
families:

| Role family | Recognition |
|-------------|-------------|
| Bridge operator (Associate) | Direct entitlement |
| Reliability chamber observer | Adjunct recognition |
| Sovereign compliance officer | Adjunct recognition |
| Treasury operator (Associate) | Cross-walk recognition |
| External VASP liaison | Adjunct recognition |

## 5. Learning Outcomes

On successful completion of the credential the holder:

| ID | Bloom | Outcome |
|----|-------|---------|
| LO-BAS-A-01 | Understand | Explains the four phases of the atomic swap lifecycle and cites the named subsystem responsible for each. |
| LO-BAS-A-02 | Understand | Explains HTLC construction, including hash preimage, hash lock, and time-lock. |
| LO-BAS-A-03 | Understand | Defines threshold signature custody as applied to `BridgeCustodyKey`. |
| LO-BAS-A-04 | Understand | Explains the role of the `WitnessCommittee` in sovereign swap validation. |
| LO-BAS-A-05 | Apply | Reads a `SwapProposal` envelope and identifies both legs, expiry, and corridor. |
| LO-BAS-A-06 | Apply | Observes a swap on a sandbox corridor and narrates the transition through proposal → funding → claim. |
| LO-BAS-A-07 | Understand | Defines the `ClaimProofWindow` and explains its doctrinal purpose. |
| LO-BAS-A-08 | Apply | Identifies a reentrancy attack pattern in a given swap trace and cites the `ReentrancyGuard` defence. |
| LO-BAS-A-09 | Understand | Describes the `PartialFillBuffer` discipline and its doctrinal rationale. |
| LO-BAS-A-10 | Understand | Describes the `FeeRouter` and its partition of fees across Kore Nation, corridor, and operator accounts. |
| LO-BAS-A-11 | Understand | Defines `BridgeAttestation`, its cadence, and its anchoring to KoreChain. |
| LO-BAS-A-12 | Understand | Defines `CorridorWhitelist` and explains the sovereign posture of corridor governance. |
| LO-BAS-A-13 | Apply | Identifies a `SwapRefundPath` scenario and narrates the sovereign refund sequence. |
| LO-BAS-A-14 | Understand | Defines `SovereignIntervention` and states the quorum and witness requirements for invocation. |
| LO-BAS-A-15 | Apply | Authors a `BridgeIncidentDossier` given a stylised bridge incident. |
| LO-BAS-A-16 | Understand | Cites the regulatory anchors (ISO 20022 tokenisation, FATF Rec 16 for VASPs, MiCAR, MAS PS-N02, UK JMLSG) and explains the sovereign interpretation of each. |
| LO-BAS-A-17 | Apply | Deposits a complete evidence package for a sandbox swap. |

Mandatory outcomes (failure on any fails the credential):
LO-BAS-A-01, LO-BAS-A-02, LO-BAS-A-03, LO-BAS-A-05, LO-BAS-A-08,
LO-BAS-A-16.

## 6. Topic Canon

The topic canon defines the 11 topics taught in the Associate
programme. Each topic lists sub-topics, each sub-topic names
concrete modules, classes, enums, or workflows.

### 6.1 T-01 — Atomic swap lifecycle

- Proposal — `SwapProposalService` in KoreBridge; `SwapProposal`
  record; corridor resolution.
- Funding — `BridgeFunder`; `BridgeCustodyKey` threshold
  signature; deposit confirmation.
- Claim — `ClaimWitness`; preimage reveal; `ClaimProofWindow`.
- Refund — `RefundConductor`; expiry; `SwapRefundPath`.
- State machine — `SwapState` enum (`PROPOSED, FUNDED, CLAIMED,
  REFUNDED, CANCELLED, STUCK`).

### 6.2 T-02 — HTLC construction

- Hash primitive — SHA-256 preimage and digest.
- Time-lock — sovereign corridor expiry; block-height lock on
  counterparty chain.
- Dual leg construction — leg A on the originating ledger,
  leg B on the beneficiary ledger.
- Sovereign time-bound — expiry window enforced by
  `HtlcTimekeeper`.

### 6.3 T-03 — Threshold-signed custody

- `BridgeCustodyKey` record.
- Shamir secret sharing or threshold BLS (platform
  configuration).
- Threshold parameters — default 3-of-5 custodians.
- Key rotation — `BridgeKeyRotator`.
- HSM binding — Azure Key Vault HSM key family under the
  `KeyFamilyRegistry` discipline (shared with core platform).

### 6.4 T-04 — Witness committee

- `WitnessCommittee` membership.
- Observer role; evidence attestation.
- Dual-chain attestation via KoreChain.
- Witness rotation and quorum.

### 6.5 T-05 — Bridge inventory and observability

- `BridgeInventory` ledger.
- `SwapTelemetry` stream.
- Inventory per asset class, per corridor.
- Drift detection — integration with Omnivision UV.
- Observability dashboard.

### 6.6 T-06 — Reentrancy and partial-fill defence

- Reentrancy attack pattern.
- `ReentrancyGuard` invariant.
- Partial-swap exploit pattern.
- `PartialFillBuffer` discipline.
- Test cases in the Academy sandbox.

### 6.7 T-07 — Fee routing

- `FeeRouter` subsystem.
- Fee partition: Kore Nation, corridor, operator.
- Fee ledger entries.
- Audit of fee flows.

### 6.8 T-08 — Bridge attestation and KoreChain anchor

- `BridgeAttestation` record.
- Attestation cadence (default every 15 minutes).
- KoreChain anchor; evidence broker signing.
- Verification against counter-ledger.

### 6.9 T-09 — Corridor governance

- `CorridorWhitelist` record.
- Sovereign admission of counterparties.
- Ratification by the Corridor Chamber.
- Entry and exit procedures.

### 6.10 T-10 — Sovereign intervention

- `SovereignIntervention` primitive.
- Quorum of the Board of Reliability.
- Witness-committee countersignature.
- Incident dossier authoring.
- Post-intervention review.

### 6.11 T-11 — Regulatory doctrine

- ISO 20022 tokenisation messaging.
- FATF Recommendation 16 Travel Rule for VASPs.
- MiCAR — CASP requirements for crypto-asset services.
- MAS PS-N02 DPT and DPT-gateway rules.
- UK JMLSG cryptoasset onboarding guidance.

## 7. Assessment Architecture

### 7.1 Weighting

| Component | Weight |
|-----------|-------:|
| Written examination | 60% |
| Laboratory | 30% |
| Viva | 10% |

### 7.2 Thresholds

- Pass: 60% aggregate.
- Distinction: 80% aggregate.
- Section gate: Section B of the written examination must be at
  50% or higher regardless of aggregate.
- Mandatory outcomes: LO-BAS-A-01, 02, 03, 05, 08, 16 must each
  be demonstrated at a passable standard across the
  instruments.

### 7.3 Written examination

Four-section sitting (A, B, C, D) of 180 minutes. See
`04-mock-exam.md` for detail. Section A short-answer, Section
B scenario, Section C artefact inspection, Section D doctrinal
essay.

### 7.4 Laboratory

Ten numbered exercises on a sandbox bridge corridor. See
`03-lab-runbook.md`. Gate exercises: L-02, L-05, L-07, L-10.

### 7.5 Viva

45-minute panel defence on the cases in `05-case-scenarios.md`.
See the instructor guide for rubric calibration.

## 8. Evidence Envelope

The candidate deposits the following artefacts into the
Academy evidence envelope:

1. Admission envelope (signed, canonical body).
2. Sandbox swap traces for L-01 through L-10.
3. Annotated `SwapProposal` and HTLC bodies.
4. `BridgeInventory` snapshots pre-swap and post-swap.
5. `BridgeAttestation` record references.
6. Sentinel case files opened during the lab.
7. Witness committee attestations collected.
8. Fee ledger entries.
9. Evidence package seal certificate.
10. Viva audio recording.

All artefacts are LICK-signed, anchored to the sandbox
KoreChain, and retained for seven years.

## 9. Re-attestation Cadence

- Re-attestation: every 24 months.
- Triggers for earlier re-attestation:
  - A material change in the KoreBridge codebase affecting the
    swap lifecycle or custody model.
  - A material regulatory change (MiCAR amendment, FATF
    reformulation, new MAS rule).
  - A Bond of Honour breach (automatic re-attestation).
- Honour breach path: revocation is pronounced by the Bond
  Court; re-admission requires a fresh sitting of the full
  credential.

## 10. References

1. `docs/whitepapers/korebridge.md` — KoreBridge whitepaper.
2. `docs/whitepapers/korevault.md` — KoreVault whitepaper.
3. `docs/whitepapers/korechain.md` — KoreChain whitepaper.
4. `docs/whitepapers/korenation.md` — Kore Nation constitutional
   whitepaper (corridor plane).
5. `docs/whitepapers/sentinel.md` — Sentinel whitepaper.
6. `docs/whitepapers/lick.md` — LICK whitepaper (shared with
   core platform).
7. `Sentinel.Module/Enums/SentinelEnums.cs` — TransactionState
   enum.
8. `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` —
   SentinelState enum.
9. ISO 20022 tokenisation messaging usage guideline.
10. FATF Recommendation 16 (VASPs, Travel Rule).
11. MiCAR (Markets in Crypto-Assets Regulation), EU.
12. MAS PS-N02 — Digital Payment Token rules.
13. UK JMLSG cryptoasset guidance.
14. RFC 2104 — HMAC.
15. RFC 4122 — UUID.
16. BIS Committee on Payments and Market Infrastructures,
    `Cross-border payments and DLT interoperability`.
17. FSB report, `Regulation, Supervision and Oversight of
    Crypto-Asset Activities and Markets`.
18. Kore Nation Bond of Honour.
19. Honour Ledger sovereign operating doctrine.
20. Sandbox corridor manifest bundle
    (`corridor:sandbox:ka-dlt-bas-a`).

## 11. Closing Statement

This syllabus is the sovereign contract of the Bridge & Atomic
Swap Associate credential. It is written under the premise
that a bridge operator, even at the Associate tier, handles a
sovereign instrument of consequence: cross-ledger inventory,
sovereign counterparty reputations, and the integrity of the
Kore Nation's atomic swap posture. The credential is a
sovereign promise: that the holder understands the swap
lifecycle, the custody model, the regulatory regime, and the
sovereign discipline of the Kore Nation bridge.

The candidate who sits this credential affirms the Bond of
Honour. The Academy that grants it affirms the sovereign
standard. The Board of Examiners who ratifies it observes the
sovereign memory. Together these form the sovereign
instrument that is the KN-A-DLT-BAS credential.

## 12. Appendix A — Extended learning-outcome narratives

Each learning outcome below carries an extended narrative
describing what the candidate must be able to demonstrate in
practice. Faculty reference the narrative when marking.

### 12.1 LO-BAS-A-01 narrative

The candidate, given a stylised swap flow diagram, names the
four phases — proposal, funding, claim, refund — in order,
identifies the named subsystem responsible (`SwapProposalService`,
`BridgeFunder`, `ClaimWitness`, `RefundConductor`), and states
the canonical transition events recorded on the `SwapState`
enum.

### 12.2 LO-BAS-A-02 narrative

The candidate, presented with a redacted HTLC body, identifies
the hash lock (SHA-256 digest of the preimage), the time-lock
(sovereign expiry window), and the dual-leg construction
(leg A on originating ledger, leg B on beneficiary ledger). The
candidate explains that the preimage is secret to the sovereign
claimant until the claim phase and is revealed at claim.

### 12.3 LO-BAS-A-03 narrative

The candidate defines threshold signature custody as the
discipline that no single custodian may move bridge inventory;
signatures from a quorum (default 3-of-5) are required. The
candidate names the Azure Key Vault HSM binding and the
`KeyFamilyRegistry` discipline shared with core platform.

### 12.4 LO-BAS-A-04 narrative

The candidate names `WitnessCommittee` as the sovereign
validators of swap evidence, explains that witnesses attest to
dual-chain events, and identifies the rotation and quorum
parameters.

### 12.5 LO-BAS-A-05 narrative

The candidate reads a `SwapProposal` envelope, identifies the
legs (`leg_a`, `leg_b`), the expiry, and the corridor reference.
The candidate notes the LICK signature over the canonical body
and recognises the UETR (if applicable) and the sovereign
operator persona.

### 12.6 LO-BAS-A-06 narrative

The candidate observes a swap on the sandbox corridor from
proposal to claim. The candidate narrates the transition
through `SwapState.PROPOSED`, `FUNDED`, and `CLAIMED`,
identifying the evidence artefacts at each phase.

### 12.7 LO-BAS-A-07 narrative

The candidate defines `ClaimProofWindow` as the sovereign
window within which claim proofs must be presented. The
candidate explains that a claim outside the window is rejected;
the swap proceeds to refund by expiry.

### 12.8 LO-BAS-A-08 narrative

The candidate identifies a reentrancy attack pattern in a
stylised swap trace: a counterparty attempts to invoke a claim
during a claim state transition. The candidate names
`ReentrancyGuard` as the defending invariant and explains the
state-lock discipline.

### 12.9 LO-BAS-A-09 narrative

The candidate describes `PartialFillBuffer` as the transient
buffer holding partially-filled swaps. The candidate explains
the doctrinal rationale: partial fills are absorbed into a
buffer, not applied to inventory, until the full swap
completes.

### 12.10 LO-BAS-A-10 narrative

The candidate describes `FeeRouter` as the subsystem that
partitions fees across Kore Nation, corridor, and operator
accounts. The candidate identifies the fee partition as
configurable by the corridor manifest.

### 12.11 LO-BAS-A-11 narrative

The candidate defines `BridgeAttestation` as the periodic
cryptographic attestation of bridge state (inventory, flow,
drift). The candidate states the default cadence (every 15
minutes) and names the KoreChain anchor.

### 12.12 LO-BAS-A-12 narrative

The candidate defines `CorridorWhitelist` as the whitelist of
permitted bridge corridors per counterparty. The candidate
explains the sovereign admission and revocation procedure.

### 12.13 LO-BAS-A-13 narrative

The candidate identifies a refund scenario (counterparty
failure, expiry reached) and narrates the refund sequence:
`RefundConductor` invokes the refund leg, inventory is
returned, the swap moves to `SwapState.REFUNDED`.

### 12.14 LO-BAS-A-14 narrative

The candidate defines `SovereignIntervention` as the
quorum-gated primitive rescuing stuck swaps. The candidate
states the quorum (3-of-5 Board of Reliability) and the
witness-committee countersignature.

### 12.15 LO-BAS-A-15 narrative

The candidate authors a `BridgeIncidentDossier` given a stylised
incident. The dossier carries: incident ID, swap reference,
phase of failure, evidence collected, witness testimony,
sovereign decision, and anchor.

### 12.16 LO-BAS-A-16 narrative

The candidate cites the five regulatory anchors listed in §10
and explains the sovereign interpretation:

- ISO 20022 tokenisation — messaging for asset-tokenisation
  swaps.
- FATF Rec 16 — Travel Rule for VASP-to-VASP transfers.
- MiCAR — CASP requirements for crypto-asset services.
- MAS PS-N02 — DPT and DPT-gateway rules.
- UK JMLSG — cryptoasset onboarding guidance.

### 12.17 LO-BAS-A-17 narrative

The candidate deposits a complete evidence package for a
sandbox swap: admission envelope, proposal, funding evidence,
claim evidence, refund path (if applicable), witness
attestations, fee entries, attestation anchors.

## 13. Appendix B — Topic-to-outcome matrix

| Topic | Outcomes |
|-------|----------|
| T-01 Atomic swap lifecycle | LO-BAS-A-01, 05, 06, 13 |
| T-02 HTLC construction | LO-BAS-A-02 |
| T-03 Threshold-signed custody | LO-BAS-A-03 |
| T-04 Witness committee | LO-BAS-A-04 |
| T-05 Inventory and observability | LO-BAS-A-11, 12 |
| T-06 Reentrancy and partial-fill | LO-BAS-A-08, 09 |
| T-07 Fee routing | LO-BAS-A-10 |
| T-08 Bridge attestation | LO-BAS-A-11 |
| T-09 Corridor governance | LO-BAS-A-12 |
| T-10 Sovereign intervention | LO-BAS-A-14, 15 |
| T-11 Regulatory doctrine | LO-BAS-A-16 |

## 14. Appendix C — Reading plan

A six-week reading plan for the candidate:

| Week | Reading |
|------|---------|
| 1 | Handbook §3, §4.1 (KoreBridge); whitepaper KoreBridge |
| 2 | Handbook §4.1 deep-dive; §4.2 (KoreVault bridge compartments) |
| 3 | Handbook §4.3 (KoreChain anchoring); §4.4 (corridor plane) |
| 4 | Handbook §5 (cross-module flows); §6 (regulatory anchors) |
| 5 | Handbook §7 (concept catalogue); §8 (worked exemplars) |
| 6 | Handbook §9 (pitfalls); §10 (exam prep map); revision |

## 15. Appendix D — Glossary quick card

- **HTLC** — Hashed time-locked contract.
- **SwapProposal** — Originator proposal with both legs.
- **BridgeCustodyKey** — Threshold-signed custody key.
- **ClaimProofWindow** — Window within which claim proofs are
  valid.
- **ReentrancyGuard** — State-lock discipline.
- **SovereignIntervention** — Quorum-gated rescue primitive.
- **BridgeInventory** — Live per-asset-class inventory ledger.
- **SwapTelemetry** — Health-metric telemetry stream.
- **PartialFillBuffer** — Transient partial-fill buffer.
- **FeeRouter** — Fee partition subsystem.
- **BridgeAttestation** — Periodic cryptographic attestation.
- **CorridorWhitelist** — Whitelist of permitted corridors.
- **SwapRefundPath** — Refund sequence.
- **WitnessCommittee** — Sovereign validators.
- **BridgeIncidentDossier** — Canonical incident dossier.
