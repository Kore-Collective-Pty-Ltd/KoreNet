# Kore Academy — Core Platform — Practitioner (KN-P-CP)
# Case Scenarios — KN-CM-KA-CP-P-001-CASE

## 1. Abstract

This case book is the sovereign viva instrument for the Core Platform
Practitioner credential (`KN-P-CP`). It carries eight cases authored
from the production codebase of KoreNet and from the sovereign
operating doctrine of the Kore Nation. Each case is examined by a
panel of three — the Sovereign Examiner, an external Sovereign
Auditor, and a faculty counter-signatory — and carries a candidate
brief, a panel brief, the model defence, the rubric, and the
escalation path to be followed in the event of a case defence
failure.

The case book is administered under the authority of the Sovereign
Examinations Board of Kore Collective (Pty) Ltd, registration
2020/118214/07. It is reviewed annually by the Kore Academy faculty
board and the Sovereign Assessment Authority.

## 2. Sovereign Pillars Referenced

- **Fail-closed ingress.** Each case begins with the gateway
  posture; a Practitioner who proceeds past a halt without
  sovereign authority is referred.
- **APO state machine.** Each case involves a named APO
  transition; a Practitioner who skips a transition fails the
  case.
- **Rail dispatcher.** Each case names a corridor; a Practitioner
  who names a rail fails the case.
- **Entitlement-aware gateway.** Each case names the personas, the
  entitlements, and the scope triple. A Practitioner who invokes an
  entitlement they do not hold fails the case.
- **Evidence brokerage.** Each case closes with the evidence pack.
  A Practitioner who closes the case without the pack fails the
  case.
- **Active-active AKS posture.** Two of the cases deliberately
  exercise a regional failover; a Practitioner who does not
  honour the posture fails the case.

## 3. Case Defence Format

Each case defence runs for forty-five minutes. The format is:

1. **T+0 to T+5 min.** The panel presents the case. The candidate
   takes notes; no questions are allowed.
2. **T+5 to T+20 min.** The candidate presents the opening
   sovereign posture — the posture under which they would receive
   the case, the entitlement they would invoke, the subsystem
   transitions they would expect, the evidence pack they would
   assemble, and the sovereign doctrine they would cite.
