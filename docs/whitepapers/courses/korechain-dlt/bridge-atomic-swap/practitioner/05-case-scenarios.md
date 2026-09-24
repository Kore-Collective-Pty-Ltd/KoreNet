# KoreChain-DLT — Bridge & Atomic Swap — Practitioner (KN-P-DLT-BAS)
# Case Scenarios — KN-CM-DLT-BAS-P-001-CS

## 1. Abstract

This case-scenarios book is the sovereign rehearsal register for
the viva component of the Bridge & Atomic Swap Practitioner
credential (`KN-P-DLT-BAS`). It carries ten narrative cases drawn
from the production corridor plane of the Kore Nation. Each case
exercises the candidate's sovereign posture across ingress,
custody, attestation, observability, and incident doctrine. Each
case is sat before a panel of three — Lead Faculty, Sovereign
Auditor proxy, Case Master — and marked under the four-axis
rubric of the mock examination. The viva is 15% of the credential
and is the sovereign audition for the Practitioner rung.

The cases are authored from real swap histories, with identifying
metadata redacted and counterparties generalised. No case is
illustrative; every case is the real sovereign trace of a swap
that has sat on the corridor.

## 2. Sovereign Pillars Reminder

The candidate narrates every case under the eight sovereign
pillars:

1. Fail-closed discipline at ingress.
2. APO cross-ledger invariant.
3. HTLC sovereignty (time-bounds, unilateral refunds).
4. Threshold custody (3-of-3 FROST).
5. Witness quorum (3-of-5 WitnessCommittee).
6. Observer silence and observer cooperation.
7. Anchor discipline (triple-anchor).
8. Bond of Honour.

## 3. Case Defence Format

Every case is defended in the following format:

1. **Narration (3 minutes).** The candidate narrates the case
   aloud, from ingress to close, calling out every sovereign
   posture taken.
2. **Panel questioning (7 minutes).** The panel questions the
   candidate on sovereign concerns, alternative postures, and
   incident classifications.
3. **Reading-list cross-reference (2 minutes).** The candidate
   cites the handbook and lab runbook sections that bear on the
   case.
4. **Counter-sign (1 minute).** The panel counter-signs the
   candidate's narration on the Honour Ledger.

Total: 13 minutes per case. Ten cases sat across two half-days
of the viva week (Week 9 of the cohort).

## 4. Cases

### 4.1 DLT-BAS-CASE-01 — The happy-path corridor

**Setting.** Corridor `KE-BRIDGE-ZA-USDT`. Originator is a ZA
asset manager moving ZAR 2,450,000 into USDT 134,000 via a
sovereign counterparty desk. Time-bound 90 minutes.

**Trace.** Ingress clean. SwapProposal LICK-signed. Both HTLCs
authored (SAMOS Bitcoin-class script; TRON TRC-20 contract).
Both legs funded within 9 minutes. Counterparty claims SAMOS leg
at T+14 minutes; preimage revealed. Candidate claims TRON leg at
T+15 minutes. Both legs claimed. BridgeAttestation at T+15min
window with 5-of-5 WitnessCommittee quorum. APO promotes to
SPENDABLE on both sides. KoreChain anchor. Honour Ledger.

**Panel sovereign concerns.** None observed.

**Candidate rubric expectations.** The candidate narrates the
time-bound selection (TRON's 57-second confirmation + 60-minute
sovereign buffer + discipline window), the HTLC shapes per
ledger, the preimage reveal discipline, and the APO cross-ledger
invariant (SPENDABLE requires both legs).

**Reading anchors.** Handbook §5.1 (happy-path). Lab runbook
L-01. Handbook §13.A (HTLC mechanics).

### 4.2 DLT-BAS-CASE-02 — The refund-path corridor

**Setting.** Corridor `KE-BRIDGE-ZA-USDT`. Originator is a US
asset manager moving USDT 95,000 into ZAR 1,725,000. Time-bound
90 minutes.

**Trace.** Ingress clean. Both legs fund within 8 minutes.
Counterparty does not claim within the time-bound (counterparty
operations desk had a shift-change incident at the key
narrative window). At T+90 minutes, the time-bound expires. The
refund path opens on both legs. The candidate refunds the USDT
leg back to the originator's TRON custody; the counterparty
refunds the ZAR leg back to the counterparty's SAMOS custody.
BridgeAttestation (refund variant) at the next window with 4-
of-5 WitnessCommittee quorum. KoreChain anchor. Honour Ledger.

**Panel sovereign concerns.** The panel asks whether the
candidate ought to have extended the time-bound on the
counterparty's behalf. The candidate refuses — the time-bound
is sovereign and deterministic; extending would be a
counterparty-favour not available at the sovereign corridor. The
refund path is the sovereign outcome.