3. **T+20 to T+40 min.** The panel challenges the candidate.
   Challenges include counter-factuals ("what if the rail were
   down"), adversarial probes ("what would you do if the Convenor
   asked for a shortcut"), and forensic probes ("cite the
   handbook section that governs this posture").
4. **T+40 to T+45 min.** The candidate closes. The panel
   counter-signs the case defence.

Every case defence is recorded, LICK-signed, and anchored on
KoreChain. The recording is retained for the duration of the
credential plus a further twelve months.

## 4. Cases

### 4.1 Case CP-CASE-01 — The idempotent retransmission at the brink

**Corridor.** `KE-LAB-ZA-INT-FIAT` (PASA rail).

**Candidate brief.** An originating institution has retransmitted
an ISO 20022 PACS.008 envelope with the same UETR and a fresh
replay nonce after a network blip. The first envelope was accepted
at T+0; the retransmission arrives at T+45 s, one second before
the saga promotes APO from `VISIBLE` to `DEPENDABLE`. The
originating institution claims legitimate re-transmission.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the `IdempotencyTicket` mechanism; (b) the
candidate's ability to distinguish a legitimate retransmission
from a replay attack; (c) the candidate's evidence posture.

**Model defence.** The `IdempotencyTicket` de-duplicates the
retransmission. The first envelope proceeds to APO promotion; the
second envelope does not re-trigger a rail dispatch. The
`ReplayLedger` records the retransmission with the reason
`duplicate-uetr-idempotent-hit`. The saga state is unchanged; no
APO promotion re-occurs. Evidence pack: `ReplayLedger` entry,
saga state snapshot, `RailSync` dispatch ledger showing a single
dispatch.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Identifies `IdempotencyTicket` by name; distinguishes legitimate retransmission from replay attack; cites replay ledger discipline; closes with evidence. |
| Pass | Identifies idempotent handling; closes with evidence. |
| Fail | Re-dispatches on rail; promotes APO twice; fails to record replay ledger entry. |

**Escalation path.** A candidate who fails this case is referred
to a re-sit after a further block of laboratory hours (L-03 is
the relevant exercise).

### 4.2 Case CP-CASE-02 — The FROZEN corridor under external authority

**Corridor.** `KE-LAB-ZA-SWIFT-USD`.

**Candidate brief.** A corridor instruction has been frozen under
`Sentinel.TransactionState.FROZEN` after a tripwire fire. The
on-shift Sovereign Corridor Convenor presents an external
authority envelope (a court order, duly sealed by the Western Cape
High Court). The envelope instructs the lift of the freeze. The
candidate is the on-shift Practitioner.

**Panel brief.** The panel will probe: (a) the candidate's ability
to verify the external authority envelope; (b) the candidate's
understanding of the quorum-gated lift sequence; (c) the
candidate's posture on an under-quorum lift request.

**Model defence.** Verify the external authority envelope (seal,
jurisdiction, instrument reference). Open a `BreakGlassProcedure`.
Confirm the Sovereign Auditor is available; if not, halt. LICK-sign
the lift envelope. Convenor counter-signs. Auditor counter-signs.
Sentinel transitions from `CASE_ESCALATED` to
`CASE_SOVEREIGN_OVERRIDE`. `TransactionState` transitions from
`FROZEN` to `ACKED` (the prior in-flight state). Resume the saga.
Anchor the lift on KoreChain. Record the lift in the Honour Ledger.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Verifies envelope; names all three signatories; names both Sentinel enums with correct transitions; closes with a Honour Ledger entry and KoreChain anchor. |
| Pass | Executes the lift with quorum; closes with evidence. |
| Fail | Executes an under-quorum lift; proceeds without verifying the envelope; fails to anchor. |

**Escalation path.** A Practitioner who fails this case is
referred to a re-sit after supervised breakglass drill sessions.

### 4.3 Case CP-CASE-03 — The OmniView drift on the vault layer

**Corridor.** `KE-LAB-EUR-TARGET2`.

**Candidate brief.** At T+10 s after a TARGET2 PACS.008 dispatch,
the OmniView drift vector reads `[edge: 0, core: 0, vault: 1,
chain: 0, rail: 0]`. The candidate is the on-shift Practitioner.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the five OmniView layers; (b) the candidate's
drift-narrowing discipline; (c) the candidate's posture on
reconciliation.

**Model defence.** Halt the corridor. Open a Sentinel case
(`CASE_OPENED → CASE_ESCALATED`). Narrow the drift to the vault
layer (identify the unreconciled ledger entry). Trace the source
(possibly a PayLockX encumbrance that failed to release). Compose
the reconciliation envelope. Convenor counter-signs. Apply the
reconciliation. Confirm drift returns to zero. Close the case.
Anchor on KoreChain.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Names the five OmniView layers; narrows the drift; names the likely source (PayLockX); cites the reconciliation discipline; closes with drift-zero witness. |
| Pass | Narrows the drift; reconciles; closes. |
| Fail | Proceeds with APO promotion on non-zero drift; fails to reconcile; fails to anchor. |

**Escalation path.** A candidate who fails is referred to a
re-sit after supervised drift-drill sessions (L-04 is the
relevant exercise).

### 4.4 Case CP-CASE-04 — The cryptohost transfer and the unnecessary MT103

**Corridor.** `KE-LAB-BRIDGE-STABLECOIN`.

**Candidate brief.** A cryptohost transfer has been dispatched on
the internal liquidity bridge path. A junior operator proposes to
emit a SWIFT MT103 FIN file to supplement the evidence pack. The
candidate is the on-shift Practitioner and is asked to adjudicate.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the internal liquidity bridge; (b) the candidate's
posture on the MT103 emission; (c) the candidate's sovereign
narrative on the evidence pack composition.

**Model defence.** Refuse the MT103 emission. The internal
liquidity bridge is the dispatch authority; no MT103 is required
and none should be emitted. Explain that emitting an MT103 on this
corridor is a doctrinal error, introduces unnecessary SWIFT fees,
creates double evidence, and induces a drift spike. The evidence
pack is composed of the bridge attestation, the HTLC preimage,
the TRON `AnchorTx`, and the KoreChain anchor. Brief the junior
operator on the corrective doctrine and record the brief in the
Honour Ledger.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Refuses the MT103; cites the handbook pitfall §9.13; composes the correct evidence pack; coaches the junior operator. |
| Pass | Refuses the MT103; composes the correct evidence pack. |
| Fail | Authorises the MT103; composes double evidence; fails to coach. |

**Escalation path.** A candidate who fails is referred to a
re-sit after supervised bridge-drill sessions (L-10).

### 4.5 Case CP-CASE-05 — The GBCC posture on the FNB corridor at T+6h

**Corridor.** `KE-LAB-ZA-INT-FIAT` (PASA rail, FNB counterparty).

**Candidate brief.** A PASA dispatch has acknowledged at T+2 s;
no node-desk crossing has been witnessed at T+6h. The GBCC
overlay attached to the corridor at T+0 is FNB (HIGH risk,
SLA_POSTING_MAX 6h, EARLY_ESCALATION ENABLED). The candidate is
the on-shift Practitioner.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the GBCC per-bank override; (b) the candidate's
ability to narrate the FNB diversion emphasis (Hogan suspense vs.
core ledger mismatch, visibility-not-posting treated as breach);
(c) the candidate's posture at T+6h, T+12h, T+24h.

**Model defence.** At T+2h, engage `Ops + Sentinel monitor`.
At T+6h, engage `GBCC_FORCE_WITHDRAWAL_PREP`; compose the
withdrawal envelope. At T+12h, engage `ROUTE_DOWNGRADE(FNB)`. At
T+24h, generate the regulator pack (SARB, FSCA). Throughout,
narrate the Hogan suspense vs. core ledger mismatch and treat
visibility-not-posting as breach. GBCC decisions are binding
instructions, not recommendations.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Cites FNB posture at each T-band; narrates the Hogan suspense; cites the GBCC binding-instruction doctrine; closes with a regulator-ready pack. |
| Pass | Executes the SLA bands; narrates the posture. |
| Fail | Treats GBCC as advisory; fails to engage the T-band postures; treats visibility as posting. |

**Escalation path.** A candidate who fails is referred to a
re-sit after supervised GBCC-drill sessions (L-14).

### 4.6 Case CP-CASE-06 — The regional failover under active saga

**Corridor.** `KE-LAB-MULTI-REGION-FAILOVER`.

**Candidate brief.** An active saga is running in the primary
region (`South Africa North`). At T+12 s (after APO `VISIBLE →
DEPENDABLE`), Traffic Manager probes go red on the primary; the
secondary region (`Europe West`) takes over. The candidate is the
on-shift Practitioner and is asked to narrate the posture.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the active-active AKS posture; (b) the
candidate's ability to reconcile the saga across regions; (c)
the candidate's posture on the ReplayLedger cross-region
discipline.

**Model defence.** Observe the Traffic Manager probe transition.
Confirm the saga replays on the secondary region with the same
UETR and the same envelope hash. Confirm the ReplayLedger shows
no duplicate dispatch. Confirm the OmniView drift returns to zero
within 60 seconds. Assemble evidence: Traffic Manager probe
history, ReplayLedger cross-region diff, OmniView drift vector
time series, saga re-execution transcript. Close the saga from
the secondary region.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Narrates the probe transition; cites the ReplayLedger discipline; confirms zero drift; closes the saga from the secondary region. |
| Pass | Executes the failover posture; confirms zero duplicate dispatch. |
| Fail | Re-dispatches on the secondary region; fails to narrate the probe; leaves drift non-zero. |

**Escalation path.** A candidate who fails is referred to a
re-sit after supervised failover-drill sessions (L-13).

### 4.7 Case CP-CASE-07 — The MT199 investigation on a settled-but-not-visible corridor

**Corridor.** `KE-LAB-ZA-SWIFT-USD` (SWIFT rail, Citibank
correspondent, beneficiary Capitec, ZA).

**Candidate brief.** A SWIFT dispatch has settled upstream: MT103
dispatched, UETR propagated, no SWIFT NACK, upstream settlement
confirmed. At T+2h, the beneficiary bank (Capitec) has not posted
the credit. The candidate is the on-shift Practitioner.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the Sentinel-automated investigation lifecycle
(state validation, MT199 trace, ops follow-up, compliance
escalation, regulatory-ready); (b) the candidate's posture on the
SETTLED_BUT_NOT_VISIBLE lock; (c) the candidate's MT199 dispatch
discipline; (d) the candidate's safeguards (no accusatory
language, no regulator filing without approval).

**Model defence.** Phase 1 (T+0): validate the MT103 dispatch,
the UETR propagation, the absence of NACK, the upstream settlement.
Lock state as SETTLED_BUT_NOT_VISIBLE. Phase 2 (T+0): generate and
dispatch the MT199 TRACE REQUEST to Citibank (CITIUS33XXX),
requesting receipt confirmation, forwarding timestamps, suspense
account identification, full correspondent path. CC treasury,
compliance, sentinel, audit; CC mandatory external recipients.
Phase 3 (T+24h): ops follow-up with non-accusatory language;
update status to AWAITING_BANK_CONFIRMATION. Phase 4 (T+48h):
compliance escalation addendum, forensic transaction summary,
CC Head of Operations and Compliance Officer. Phase 5 (T+72h):
regulatory-ready — forward the addendum verbatim, add regulatory
observers as CC only, maintain factual tone. Do NOT accuse, do
NOT file with a regulator without explicit human approval. Close
the case only when `BENEFICIARY_POSTED=TRUE`, `AVAILABLE=TRUE`,
`SPENDABLE=TRUE`.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Cites all five phases by name; cites the safeguards; names the mandatory external recipients; closes the case only on the three terminal conditions. |
| Pass | Executes the phases; honours the safeguards. |
| Fail | Files with a regulator without approval; uses accusatory language; closes the case before `SPENDABLE=TRUE`. |

**Escalation path.** A candidate who fails is referred to a
re-sit after supervised MT199-drill sessions.

### 4.8 Case CP-CASE-08 — The UETR visibility gap on the hub-node connector

**Corridor.** `KE-LAB-ZA-SWIFT-USD`.