**Candidate rubric expectations.** The candidate narrates the
sovereign determinism of the time-bound, the unilateral
executability of the refund path, and the absence of
counterparty communication inside the time-bound window.

**Reading anchors.** Handbook §5.2 (refund). Lab runbook L-05.
Handbook §13.CC (sovereign narration scripts).

### 4.3 DLT-BAS-CASE-03 — The sovereign-intervention rescue

**Setting.** Corridor `KE-BRIDGE-EUR-USDT`. Originator is a DE
bank moving EUR 500,000 into USDT 540,000. Time-bound 120
minutes.

**Trace.** Ingress clean. Both legs fund within 15 minutes. The
counterparty claims the EUR leg at T+22 minutes; preimage
revealed. The candidate attempts to claim the USDT leg on TRON
mainnet; the candidate's TRON node partitions at T+24 minutes
and remains unreachable for 2 hours. Sentinel transitions to
`SWAP_STUCK` at T+120 minutes. The candidate requests a
SovereignIntervention.

The quorum assembles: Bridge Convenor, Sovereign Auditor,
KoreVault sovereign custody. The bridge custody key is
reconstituted under the 3-of-3 FROST threshold; a claim (the
candidate authorised to claim on the candidate's behalf) is
authored on TRON under the reconstituted signing. The claim
confirms in 19 TRON blocks. Sentinel transitions to
`SWAP_BOTH_LEGS_CLAIMED` under the SovereignIntervention
variant.

A BridgeIncidentDossier opens with classification `sovereign-
intervention recovery`; the resolution is counter-signed by the
Sovereign Auditor; anchored on KoreChain. The candidate's TRON
node is restored; post-incident reconciliation confirms the
custody inventory is consistent.

**Panel sovereign concerns.** The panel asks whether the
SovereignIntervention should have been requested earlier
(before `SWAP_STUCK`). The candidate defends — the sovereign
intervention is not a shortcut; it is a recovery primitive
invoked after the time-bound has deterministically expired. A
premature intervention would be a breach of the sovereign
discipline.

**Candidate rubric expectations.** The candidate narrates the
SovereignIntervention quorum, the FROST reconstitution
discipline, the sovereign auditor counter-sign, the
BridgeIncidentDossier classification, and the sovereign post-
incident reconciliation.

**Reading anchors.** Handbook §5.3 (SovereignIntervention).
Lab runbook L-06. Handbook §13.B (threshold mechanics).

### 4.4 DLT-BAS-CASE-04 — The whitelist refusal

**Setting.** Corridor `KE-BRIDGE-ZA-USDT`. Counterparty is
`persona:unknown-desk-sg` — a SG counterparty not on the
corridor's whitelist.

**Trace.** The candidate receives a SwapProposal from the
originator with the unknown SG counterparty named. The candidate
resolves the persona against the CorridorWhitelist; the persona
is absent. The candidate refuses ingress with
`bridge.policy.denied`; emits on KorePulse; opens a Sentinel
case as `SWAP_INGRESS_REFUSED`; anchors the refusal on
KoreChain; composes the observer-channel notice to the corridor
Convenor.

The originator appeals; the appeal is routed to the corridor
Convenor board; the board approves the whitelist amendment
under a 3-of-5 quorum; the amendment is authored on the
CorridorManifest with LICK signature and KoreChain anchor. The
candidate re-ingress is now clean; a fresh SwapProposal is
authored.

**Panel sovereign concerns.** The panel asks how the candidate
balances the originator's commercial pressure against the
sovereign refusal. The candidate narrates that the Bond of
Honour compels refusal; the sovereign pathway to resolve the
matter is the Convenor board, not a counterparty accommodation.

**Candidate rubric expectations.** The candidate narrates the
refusal discipline, the Convenor board routing, the manifest
amendment quorum, and the anchor discipline.

**Reading anchors.** Handbook §5.5 (policy.denied). Lab runbook
L-04. Handbook §13.CC.4 (CorridorWhitelist refusal script).

### 4.5 DLT-BAS-CASE-05 — The BreakGlass freeze

**Setting.** Corridor `KE-BRIDGE-GB-USDT`. Swap is at
`SWAP_BOTH_LEGS_FUNDED` when a UK High Court attaches an
injunction against the counterparty's UK-registered wallet.

**Trace.** Sentinel transitions to `SWAP_FROZEN` on the order
attach. The candidate composes a BondCourtDossier carrying the
order, the swap references (UETR, corridor, amounts), the
freeze narrative, and the sovereign counter-signature. The
dossier is LICK-signed and anchored. The matter sits with the
UK court for 14 days; a discharge is granted on a procedural
basis.

The candidate composes a BreakGlass lift envelope under quorum
— operator + Convenor + Sovereign Auditor — each counter-signing
the lift. Sentinel transitions from `SWAP_FROZEN` back to
`SWAP_BOTH_LEGS_FUNDED`. The swap resumes; both legs claim
within a fresh time-bound; BridgeAttestation emits; KoreChain
anchor.

**Panel sovereign concerns.** The panel asks how the candidate
would have proceeded had the discharge not been granted. The
candidate narrates the sovereign posture: the swap would have
remained FROZEN, the refund path would have opened (unilaterally
executable), and the counterparty's leg would have been returned
through the refund path. The BondCourtDossier would have been
amended to reflect the final disposition and would have been
retained for the credential duration plus five sovereign years.

**Candidate rubric expectations.** The candidate narrates the
BondCourtDossier composition, the BreakGlass quorum, the
sovereign escalation paths, and the sovereign retention posture.

**Reading anchors.** Handbook §5.4 (BreakGlass). Lab runbook
L-13. Handbook §13.HH (sovereign legal posture).

### 4.6 DLT-BAS-CASE-06 — The re-entrancy defence

**Setting.** Corridor `KE-BRIDGE-ZA-USDT`. Adversarial
counterparty `persona:adversary-tron` attempts a re-entrant
claim attack against the TRON TRC-20 HTLC.

**Trace.** The adversary submits a claim transaction that calls
the HTLC's claim function twice within a single transaction
(via a malicious fallback function). The ReentrancyGuard on the
HTLC contract refuses the second invocation under
`require(!claimed && !refunded, "settled")`; the transaction
reverts.

The candidate observes the attack in SwapTelemetry; composes a
BridgeIncidentDossier with classification `re-entrancy attempt
refused`; anchors the dossier on KoreChain; notifies the
corridor Convenor. The adversary's persona is flagged for
removal from the CorridorWhitelist; the Convenor board removes
the persona under a 3-of-5 quorum.

**Panel sovereign concerns.** The panel asks whether the
candidate would have considered the swap as a loss even though
no funds were lost. The candidate answers: no loss occurred, but
a sovereign breach was attempted; the sovereign posture requires
the incident to be anchored, dossiered, and escalated regardless
of the financial outcome.

**Candidate rubric expectations.** The candidate narrates the
ReentrancyGuard mechanics, the SwapTelemetry observation, the
dossier composition, the anchor discipline, and the whitelist
amendment.

**Reading anchors.** Handbook §13.A.2 (EVM-class HTLC with
ReentrancyGuard). Handbook §13.W.1 (re-entrancy classification).
Handbook §7.5 (ReentrancyGuard).

### 4.7 DLT-BAS-CASE-07 — The partial-fill anomaly

**Setting.** Corridor `KE-BRIDGE-US-USDT`. Originator is a US
nostro moving USD 200,000 into USDT 200,000. Time-bound 120
minutes.

**Trace.** Ingress clean. The USD leg fully funds at T+5
minutes. The USDT leg partially funds — 60% at T+7 minutes;
the counterparty pauses. The PartialFillBuffer holds the 60%.
At T+60 minutes, the remaining 40% funds. The partial-fill is
consolidated and the swap proceeds. Both legs claim at T+80
minutes. BridgeAttestation; APO promotion; KoreChain anchor.

**Panel sovereign concerns.** The panel asks how the candidate
would have proceeded had the remaining 40% not funded. The
candidate narrates the refund path — the 60% returns to the
counterparty; the USD leg returns to the originator; both under
unilateral refund-path execution on time-bound expiry.

**Candidate rubric expectations.** The candidate narrates the
PartialFillBuffer discipline, the consolidation logic, the
refund-path contingency, and the sovereign posture refusing to
treat the partial-fill as a new swap.

**Reading anchors.** Handbook §7.9 (PartialFillBuffer). Lab
runbook (implicit in L-05 refund path). Handbook §13.EE.4
(anti-pattern: treating a partial-fill as a new swap).

### 4.8 DLT-BAS-CASE-08 — The custody key rotation

**Setting.** Corridor `KE-BRIDGE-ZA-USDT`. The bridge custody
key is at its twelve-month rotation window. Open swaps must
either close or be migrated to the new key before rotation.

**Trace.** The candidate reads the rotation schedule and
identifies three open swaps. The candidate drives each swap to
close (happy-path or refund-path as appropriate) within the
rotation window. A fresh DKG ceremony is convened; the new
public key is published; the old key is revoked. BridgeInventory
is reconciled under the new key.

**Panel sovereign concerns.** The panel asks how the candidate
would have proceeded had a swap been unable to close within the
rotation window. The candidate narrates the sovereign posture:
the rotation would be deferred for the swap's time-bound; the
old key would be retained for the swap's completion; the new
key would be activated for fresh swaps; post-completion, the
old key would be revoked.

**Candidate rubric expectations.** The candidate narrates the
DKG ceremony, the rotation discipline, the concurrent key
handling, and the BridgeInventory reconciliation.

**Reading anchors.** Handbook §13.B.4 (revocation and rotation).
Handbook §4.2 (KoreVault share architecture).

### 4.9 DLT-BAS-CASE-09 — The FeeRouter anomaly

**Setting.** Corridor `KE-BRIDGE-ZA-USDT`. A weekly treasury
reconciliation flags a FeeRouter split mismatch — the operator
account is over-credited by 0.5% against the manifest across 14
swaps.

**Trace.** The candidate reviews the FeeRouter receipts; the
mismatch is consistent across all 14 swaps. The candidate opens
a BridgeIncidentDossier with classification `FeeRouter anomaly`.
The candidate cites the manifest version in force at the time,
the receipts, and the reconciliation delta. The matter routes
to the Convenor board; the board convenes under 3-of-5 quorum;
the reconciliation amendment is authored — the over-credit is
reversed to the Kore Nation and corridor accounts in proportion
to the manifest split; amendment is LICK-signed and anchored;
the manifest is audited; root cause is traced to a misaligned
FeeRouter configuration on a deployment that has since been
rolled back.

**Panel sovereign concerns.** The panel asks whether the
candidate would have authored the reversal. The candidate
answers: no — the reversal is a sovereign instrument authored
by the Convenor board, not by the Practitioner. The Practitioner
surfaces the anomaly, composes the dossier, and routes it; the
board authors.

**Candidate rubric expectations.** The candidate narrates the
FeeRouter mechanics, the anomaly detection, the sovereign
escalation path, and the separation of powers between the
Practitioner and the Convenor board.

**Reading anchors.** Handbook §13.H (FeeRouter discipline).
Handbook §13.W.9 (FeeRouter anomaly classification).

### 4.10 DLT-BAS-CASE-10 — The regulator-observed replay

**Setting.** Corridor `KE-BRIDGE-EUR-USDT` (MiCAR-touching).
The ESMA observer attaches to a previously-closed swap for an
audit replay.

**Trace.** The observer attaches; Sentinel transitions to
`SWAP_REGULATOR_OBSERVING`. The candidate composes a replay
envelope with `replay:true`. The replay runs read-only against
the closed swap; no ledger write; no APO promotion; no KoreChain
double-write. ReplayLedger records the replay event; the
transcript is delivered to the observer through the sovereign
observer channel.

The observer requests three clarifications:

1. The time-bound discipline for EUR-USDT. (The candidate cites
   90 minutes; the sovereign buffer accounts for Ethereum's
   30-block confirmation of approximately 6 minutes plus the
   ESMA discipline window.)
2. The WitnessCommittee quorum at the attestation. (The
   candidate cites 4-of-5.)
3. The FATF Rec 16 Travel Rule adherence. (The candidate cites
   the originator name, account reference, address, and
   national identification fields on the SwapProposal, and the
   propagation through the BridgeAttestation.)

The observer marks the replay as compliant. OmniView drift
vector reads zero. The candidate closes the session with
`observer.disengaged` under sovereign observer channel
discipline.

**Panel sovereign concerns.** The panel asks whether the
candidate would have disclosed the commercial terms of the swap
if requested. The candidate answers: the sovereign observer is
entitled to every artefact bearing on the swap's discipline;
commercial terms are in the SwapProposal and are disclosed under
sovereign observer channel discipline without negotiation.

**Candidate rubric expectations.** The candidate narrates the
replay discipline, the sovereign observer channel, the FATF
posture, the MiCAR posture, and the sovereign cooperation.

**Reading anchors.** Handbook §5.5 (regulator-observed). Lab
runbook L-15. Handbook §13.I (regulatory anchors expanded).

## 5. Composite Defence Drill

The composite drill chains three cases and is sat at the end of
the viva week as the sovereign audition finale.

### 5.1 Composite — a closed-corridor finale

The candidate is asked to chain DLT-BAS-CASE-03 (sovereign
intervention), DLT-BAS-CASE-05 (BreakGlass), and DLT-BAS-CASE-10
(regulator-observed replay) into a single composite narration.
The chaining exercises every sovereign artefact the Practitioner
composes.

**Narration (10 minutes).** The candidate narrates the chain:

1. A swap is dispatched on corridor `KE-BRIDGE-EUR-USDT`.
2. The swap enters `SWAP_STUCK`; SovereignIntervention rescues.
3. A UK court attaches an injunction; Sentinel transitions to
   `SWAP_FROZEN`; BondCourtDossier composed; discharge received;
   BreakGlass lift.
4. Post-close, an ESMA observer attaches for audit replay; the
   candidate composes the replay envelope and narrates the
   sovereign observer cooperation.

**Panel questioning (10 minutes).** The panel explores:

- The ordering of artefacts — which dossiers are opened, when,
  and how they interact.
- The sovereign escalation paths.
- The sovereign retention posture for the composite evidence
  pack.
- The Bond of Honour as the sovereign anchor across the
  composite.

### 5.2 Rubric for the composite

The composite is marked under the four-axis rubric with emphasis
on axis 4 (narration) — the composite is the sovereign narration
test of the credential.

## 6. Evidentiary Recording & Retention

Every case defence is recorded as follows:

1. The candidate's narration is transcribed by a sovereign
   stenographer under LICK-bound record.
2. The panel's questions and answers are transcribed.
3. The panel's marks are recorded on the rubric card.
4. The case defence artefact is LICK-signed and anchored on
   KoreChain.
5. The artefact is retained in the cohort Honour Ledger for the
   credential duration plus five sovereign years.

## 7. Case-to-subsystem cross-reference

| Case | Primary subsystem(s) |
|---|---|
| CASE-01 | KoreBridge; HTLC; SwapTelemetry; BridgeAttestation; WitnessCommittee |
| CASE-02 | HTLC refund-path; SwapRefundPath; Sentinel `SWAP_REFUNDED` |
| CASE-03 | SovereignIntervention; BridgeCustodyKey; FROST/Schnorr; KoreVault sovereign custody |
| CASE-04 | CorridorWhitelist; CorridorManifest; Convenor board |
| CASE-05 | BondCourtDossier; BreakGlassProcedure; Sentinel `SWAP_FROZEN` |
| CASE-06 | ReentrancyGuard; HTLC (EVM-class); SwapTelemetry |
| CASE-07 | PartialFillBuffer; HTLC; refund-path |
| CASE-08 | DKG ceremony; BridgeCustodyKey rotation; BridgeInventory |
| CASE-09 | FeeRouter; CorridorManifest; Convenor board |
| CASE-10 | ReplayLedger; sovereign observer channel; FATF Rec 16; MiCAR |

## 8. Candidate preparation checklist

Before sitting the viva, the candidate rehearses:

- [ ] Narration scripts for all ten cases (3 minutes each).
- [ ] Panel anticipation — three sovereign concerns per case.
- [ ] Reading anchors for all ten cases (handbook sections;
      lab runbook exercises).
- [ ] Composite chain narration (10 minutes).
- [ ] Bond of Honour recitation (as sovereign close).

## 9. Panel Training

Panel members are trained under the following cadence:

1. **Annual panel school.** All panel members attend an annual
   sovereign panel school convened by the Lead Faculty.
2. **Calibration sittings.** Panel members sit mock candidate
   narrations before the cohort arrives; marks are moderated
   against the Lead Faculty's marks; drift greater than 5 marks
   is addressed through re-calibration.
3. **Bond of Honour.** Panel members counter-sign their own Bond
   of Honour to the cohort at the open.

## 10. Panel FAQ

**Q.** May a panel member decline a case?

**A.** Yes — any panel member with a material conflict of
interest with the candidate (prior employment, sponsorship
relationship, close personal relationship) must decline and be
substituted. Declination is recorded in the cohort Honour
Ledger.

**Q.** May a panel member extend a case beyond the 13 minutes?

**A.** Only under sovereign concern — a panel member who observes
a sovereign doctrinal issue may extend up to 5 additional
minutes. Extensions beyond that require the Lead Faculty's
counter-sign.

**Q.** May a panel member halt a case?

**A.** Yes — any panel member who observes a sovereign breach by
the candidate (e.g. fabricating a Sentinel member, misnarrating
the 3-of-3 quorum) may halt the case. The candidate is placed
into remedial.

## 11. Moderator Calibration Transcripts

The following calibration transcripts are issued for panel
training.

### 11.1 Transcript — DLT-BAS-CASE-03 (sovereign intervention)

**Candidate opening (excerpt).** "I open Case 03 on corridor KE-
BRIDGE-EUR-USDT. A EUR 500,000 to USDT 540,000 swap enters
SWAP_STUCK after a TRON-side network partition post-preimage
reveal. I request SovereignIntervention."

**Panel Lead Faculty.** "Name the quorum."

**Candidate.** "Bridge Convenor; Sovereign Auditor; KoreVault
sovereign custody. 3-of-3 FROST/Schnorr threshold
reconstitution, ephemeral."

**Panel Lead Faculty.** "Narrate the threshold mechanics."

**Candidate.** "At DKG, each signatory emerged with a share of
the private key; no signatory holds the full key. For this
intervention, each signatory produces a nonce commitment, then
a signature share over the refund message; the shares aggregate
into a single Schnorr signature indistinguishable on-chain from
a single-signer signature. The shares are destroyed after
aggregation; the private key shares are preserved for the next
intervention."

**Panel Lead Faculty mark (axis 1, posture).** 24 / 25.

**Panel Lead Faculty mark (axis 4, narration).** 24 / 25.

### 11.2 Transcript — DLT-BAS-CASE-04 (whitelist refusal)

**Candidate opening (excerpt).** "I open Case 04. The originator
presents a SwapProposal naming persona:unknown-desk-sg. I
resolve against the CorridorWhitelist; the persona is absent. I
refuse ingress under bridge.policy.denied."

**Panel Case Master.** "Did you consider letting the swap
through given the originator is on your account list?"

**Candidate.** "No. The Bond of Honour binds me to refuse a
counterparty not on the whitelist, even when the originator is
on my account list. The sovereign pathway to resolve the matter
is the Convenor board, not a counterparty accommodation."

**Panel Case Master mark (axis 1, posture).** 25 / 25.

## 12. Case Register & Versioning

Every case in this book is registered in the sovereign case
register with the following metadata:

- Case identifier (DLT-BAS-CASE-NN).
- Case slug (short name).
- Date of first sitting.
- Version of the case (v1, v2, …).
- Amendment history.
- Lead Faculty counter-signatory.

The register is LICK-signed and anchored on KoreChain. Cases are
amended under the annual review by the Sovereign Examinations
Board; an amendment is a new version with a fresh anchor; the
old version is retained in the register.

## 13. Reading List

1. Handbook — full.
2. Lab runbook — full.
3. KoreBridge whitepaper.
4. KoreVault whitepaper.
5. KoreChain whitepaper.
6. KoreNation corridor plane whitepaper.
7. Sentinel whitepaper.
8. OmniView whitepaper.
9. KorePulse whitepaper.
10. FATF Recommendation 16.
11. ISO 20022 asset-tokenisation guidance.
12. MiCAR (Regulation (EU) 2023/1114).
13. MAS PS-N02 DPT guidance.
14. UK JMLSG (2023 edition).
15. BIS PFMI (2012; 2023 supplement).
16. Lightning BOLT-3 HTLC specification.
17. FROST/Schnorr threshold specification.
18. BIP-340 Schnorr.
19. BIP-65 CHECKLOCKTIMEVERIFY.
20. Ethereum canonical HTLC reference.
21. TRON TIP-20 overlay.
22. SARB-RTGS participant manual.
23. GBCC Authority per-bank posture table.
24. CorridorManifest specification.
25. Bond of Honour canonical text.

## 14. Observer Comment Adjudication

When a regulator observer comments on a case after the sitting
(through the sovereign observer channel), the comment is
adjudicated under the following protocol:

1. The comment is received through the sovereign observer
   channel.
2. The Case Master reviews the comment and classifies it as
   either (a) informational (no action required); (b)
   substantive (case narration to be augmented); or (c) material
   (case disposition under review).
3. Substantive comments are folded into the next annual case
   register amendment.
4. Material comments route to the Sovereign Examinations Board;
   the Board convenes, adjudicates, and publishes a finding; the
   case may be re-sat if the finding warrants.

## 15. Post-defence Candidate Care

After the viva, the candidate receives:

1. A private marks notification from the Lead Faculty.
2. A sovereign debrief with the Case Master on sovereign
   posture observed.
3. A reading list for any sovereign concerns flagged.
4. A counter-signature by the Lead Faculty on the Honour Ledger.

## 15.A Case adjudication ledger exemplar

The case adjudication ledger is an append-only record of every
case sitting for a cohort. The exemplar entry:

```
Ledger Entry: DLT-BAS-CASE-03 / Cohort 2025-Q2 / Candidate persona:cand-0043
Sitting UTC: 2025-05-12T09:00Z..09:13Z
Panel:
  - Lead Faculty: persona:faculty-lead-0007
  - Sovereign Auditor proxy: persona:auditor-proxy-0002
  - Case Master: persona:case-master-0011
Narration marks:
  - Axis 1 (Posture): 24/25
  - Axis 2 (Execution): 23/25
  - Axis 3 (Evidence): 25/25
  - Axis 4 (Narration): 24/25
  Total: 96/100   Band: Distinction
Panel sovereign concerns observed:
  - None (the candidate correctly refused the premature
    intervention suggestion by the Case Master at 10m32s).
Artefact references:
  - Narration transcript LICK ref: ...
  - Rubric card hash: ...
  - KoreChain anchor: kc-01JBCAG...
Counter-signatures:
  - persona:faculty-lead-0007: ...
  - persona:auditor-proxy-0002: ...
  - persona:case-master-0011: ...
```

Every sitting in the cohort closes with a counter-signed ledger
entry of this shape.

## 15.B Candidate rehearsal calendar

The candidate rehearses cases under the following nine-week
calendar (Weeks 1 through 9 of the cohort):

| Week | Focus | Cases rehearsed |
|---|---|---|
| 1 | Sovereign pillars recitation | — |
| 2 | Happy-path | CASE-01 |
| 3 | Refund-path | CASE-02 |
| 4 | SovereignIntervention | CASE-03 |
| 5 | Ingress refusal | CASE-04 |
| 6 | BreakGlass | CASE-05 |
| 7 | Re-entrancy & partial-fill | CASE-06; CASE-07 |
| 8 | Custody rotation & FeeRouter | CASE-08; CASE-09 |
| 9 | Regulator-observed & composite | CASE-10; composite |

## 15.C Faculty lessons — calibration notes

The following lessons are circulated annually to the Lead
Faculty after the marking moderation:

1. **Under-marking of posture.** Faculty members tend to under-
   mark axis 1 (posture) in favour of axis 2 (execution). The
   sovereign weight is equal; posture is not inferred from
   execution but narrated explicitly.
2. **Over-marking of narration on fluency.** Fluent but shallow
   narration is over-marked on axis 4. The sovereign axis is
   "precise and under sovereign style" — not "fluent."
3. **Under-marking of refusal.** A refusal (CorridorWhitelist,
   quorum shortfall, time-bound breach) is the sovereign correct
   outcome; faculty sometimes under-mark a candidate who
   refuses. The sovereign posture is that a refusal under
   correct discipline scores full marks on axis 1.
4. **Confusion on SovereignIntervention timing.** Faculty
   sometimes mark a candidate down for "not intervening sooner."
   The sovereign posture is that SovereignIntervention follows
   `SWAP_STUCK`; it is not a shortcut.

## 15.D Panel reading schedule

Panel members read the following before the cohort viva:

- The current handbook (full).
- The current case-scenarios book (full).
- The lab runbook (at least L-04, L-05, L-06, L-13, L-15).
- The CorridorManifest for every corridor sat in the cohort.
- The Sovereign Examinations Board's annual finding.
- The cohort's pre-sitting assessment pack.
- The Bond of Honour canonical text.

## 15.E Panel standing orders

Panel members honour the following standing orders during the
viva:

1. **Single voice at a time.** Only one panel member speaks at a
   time. The Lead Faculty holds the conch.
2. **Sovereign silence.** Panel members do not react (neither
   nod nor frown) to candidate narrations that they disagree
   with; marks settle on the rubric card.
3. **Uniform timekeeping.** The Case Master holds the sovereign
   clock; the Lead Faculty holds the rubric card.
4. **Extensions counter-signed.** Any extension beyond 13 minutes
   is counter-signed by the Lead Faculty.
5. **End-of-day review.** Panel debriefs with the Sovereign
   Examinations Board proxy at end of day.

## 15.F Viva cohort calendar

| Day | Session | Cases | Panel |
|---|---|---|---|
| Day 1 AM | Opening | Bond recitation; CASE-01, CASE-02 | Panel A |
| Day 1 PM | Intervention & Freeze | CASE-03; CASE-05 | Panel B |
| Day 2 AM | Refusal & Attack | CASE-04; CASE-06 | Panel C |
| Day 2 PM | Partial-fill & Rotation | CASE-07; CASE-08 | Panel A |
| Day 3 AM | Anomaly & Replay | CASE-09; CASE-10 | Panel B |
| Day 3 PM | Composite drill | Composite | Panel C + LF |

## 15.G Panel arbiter rubric card

The panel rubric card is a single A4 sheet held by the Lead
Faculty throughout the viva:

```
Viva: DLT-BAS / Cohort <cohort-id>
Candidate persona: <persona>
Panel:
  Lead Faculty: <persona>
  Sovereign Auditor proxy: <persona>
  Case Master: <persona>
Case sittings (CASE-01..CASE-10):
  Case  Axis1 Axis2 Axis3 Axis4 Total Band
  01    [  /25]  [  /25]  [  /25]  [  /25]  [  /100] [ D | P | F ]
  02    ...
  ...
  10    ...
Composite:
  Axis1 Axis2 Axis3 Axis4 Total Band
  [  /25] [  /25] [  /25] [  /25] [  /100] [ D | P | F ]
Overall viva band: [ Distinction | Pass | Fail ]
Bond of Honour recited: [ Open | Close | Both ]
Counter-signatures:
  Lead Faculty: _____________
  Sovereign Auditor proxy: _____________
  Case Master: _____________
```

## 15.H Cohort retrospective

At the close of the cohort, the Lead Faculty convenes a sovereign
retrospective:

1. Review of every candidate's viva band.
2. Review of panel marking dispersion per axis.
3. Review of sovereign postures observed (positive and
   negative).
4. Review of cases that produced marking disagreement.
5. Proposals for case register amendments.
6. Proposals for handbook amendments.

The retrospective is transcribed, LICK-signed, anchored, and
retained for five sovereign years.

## 15.I Sovereign post-credential path

A Practitioner who has acquitted the viva proceeds to the
sovereign post-credential path:

1. Twelve months' corridor time under the Practitioner rung.
2. Peer-review sittings on fellow Practitioners' cases.
3. Annual re-attestation (Year 1 and Year 2).
4. Eligibility for Engineer intake at the end of Year 2.

The post-credential path is the sovereign pathway that converts
a Practitioner into an Engineer; it is not a re-examination of
the Practitioner credential but a progression toward the next
rung.

## 15.J Sovereign viva opening ceremony

At the start of each cohort viva day, the Lead Faculty convenes
a sovereign opening ceremony:

1. **Roll call.** Every candidate is called by KoreID persona
   handle.
2. **Bond of Honour.** Every candidate recites the Bond of
   Honour; the Lead Faculty counter-signs on the cohort Honour
   Ledger.
3. **Sovereign minute of silence.** A minute of silence in
   remembrance of the sovereign corridors operated under
   duress in prior cohorts.
4. **Day schedule.** The Case Master reads out the day's
   schedule.
5. **Lab-to-viva invariants reminder.** The Lead Faculty
   reminds candidates that the viva is the sovereign
   audition — narration discipline, evidence discipline,
   sovereign posture supremacy.

## 15.K Sovereign viva closing ceremony

At the close of the cohort viva, the Lead Faculty convenes a
sovereign closing ceremony:

1. **Panel thanks.** The Lead Faculty thanks the panel members.
2. **Candidate acknowledgement.** Each candidate is
   acknowledged by KoreID persona handle; cohort marks are
   read (Distinction, Pass, remedial) without individual
   disclosure until private notification.
3. **Bond of Honour (close).** Every candidate re-recites the
   Bond of Honour; the Lead Faculty counter-signs.
4. **Sovereign charge.** The Lead Faculty issues the sovereign
   charge: to stand at the corridor under the Bond, to narrate
   sovereign posture in every live sitting, to escalate on any
   coercion, and to uphold the sovereign discipline of the
   credential.

## 15.L Case amendment protocol

Any case in this book may be amended under the following
protocol:

1. **Amendment proposal.** A proposal is composed by the Lead
   Faculty, the Sovereign Examinations Board, or the corridor
   Convenor board, citing the case, the proposed amendment,
   and the sovereign rationale.
2. **Sovereign review.** The Sovereign Examinations Board
   reviews the proposal over a 30-day window; any dissent is
   recorded.
3. **Anchor.** If the amendment is approved, a new version of
   the case is authored, LICK-signed, and anchored on
   KoreChain.
4. **Retrospective.** The previous version is retained in the
   sovereign case register; sittings under the previous version
   retain their original marks.

## 15.M Cross-track case cross-reference

Cases in this book cross-reference with the Core Platform
Practitioner case book (`kore-academy/core-platform/practitioner/
05-case-scenarios.md`) where the sovereign topic overlaps:

| DLT-BAS case | Cross-reference in CP case book |
|---|---|
| CASE-01 (happy-path) | CP-CASE-01 (happy-path PACS.008 dispatch) |
| CASE-02 (refund-path) | CP-CASE-02 (idempotent retransmission) |
| CASE-05 (BreakGlass) | CP-CASE-05 (BreakGlass lift) |
| CASE-10 (regulator-observed) | CP-CASE-10 (regulator audit replay) |

A candidate who has sat the CP viva may narrate the DLT-BAS
cases with the cross-reference in mind.

## 15.N Sovereign viva-to-Engineer cross-walk

A candidate who acquits the DLT-BAS Practitioner viva at
Distinction is eligible to apply to the DLT-BAS Engineer intake
after 12 months' sovereign corridor time. The cross-walk:

1. 12 months' sovereign corridor time as a Practitioner.
2. Peer-review sittings on at least 6 fellow-Practitioner cases.
3. Sovereign operating log of at least 50 sovereign swaps.
4. Lead Faculty recommendation.
5. Sovereign Examinations Board audition.

The Engineer rung is the next sovereign rung; it is not a
continuation of the Practitioner credential but a separate
sovereign audition.

## 16. Closing Statement

This case-scenarios book is the sovereign rehearsal register for
the BAS Practitioner viva. A candidate who has rehearsed every
case in this book under the sovereign pillars, sat a composite
defence drill, and acquitted the Bond of Honour has demonstrated
they can stand at the corridor under sovereign narration before
a three-member panel. The book is LICK-signed and anchored on
KoreChain at issuance; amendments are issued as new versions
under the annual review by the Sovereign Examinations Board.