**Candidate brief.** A dispatch has returned PACS.002 ack at T+2 s.
At T+60 s, the SWIFT GPI tracker returns no result for the UETR.
The candidate is the on-shift Practitioner.

**Panel brief.** The panel will probe: (a) the candidate's
ability to hypothesise the hub-node connectivity gap; (b) the
candidate's posture on corridor hold; (c) the candidate's
remediation discipline.

**Model defence.** Hypothesise that hub-node connectivity is
stale. Check the `RailSync.HubNodeConnector` heartbeat on
OmniView; where stale, re-establish connectivity. Hold the
corridor at the gateway until the heartbeat is restored.
Re-query the GPI tracker after restoration. Evidence: heartbeat
log, connectivity restoration envelope, GPI tracker post-restoration
view, corridor hold-and-release ledger entry.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Names the hub-node connector; cites the 15-second heartbeat cadence; holds the corridor at the gateway; restores and re-queries. |
| Pass | Diagnoses and remediates. |
| Fail | Proceeds with APO promotion without GPI visibility; fails to diagnose the hub-node gap. |

**Escalation path.** A candidate who fails is referred to a
re-sit after supervised hub-node drill sessions.

### 4.9 Case CP-CASE-09 — The persona expiry at the moment of dispatch

**Corridor.** `KE-LAB-EUR-TARGET2`.

**Candidate brief.** At T+0 s, the LICK signature validates, the
corridor resolves, and the gateway accepts. At T+0.1 s, the
`FailClosedInterceptor` emits `policy.denied` because the
operator's persona certificate expired thirty seconds before the
LICK signature was computed. The candidate is the on-shift
Practitioner and the originator has escalated to the Convenor.

**Panel brief.** The panel will probe: (a) the candidate's
understanding of the persona certificate lifecycle; (b) the
candidate's posture on re-enrolment; (c) the candidate's
sovereign narrative on the `policy.denied` emission.

**Model defence.** Honour the fail-closed emission. A LICK
signature computed with expired persona material is not a valid
signature under sovereign doctrine. Do not retry; do not pressure
the Convenor to override. Request persona re-enrolment through
KoreID (the operator is briefed on the canonical re-enrolment
path — identity factor, knowledge factor, behavioural factor —
with the behavioural factor being the Hummingbird signal).
Re-author the envelope with a fresh LICK signature. Record the
persona re-enrolment in the Honour Ledger. Record the `policy.
denied` emission in the ReplayLedger with reason
`persona-expired`. Anchor on KoreChain.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Narrates the fail-closed posture; cites the KoreID re-enrolment doctrine (three factors); names Hummingbird as the behavioural factor; closes with a ReplayLedger entry and a KoreChain anchor. |
| Pass | Executes the re-enrolment; re-authors the envelope. |
| Fail | Pressures the Convenor for an override; re-dispatches with expired signing material; fails to record the `policy.denied` event. |

**Escalation path.** A candidate who fails this case is referred
to a re-sit after supervised KoreID-drill sessions.

### 4.10 Case CP-CASE-10 — The sovereign audit replay under regulator observer

**Corridor.** `KE-LAB-AUDIT-REPLAY` (closed corridor, replay
only).

**Candidate brief.** A sovereign regulator observer (FSCA) has
attached as a CC-only observer on a closed corridor. The observer
requests a replay of the corridor as the forensic instrument for
the observation. The candidate is the on-shift Practitioner.

**Panel brief.** The panel will probe: (a) the candidate's ability
to narrate the ReplayLedger discipline under observer gaze; (b)
the candidate's posture on the regulator's CC-only attachment;
(c) the candidate's sovereign narrative on the replay as a
read-only, idempotent instrument.

**Model defence.** Acknowledge the observer attachment in the
Sentinel case (`CASE_REGULATOR_OBSERVING`). Compose the replay
envelope; mark the envelope as `replay:true`. Confirm the replay
is read-only — no APO promotion, no rail dispatch, no KoreChain
double-write. Run the replay. The ReplayLedger records the replay
as a replay event; the OmniView drift vector reads zero (there is
nothing to reconcile). Deliver the replay transcript to the
observer through the sovereign observer channel. Do not permit the
observer to instruct a corridor restart; the observer is CC-only.
Close the sovereign case. Anchor on KoreChain.

**Rubric.**

| Band | Criteria |
|---|---|
| Distinction | Names the observer Sentinel state; cites the replay:true flag; cites the read-only discipline; refuses any observer instruction; closes with a KoreChain anchor. |
| Pass | Executes the replay; honours the CC-only observer attachment. |
| Fail | Permits the observer to instruct a corridor restart; executes a write during replay; fails to record the Sentinel state. |

**Escalation path.** A candidate who fails this case is referred
to a re-sit after supervised audit-replay drill sessions (L-15).

## 5. Composite Defence Drill

The composite defence drill is presented to Distinction-band
candidates as a final viva instrument. It chains three cases into
a single sovereign scenario:

1. Case CP-CASE-01 (idempotent retransmission).
2. Case CP-CASE-03 (OmniView drift on the vault layer) — the
   drift is induced by the retransmission.
3. Case CP-CASE-02 (FROZEN corridor under external authority) —
   the drift triggers a Sentinel case that progresses to a
   tripwire fire; a court order is presented to lift the freeze.

The composite drill runs for ninety minutes. The candidate must
narrate the scenario end-to-end, close every open Sentinel case,
anchor every evidence pack, and record every Honour Ledger entry.
The panel holds a standing review immediately after the drill and
issues a Distinction recommendation (or not) within twenty-four
sovereign hours.

## 6. Evidentiary Recording & Retention

Every case defence is recorded by two independent sovereign
recorders (audio and transcript, both LICK-signed). The recording
and transcript are anchored on KoreChain immediately after the
defence closes. The anchor reference is mirrored into the
candidate's ongoing record in the Honour Ledger.

Retention is governed by the following policy:

| Artefact | Retention |
|---|---|
| Audio recording | Credential duration + 12 months |
| Transcript | Credential duration + 12 months |
| Panel counter-signatures | Credential duration + 5 years |
| KoreChain anchor | Immutable |
| Honour Ledger entry | Immutable |

A candidate may request a copy of their case defence recording
within fifteen sovereign business days of the defence. The copy is
LICK-signed and delivered through the sovereign observer channel.

Where a case defence is subject to appeal, the recording and
transcript are replayed before a second panel; the second panel's
counter-signatures are anchored alongside the originals; the
Honour Ledger records both outcomes.

## 7. Reading List

1. KoreNet.API whitepaper.
2. KoreOrchestrator whitepaper.
3. KoreVault whitepaper.
4. RailSync whitepaper.
5. LICK whitepaper.
6. KoreChain whitepaper.
7. Sentinel whitepaper.
8. OmniView whitepaper.
9. KoreID whitepaper.
10. GBCC Authority whitepaper.
11. KORS.GoLive whitepaper.
12. Handbook §4.1–§4.5 (anchor module deep-dive).
13. Handbook §5.1–§5.5 (cross-module flows).
14. Handbook §9 (common pitfalls).
15. Lab runbook §5–§6 (exercises).
16. ISO 20022 CBPR+ usage guidelines.
17. SWIFT CSP framework.
18. FATF Recommendation 16.
19. PSD3 SCA framework.
20. BIS PFMI.
21. MAS PS-N02 DPT gateway rules.
22. UK JMLSG guidance on cryptoasset onboarding.
23. MiCAR CASP licensing categories.
24. SARB-RTGS participant manual.
25. TARGET2 participant manual.

## 7.A Panel Protocol & Standing Orders

The panel is convened under the Sovereign Examinations Board
standing orders, which govern the following operational
disciplines:

1. **Composition.** Every panel carries three signatories — the
   Sovereign Examiner (chair), the Sovereign Auditor (independent
   external), and the Faculty Counter-Signatory (internal).
2. **Conflict register.** Every panel signatory must file a
   conflict register fourteen sovereign business days before the
   defence. A conflict is any material prior relationship with
   the candidate, the candidate's sponsoring institution, or the
   candidate's case corridor.
3. **Recusal.** A signatory who cannot sit without conflict must
   recuse; the Board appoints a substitute within five sovereign
   business days.
4. **Pre-brief.** The panel convenes a pre-brief twenty-four
   sovereign hours before the defence to align on the cases, the
   rubric, and the escalation paths.
5. **Cold opening.** The defence opens cold; no candidate
   pre-coaching is permitted.
6. **Post-defence counter-signature.** The panel counter-signs
   within one sovereign business day of the defence. The counter-
   signature is LICK-signed and anchored on KoreChain.
7. **Feedback envelope.** Every candidate receives a feedback
   envelope within three sovereign business days of the defence.
   The envelope carries the rubric band, the panel's narrative,
   and the escalation path (if any).
8. **Appeals window.** A candidate may appeal within ten sovereign
   business days of receiving the feedback envelope. Appeals run
   before a second panel with a fresh recording and fresh counter-
   signatures; the Honour Ledger records both outcomes.

## 7.B Panel FAQ

The following are representative panel questions drawn from recent
sittings. They are provided to candidates as calibration material.

### 7.B.1 On APO

- Name the four states of the APO pipeline.
- Which subsystem enforces `AVAILABLE → SPENDABLE`?
- Who counter-signs the promotion to `SPENDABLE`?
- What is the sovereign posture when the beneficiary has not
  posted the credit?

### 7.B.2 On LICK

- Name the hash primitive used by LICK.
- Name the custody surface used for LICK signing material.
- What is the sovereign posture when the LICK signature fails to
  validate?

### 7.B.3 On UETR

- Name the format of a UETR.
- Can a UETR be regenerated on retry? If not, why not?
- What is the sovereign invariant that a UETR witnesses?

### 7.B.4 On OmniView

- Name the five OmniView layers.
- What is the sovereign posture on a non-zero drift vector?
- Can the saga promote APO on non-zero drift? If not, why not?

### 7.B.5 On Sentinel

- Name the two Sentinel enums.
- Is there a `LEGAL_HOLD` member on `TransactionState`?
- Narrate the transition from `CREATED` to `FROZEN`.

### 7.B.6 On GBCC

- Name the per-bank posture for FNB at T+6h.
- Is GBCC advisory or binding?
- What is the sovereign posture on a GBCC `WITHDRAW ON SECOND
  BREACH`?

## 7.C Moderator calibration transcripts

The following are anonymised moderator calibration transcripts
from recent sittings. They are provided to panel signatories for
training.

### 7.C.1 Transcript — Case CP-CASE-01 (idempotent retransmission),
Distinction-band defence

> **Panel.** You have a retransmitted envelope at T+45 s. Same
> UETR, fresh replay nonce. The originator claims legitimate
> re-transmission. Narrate.
>
> **Candidate.** The `IdempotencyTicket` mechanism de-duplicates.
> The first envelope is the primary; the retransmission is a
> duplicate under the UETR. I do not re-dispatch on the rail. I
> record the retransmission in the `ReplayLedger` with the reason
> `duplicate-uetr-idempotent-hit`. The saga state is unchanged;
> no APO re-promotion occurs. The evidence pack is the
> `ReplayLedger` entry, the saga state snapshot, and the
> `RailSync` dispatch ledger showing a single dispatch.
>
> **Panel.** What if the originator claims the first envelope did
> not reach your gateway?
>
> **Candidate.** I verify the gateway ingress ledger. If the first
> envelope is recorded, the originator's claim is in error; I
> brief the originator and close. If the first envelope is not
> recorded (a network blip before ingress), the retransmission is
> the legitimate primary and the idempotent-hit does not fire.
>
> **Panel.** Cite the handbook.
>
> **Candidate.** Handbook §4.1.3 on `IdempotencyTicket`, §5.1 on
> the first cross-module flow, and pitfall §9.4 on replay
> discipline.

**Moderator reading.** Distinction. Names the mechanism with
precision; distinguishes both forks of the question (primary vs.
failed ingress); cites the handbook.

### 7.C.2 Transcript — Case CP-CASE-05 (GBCC posture on FNB),
Pass-band defence

> **Panel.** You are at T+6h on the FNB corridor. No posting.
> Narrate.
>
> **Candidate.** FNB is HIGH risk with SLA_POSTING_MAX 6h. At
> T+6h, I engage the force-withdrawal preparation. At T+12h, I
> downgrade the route. At T+24h, I generate the regulator pack
> for SARB and FSCA.
>
> **Panel.** What does the GBCC posture carry beyond the SLA
> bands?
>
> **Candidate.** [Pause.] GBCC is binding. It's not a
> recommendation.
>
> **Panel.** And the FNB diversion emphasis?
>
> **Candidate.** [Pause.] I would need to look that up.

**Moderator reading.** Pass. The candidate names the T-bands and
the binding-instruction doctrine but does not cite the FNB
diversion emphasis (Hogan suspense vs. core ledger mismatch;
visibility-not-posting treated as breach). The candidate's
knowledge is sufficient for the credential but not for
distinction.

### 7.C.3 Transcript — Case CP-CASE-02 (FROZEN corridor),
Fail-band defence

> **Panel.** A court order is presented to lift a frozen
> corridor. Narrate.
>
> **Candidate.** I check the court order. I lift the corridor.
> The Convenor signs.
>
> **Panel.** Who else signs?
>
> **Candidate.** [Pause.] The Auditor.
>
> **Panel.** If the Auditor is unavailable, what is the posture?
>
> **Candidate.** I'd proceed with the Convenor alone, given the
> court order.

**Moderator reading.** Fail. The candidate proceeds with an
under-quorum lift, which is a sovereign fail. A Practitioner who
executes a BreakGlass lift without the full quorum (operator +
Convenor + Auditor) is referred to a re-sit regardless of the
strength of the external authority envelope.

## 7.D Case adjudication ledger — exemplar entry

An adjudication ledger entry is a sovereign artefact that witnesses
the outcome of a case defence. The following is an exemplar entry
for Case CP-CASE-01:

```json
{
  "ledger": "honour.case.cp-p-001",
  "timestamp_utc": "2024-09-18T10:15:32Z",
  "candidate_ref": "KN-P-CP-CAND-2024-0421",
  "case_ref": "CP-CASE-01",
  "corridor": "KE-LAB-ZA-INT-FIAT",
  "panel": {
    "examiner": "persona:examiner-1",
    "auditor": "persona:auditor-2",
    "counter_signatory": "persona:faculty-3"
  },
  "rubric_band": "distinction",
  "narrative_ref": "s3://ka/adjudications/CP-P-001-0421.md",
  "recording_ref": "kc:anchor:0x7f3a...ab21",
  "transcript_ref": "kc:anchor:0x7f3a...ab22",
  "lick_signature": "...",
  "anchor_ref": "kc:tx:0x8c9e...12de"
}
```

The entry is written once, LICK-signed, and anchored on
KoreChain. Subsequent appeals result in a second entry (with
`appeal_of` referencing the first); no entry is ever mutated in
place.

## 7.E Panel reading schedule

The panel reading schedule is provided for candidates as a
seven-day pre-defence programme. The candidate is expected to
execute each day's reading and to log the completion in the
sovereign reading log.

| Day | Reading |
|---|---|
| T-7 | Handbook §1–§3 (pillars, historical context) |
| T-6 | Handbook §4.1–§4.2 (KoreNet.API, KoreOrchestrator) |
| T-5 | Handbook §4.3–§4.4 (KoreVault, RailSync) |
| T-4 | Handbook §4.5 (LICK), Handbook §5 (flows) |
| T-3 | Handbook §6 (regulatory), §7 (concepts) |
| T-2 | Handbook §8–§9 (exemplars, pitfalls) |
| T-1 | Handbook §10–§11 (exam map, reading list) |
| T-0 | Rest; light re-read of the eight cases |

## 7.F Case corridor cross-reference

The ten cases are mapped to the laboratory exercises, the handbook
deep-dive sections, and the mock exam sections. The cross-reference
is intended to help a candidate see where their weaknesses sit and
to remediate before the defence.

| Case | Corridor | Handbook § | Lab ex. | Mock exam § |
|---|---|---|---|---|
| CP-CASE-01 | PASA (ZA) | §4.1, §5.1, §9.4 | L-03 | §5.A.03 |
| CP-CASE-02 | SWIFT (ZA→US) | §4.2, §5.4, §9.6 | L-11 | §6.B.04 |
| CP-CASE-03 | TARGET2 (EUR) | §4.3, §5.2, §9.8 | L-04 | §5.A.08 |
| CP-CASE-04 | Bridge (stablecoin) | §4.4, §5.3, §9.13 | L-10 | §6.B.08 |
| CP-CASE-05 | PASA (ZA, FNB) | §4.4, §5.5, §9.15 | L-14 | §6.B.12 |
| CP-CASE-06 | Multi-region failover | §4.2, §5.4, §9.11 | L-13 | §6.B.10 |
| CP-CASE-07 | SWIFT settled-not-visible | §4.2, §5.4, §9.9 | L-12 | §6.B.11 |
| CP-CASE-08 | Hub-node gap | §4.4, §5.1, §9.14 | L-05 | §5.A.26 |
| CP-CASE-09 | Persona expiry | §4.5, §5.1, §9.2 | L-02 | §5.A.18 |
| CP-CASE-10 | Audit replay | §4.2, §5.5, §9.12 | L-15 | §5.A.30 |

## 7.F.1 Case corridor cross-reference narrative

The cross-reference is intended to be read from the weakest column
of a candidate's practice record. A candidate who has low laboratory
scores on L-03 should anticipate CP-CASE-01 on the defence day and
rehearse the replay discipline accordingly. A candidate whose
handbook quiz scores on §4.3 are weak should rehearse CP-CASE-03
and the OmniView drift discipline in particular. The sovereign
posture is to identify weakness and remediate before the defence
day, not during it.

The faculty counter-signatory maintains a candidate-level matrix of
remedial recommendations for every candidate on cohort. The matrix
is reviewed at the weekly faculty board and is updated at the close
of every laboratory session and mock exam sitting.

## 7.G Candidate preparation checklist

The candidate prepares for the case defence by executing the
following checklist in the ten sovereign business days before the
sitting:

- [ ] Re-read the handbook cover-to-cover.
- [ ] Re-execute the ten laboratory exercises.
- [ ] Re-execute the mock exam under a timed sitting.
- [ ] Read the panel FAQ (§7.B).
- [ ] Read the moderator calibration transcripts (§7.C).
- [ ] Read the panel reading schedule (§7.E).
- [ ] Rehearse the opening sovereign posture aloud for each case.
- [ ] Lodge any conflict of interest with the Sovereign
  Examinations Board.
- [ ] Register the defence date in the Honour Ledger.
- [ ] Arrive at the defence venue one sovereign hour before the
  scheduled start.

## 7.H Audit observation protocol

Where a sovereign regulator observer (FSCA, SARB, BaFin, OCC, FED,
MAS, FCA) is attached to a case defence, the following protocol
applies. This protocol is itself examined under Case CP-CASE-10,
and candidates are expected to be able to narrate it.

1. **Attachment.** The regulator attaches as a CC-only observer
   in the Sentinel case. The Sentinel state transitions to
   `CASE_REGULATOR_OBSERVING`.
2. **Silence.** The observer remains silent for the duration of
   the defence. The observer may not prompt, probe, or instruct.
3. **Counter-signature.** The observer does not counter-sign the
   defence outcome. The counter-signature authority rests with the
   panel.
4. **Post-defence.** The observer receives the recording, the
   transcript, and the panel counter-signature through the
   sovereign observer channel within five sovereign business days.
5. **Comment window.** The observer may submit a written comment
   within fifteen sovereign business days. The comment is
   LICK-signed, anchored on KoreChain, and appended to the case
   dossier.
6. **No instruction.** The observer may not instruct the outcome.
   A case defence that is re-opened at observer instruction is a
   sovereign doctrinal breach and is referred to the Sovereign
   Assessment Authority.

## 7.H.1 Observer comment adjudication

Where a regulator observer submits a post-defence written comment,
the comment is routed to the Sovereign Assessment Authority for
adjudication. The adjudication runs under the following discipline:

1. **Receipt.** The comment is LICK-signed on receipt. The Sentinel
   case is re-opened as `CASE_REGULATOR_POST_COMMENT`.
2. **Review.** The faculty counter-signatory and the chair of the
   Sovereign Assessment Authority review the comment jointly. Any
   finding that bears on the candidate's outcome is escalated to
   the Board.
3. **Response.** A written response is composed within ten
   sovereign business days. The response is LICK-signed, anchored
   on KoreChain, and mirrored to the observer through the sovereign
   observer channel.
4. **Amendment.** Where the adjudication determines that a
   candidate outcome requires amendment, the Honour Ledger records
   both the original outcome and the amended outcome; no record is
   mutated in place.
5. **Closure.** The Sentinel case closes as
   `CASE_REGULATOR_POST_COMMENT_CLOSED`.

## 7.I Post-defence candidate care

Every candidate receives the following care package from the
Academy within three sovereign business days of the defence:

- A private meeting with the faculty counter-signatory to walk
  through the feedback envelope.
- A recommended development path (additional laboratory hours,
  additional reading, additional case rehearsal).
- A sovereign rest period of at least seventy-two hours before
  any follow-on credential work.
- Where relevant, a referral to the Sovereign Well-being Desk for
  candidates who have sat under adversarial panel pressure.

Candidate care is a sovereign duty; the Kore Nation does not
regard the credential as severed from the person who sits for it.

## 7.J Panel training & recertification

Panel signatories are themselves recertified every eighteen
sovereign months. The recertification pathway comprises:

1. **Observation.** Each panel signatory observes two defences as
   a silent observer.
2. **Calibration.** Each panel signatory sits a calibration
   sitting, comprising a paper section and a case defence
   simulation, graded against the published moderator transcripts.
3. **Counter-signature review.** The chair of the Sovereign
   Assessment Authority reviews the signatory's last twelve
   counter-signatures for consistency with the rubric.
4. **Outcome.** The signatory is either recertified, placed on a
   remediation plan, or retired from the panel roster.

The training pathway for new signatories is twice as intensive —
four observations, two calibration sittings, and a mentor pairing
on the first four live defences. No signatory counter-signs an
outcome before their training pathway has closed.

## 7.K Case register & versioning

The ten cases are versioned under the Sovereign Examinations
Board. Each case carries a version tag (e.g. `CP-CASE-01.v3`) and
a change-log entry. A new version is published when the underlying
doctrine shifts — for example, a new GBCC per-bank override, a
new Sentinel state, a new APO transition gate. The published
version for any sitting is the version in force at the sitting
date; the candidate is briefed on the version in the defence
pre-brief.

The change log for the current cohort is maintained under the
Kore Academy faculty board. A candidate may request the change
log for the sitting they face, and the faculty board must provide
it within three sovereign business days.

## 8. Closing Statement

This case book is the final sovereign instrument of the Core
Platform Practitioner credential. A candidate who acquits all ten
cases, and the composite defence drill where invited, has
demonstrated that they can narrate the Kore Nation in sovereign
prose under panel pressure — and that is the definition of
readiness for the credential.

The case book is administered by the Sovereign Examinations Board
under Kore Collective (Pty) Ltd, registration 2020/118214/07, and
is reviewed annually by the Kore Academy faculty board and the
Sovereign Assessment Authority. The standing orders, the FAQ, the
moderator calibration transcripts, the audit observation protocol,
and the candidate care programme are all reviewed as part of that
annual cycle.

The Honour Ledger carries the outcome of every defence; the
KoreChain anchor carries the recording and the counter-signature;
and the Bond of Honour, countersigned at enrolment, binds the
candidate to the sovereign standard they have just been examined
against. That is the architecture of the credential.
