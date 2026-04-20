# Kore Academy — Core Platform — Associate (KN-A-CP) — Case Scenarios

## 1. Abstract

This casebook is the sovereign institutional set of defence
scenarios prepared for the viva component of the Kore Academy Core
Platform Associate credential. The viva is a 20% weighted sitting
(within the aggregate 100% assessment: the headline weighting is
60% written / 30% lab / 10% viva; the casebook carries the full
viva component plus a consolidated composite drill referenced in
the instructor guide). Candidates defend their sovereign conduct
against a panel of examiners on cases drawn directly from
production operating doctrine.

The casebook is authored from the production codebase and
sovereign operating doctrine of the Kore Nation. Each case is a
stylised but faithful rendering of an actual class of operating
event: a fail-closed admission denial, a stalled hub node, a
`FROZEN (12)` envelope under external authority, a cross-corridor
re-routing attempt, an active-active failover, a sanctions
interlock, a KoreChain anchor failure, a LICK key rotation, a
break-glass drill, and an Omnivision drift. Candidates must
defend the correct sovereign response for each.

## 2. Sovereign Pillars

1. **Defence by doctrine.** Candidates defend from doctrine, not
   from improvisation. Every answer traces to the handbook or the
   codebase.
2. **Evidence discipline.** No defence without cited evidence.
   Evidence is the currency of the viva.
3. **Fail-closed bias.** Under doubt, the defending candidate
   admits that the default is deny.
4. **Orthogonal axes.** `TransactionState`, `SentinelState`, and
   `ApoState` are kept rigorously orthogonal in the defence.
5. **Regulatory anchoring.** ISO 20022 CBPR+, SWIFT CSCF,
   FATF Rec 16, PSD2/3, and BIS PFMI are cited directly.
6. **Bond of Honour.** The viva is conducted under full Bond
   discipline; no improvisation under pretence.
7. **Language.** Third-person sovereign institutional English,
   present tense, British spelling.

## 3. Case Defence Format

### 3.1 Viva structure

- Duration: 45 minutes per candidate.
- Panel: three examiners from the Core Platform chamber.
- Chair: Academy Registrar or delegate.
- Observer: one Bond of Honour officer, silent.
- Case brief is handed to the candidate 10 minutes before the
  viva.
- Candidate opens with a 2-minute sovereign narrative.
- Panel questions for 30 minutes.
- Candidate closes with a 3-minute doctrinal statement.

### 3.2 Examiner roles

- **Examiner 1 (Doctrine).** Tests alignment to handbook pillars
  and the sovereign operating doctrine.
- **Examiner 2 (Codebase).** Tests alignment to the production
  codebase — named components, real enums, real tables.
- **Examiner 3 (Regulatory).** Tests alignment to regulatory
  anchors and the sovereign interpretation.

### 3.3 Candidate's stance

The candidate defends in the third person where possible.
First-person defensive phrases ("I would…") lose marks; the
candidate is examined on what the sovereign doctrine requires of
any operator, not on personal preference.

### 3.4 Evidence expected

Each defence requires the candidate to cite, by name, at least:

- One named subsystem per sovereign act.
- One enum transition (if applicable).
- One evidence artefact (envelope, receipt, case file).
- One regulatory anchor.
- One doctrinal statement (from the handbook pillars).

### 3.5 Prohibited defence patterns

- "It would depend…" without identifying the deciding factor.
- "In practice we…" without citing the handbook.
- "The framework lets you…" — doctrine is not a framework
  choice.
- Ad-hoc sovereign language not attested in the handbook.
- Blaming a subsystem without proposing the corrective response.

## 4. Cases

### 4.1 Case C-01 — Fail-closed admission denial

**Case ID.** C-01.

**Scenario.** At 08:57 UTC, a sovereign client submits a
SWIFT ZAR→GBP credit transfer envelope on corridor `ZA-GB` for
ZAR 25,000,000. The workstation's clock is 7 minutes fast
against NTP. The envelope carries a valid LICK signature
(correct `kid`, correct HMAC over the canonical body) but the
`X-LICK-Timestamp` header is 7 minutes in the future. The
gateway's `FailClosedInterceptor` is registered at position
zero; the `LickHmacVerifier` admits the signature; the
`ReplayDefence` interceptor checks the timestamp window
(5 minutes) and finds the envelope out-of-window. The gateway
emits a 401 response with `policy.denied` and
`reason=timestamp.stale`. The candidate is the operator of
the sovereign client and is asked to defend the sovereign
response.

**Candidate brief.** Defend the denial. Explain the
sovereign rationale, the codebase subsystem that performed
the check, the evidence deposited in the candidate's store,
and the remediation the candidate must perform before
re-submitting. Cite a regulatory anchor.

**Panel brief.** Panel expects the candidate to name
`FailClosedInterceptor`, `LickHmacVerifier`, and
`ReplayDefence`; to cite the 5-minute window as the
sovereign tolerance; to cite PSD2 SCA dynamic-linking as the
regulatory anchor on replay defence; to explain NTP sync as
the corrective action; and to correctly identify that no
`TransactionState` transition occurred because the envelope
never reached `CREATED (0)`.

**Model defence path.**

1. Identify the envelope state: not admitted; no UETR
   registered; no orchestration plan.
2. Identify the defending subsystem: `ReplayDefence`
   inside the gateway.
3. Identify the doctrinal pillar: fail-closed ingress.
4. Identify the regulatory anchor: PSD2 SCA; BIS PFMI P17.
5. Identify the evidence deposited: the admission attempt
   trace, the denial response, the KorePulse back-pressure
   signal.
6. Identify the corrective action: NTP-sync the workstation;
   re-sign the envelope with a fresh timestamp; resubmit.
7. Identify the Sentinel state: no case opened by default
   (a single stale timestamp is not an escalation trigger);
   repeated stale timestamps open `CASE_OPEN`.
8. Identify the Bond of Honour posture: no breach; the
   sovereign discipline absorbed the drift.

**Failure modes.**

- Candidate concedes the admission was an error of the
  gateway.
- Candidate proposes to bypass the replay window.
- Candidate conflates the timestamp with the UETR.

**Rubric.**

| Dimension | Weight |
|-----------|-------:|
| Named subsystem correct | 20% |
| Enum transitions correct | 15% |
| Evidence named | 15% |
| Regulatory anchor cited | 15% |
| Corrective action correct | 15% |
| Doctrinal alignment | 10% |
| Prose discipline | 10% |

### 4.2 Case C-02 — Stalled hub node

**Case ID.** C-02.

**Scenario.** At 09:15 UTC, a sovereign client submits a
SWIFT ZAR→EUR credit transfer on corridor `ZA-EU` for
ZAR 10,000,000. The envelope is admitted by the gateway at
09:15:01. The orchestrator plans at 09:15:02. RailSync
dispatches at 09:15:03, emitting a PACS.008 envelope onto the
SWIFT rail. The `HubNodeConnector` probes the hub node at
09:15:30; the probe times out. Sentinel opens `CASE_OPEN` at
09:15:35. The receipt-timeout threshold (60 seconds) elapses
at 09:16:03; Sentinel escalates to `CASE_ELEVATED`. At
09:18:00 the hub node recovers; the rail receipt arrives.
The candidate is the Reliability chamber operator on duty.

**Candidate brief.** Defend the sovereign response from the
moment of dispatch to the moment of settlement. Name every
subsystem that acted. State the `TransactionState` at each
moment. State the `SentinelState` at each moment. State the
`ApoState` of the originating compartment at each moment.

**Panel brief.** Panel expects the candidate to narrate:

- At 09:15:01, `TransactionState=CREATED (0)`,
  `ApoState=DEPENDABLE (1)` (the compartment is dependable
  for the full amount).
- At 09:15:02, `TransactionState=PENDING (1)`.
- At 09:15:02.5, `TransactionState=VALIDATED (2)`.
- At 09:15:03, `TransactionState=IN_PROGRESS (4)` (the
  envelope is on the rail).
- At 09:15:30, hub node probe times out.
- At 09:15:35, `SentinelState=CASE_OPEN`.
- At 09:16:03, `TransactionState=STALLED (10)` would
  transition if escalation threshold is crossed; under
  doctrine, the stall may be absorbed during the
  adjudication window (see doctrine).
- At 09:16:04, `SentinelState=CASE_ELEVATED`.
- At 09:18:00, hub node recovers; rail receipt arrives;
  `TransactionState=ACKNOWLEDGED (6)` at 09:18:01;
  `SETTLED (7)` at 09:18:02 on settlement confirmation.
- `ApoState` promotes to `AVAILABLE (2)` then `SPENDABLE (3)`.

**Model defence path.**

1. Identify the dispatching subsystem: `RailDispatcher` plus
   the rail-specific adapter (SWIFT adapter).
2. Identify the probing subsystem: `HubNodeConnector`.
3. Identify the case-opening subsystem: `SentinelEscalator`.
4. Identify the recovery subsystem: `HubNodeConnector` on
   recovery; the rail-specific receipt handler.
5. Identify the evidence deposited: admission, plan,
   dispatch, probe timeouts, Sentinel case file, receipt
   ingestion, settlement confirmation, APO promotions,
   KoreChain anchors.
6. Identify the regulatory anchor: BIS PFMI P17
   (operational risk); FATF Rec 16 (attribution).
7. Identify the doctrinal pillar: rail-aware orchestration;
   evidence brokerage.

**Failure modes.**

- Candidate claims the stall is a failure of the orchestrator.
- Candidate claims the APO compartment should be
  `SPENDABLE (3)` before the rail receipt.
- Candidate conflates `STALLED (10)` (TransactionState) with
  `CASE_ELEVATED` (SentinelState).

**Rubric.** As per §4.1.

### 4.3 Case C-03 — FROZEN with external authority

**Case ID.** C-03.

**Scenario.** At 10:30 UTC, the financial intelligence
regulator of the originator's jurisdiction issues a sovereign
`FROZEN` instruction against a UETR that is at
`TransactionState=IN_PROGRESS (4)` on a corridor-ZA-GB SWIFT
envelope. The instruction is received through the sovereign
regulator channel and is countersigned by the Bond Court. The
envelope is at rail; the counterparty has not yet
acknowledged.

**Candidate brief.** Defend the sovereign response. Narrate
the freeze, the subsystems that act, the evidence sealed,
the posture of the rail counterparty, and the conditions
under which the freeze may be lifted. Cite the regulatory
anchor.

**Panel brief.** Panel expects the candidate to name the
Bond Court, `SentinelEscalator`, `SubmissionSigner` (for the
freeze instruction), `EvidenceAnchorer` (for the seal), and
the KoreChain anchor. The panel expects the candidate to
state `TransactionState=FROZEN (12)` and
`SentinelState=CASE_SEALED` once the freeze is bonded.

**Model defence path.**

1. Identify the authorising body: Bond Court, upon receipt of
   regulator instruction.
2. Identify the freeze act: `TransactionState` set to
   `FROZEN (12)`; the envelope is sealed.
3. Identify the counterparty posture: if the rail has already
   received the envelope, the counterparty is notified via a
   sovereign cancellation message (if the rail supports it);
   if not, the envelope is deferred.
4. Identify the evidence: the regulator's instruction, the
   Bond Court minute, the seal, the KoreChain anchor.
5. Identify the lift condition: only a counter-instruction
   from the external authority lifts `FROZEN (12)`; the
   sovereign platform never self-lifts.
6. Identify the regulatory anchor: FATF Rec 16; SWIFT CSCF
   controls; local financial intelligence regulatory regime
   (for example, South African Financial Intelligence Centre
   Act).
7. Identify the doctrinal pillar: sovereign authority is
   external; the platform is fiduciary.

**Failure modes.**

- Candidate claims the platform may self-lift.
- Candidate conflates `FROZEN (12)` with `CANCELLED (8)`.
- Candidate names a fabricated `LEGAL_HOLD` state.

**Rubric.** As per §4.1.

### 4.4 Case C-04 — Cross-corridor rerouting attempt

**Case ID.** C-04.

**Scenario.** A Reliability chamber operator, under time
pressure, attempts to re-route an envelope admitted on
corridor `ZA-GB` to corridor `ZA-EU` by writing to the
orchestration plan table directly through the back-office
console. The attempt is detected by Omnivision UV at the next
reconciliation epoch.

**Candidate brief.** Defend the sovereign response. Name the
detection subsystem, the escalation, the Honour Ledger
response, and the doctrinal lesson.

**Panel brief.** Panel expects `OmnivisionUV`,
`SentinelEscalator`, `HonourLedger`, and the Bond Court as
named actors. The panel expects the candidate to state that
ad-hoc SQL on gateway tables is a Bond of Honour breach and
that the correct response is rollback via a recovery
envelope and Honour Ledger review of the operator persona.

**Model defence path.**

1. Identify the breach: ad-hoc SQL violates the gateway
   invariant (lab runbook §7).
2. Identify the detection: `OmnivisionUV` reconciles the
   `gw_policy_decision` row against the `orch_plan` row and
   flags the divergence.
3. Identify the escalation: `CASE_ELEVATED` on Sentinel;
   the Honour Ledger opens a review row.
4. Identify the remediation: rollback via recovery envelope;
   the original envelope is either re-issued correctly on
   `ZA-GB` or cancelled under the compensation path.
5. Identify the doctrinal pillar: the corridor manifest is
   the authority.
6. Identify the regulatory anchor: BIS PFMI P3 (risk
   framework); SWIFT CSCF controls.

**Failure modes.**

- Candidate defends the re-routing as expedient.
- Candidate blames the console tool rather than the operator.
- Candidate fails to name the Honour Ledger.

**Rubric.** As per §4.1.

### 4.5 Case C-05 — Active-active regional failover under load

**Case ID.** C-05.

**Scenario.** At 11:45 UTC, the primary region (`akskoreneet`
in `northeurope`) is marked degraded by the Azure Traffic
Manager sovereign health-probe. The secondary region
(`westeurope`) takes ingress. There are 2,847 in-flight
envelopes on the primary at the moment of failover.

**Candidate brief.** Defend the sovereign response from the
moment of probe failure to the moment of region recovery.
Name every subsystem. State the `TransactionState` cohort
distribution. Identify the risks and their mitigations.

**Panel brief.** Panel expects `ActiveActiveTopology`,
`ActiveActiveDrain`, `TrafficManagerProbe`,
`SentinelEscalator`, and `OmnivisionUV`. The panel expects
the candidate to name the `CASE_OPEN` per envelope and
`CASE_ELEVATED` on the region switch.

**Model defence path.**

1. Identify the probe: `TrafficManagerProbe`.
2. Identify the drain: `ActiveActiveDrain` drains in-flight
   envelopes; new ingress shifts to secondary.
3. Identify the cohort: envelopes at `IN_PROGRESS (4)` remain
   on the rail; envelopes at `PENDING (1)` or earlier may
   need re-issue if compensation triggers; envelopes at
   `ACKNOWLEDGED (6)` continue to `SETTLED (7)`.
4. Identify the Sentinel posture: `CASE_OPEN` per drained
   envelope; `CASE_ELEVATED` on the region itself.
5. Identify the KoreChain evidence: anchor of the failover
   event; anchor of each envelope's trajectory.
6. Identify the doctrinal pillar: active-active AKS posture;
   no sovereign region is a single point of failure.
7. Identify the regulatory anchor: BIS PFMI P17; SWIFT CSCF
   6.x availability controls.

**Failure modes.**

- Candidate claims all envelopes are `CANCELLED (8)`.
- Candidate claims the secondary region is a cold standby.
- Candidate fails to name the drain subsystem.

**Rubric.** As per §4.1.

### 4.6 Case C-06 — Sanctions interlock trip

**Case ID.** C-06.

**Scenario.** A corporate treasury client submits a
PACS.008 envelope on corridor `ZA-GB` for ZAR 500,000,000.
The beneficiary institution BIC is matched against a
sovereign sanctions list by the `SanctionsScreen` at gateway
admission. The match returns a positive hit. The gateway
denies admission.

**Candidate brief.** Defend the sovereign response. Name the
subsystem, cite the regulatory anchor, identify the
evidence, and state the operator's escalation path.

**Panel brief.** Panel expects `SanctionsScreen`,
`FailClosedInterceptor`, `SentinelEscalator`,
`HonourLedger`. The panel expects the candidate to state
that no `TransactionState` transition occurred (envelope
refused at ingress) and that `SentinelState=CASE_ELEVATED`
is the doctrinal tier for sanctions.

**Model defence path.**

1. Identify the screening subsystem: `SanctionsScreen`.
2. Identify the denial path: `policy.denied` with
   `reason=sanctions`.
3. Identify the Sentinel tier: `CASE_ELEVATED`.
4. Identify the operator's escalation: Compliance chamber;
   no retry.
5. Identify the regulatory anchor: FATF Rec 6 (targeted
   financial sanctions), Rec 16 (travel rule), EU
   sanctions regulations, UK OFSI, US OFAC.
6. Identify the doctrinal pillar: fail-closed ingress; no
   bypass.

**Failure modes.**

- Candidate proposes to retry.
- Candidate proposes to ask the client for an alternative
  beneficiary without Compliance chamber involvement.
- Candidate fails to cite the regulatory anchor.

**Rubric.** As per §4.1.

### 4.7 Case C-07 — KoreChain anchor failure

**Case ID.** C-07.

**Scenario.** A sealed evidence bundle fails to anchor on
KoreChain due to a validator quorum loss on the sovereign
chain. The sealing occurred at 13:00 UTC; by 13:05 the
anchor has not confirmed. The evidence is for a
`SETTLED (7)` envelope.

**Candidate brief.** Defend the sovereign response. Name the
retry posture, the case opened, and the eventual recovery.

**Panel brief.** Panel expects `EvidenceAnchorer`,
`KoreChainValidator`, `SentinelEscalator`, `OmnivisionUV`,
`EvidenceBroker`. The panel expects the candidate to state
that settlement proceeds and that the anchor retries on
back-off; after 15 minutes, Sentinel escalates to
`CASE_ELEVATED`; Reliability chamber adjudicates.

**Model defence path.**

1. Identify the anchor subsystem: `EvidenceAnchorer`.
2. Identify the retry posture: exponential back-off;
   ceiling 15 minutes.
3. Identify the case opening: `CASE_OPEN` on first failure;
   `CASE_ELEVATED` after 15 minutes.
4. Identify the settlement posture: `SETTLED (7)` is not
   blocked by anchor failure; the anchor is a retention
   obligation, not a settlement precondition.
5. Identify the corrective action: Reliability chamber
   investigates the chain node; if quorum is recovered, the
   anchor retries; if quorum is not recovered, the anchor
   lands in a subsequent epoch and UV reconciles.
6. Identify the regulatory anchor: BIS PFMI P23
   (disclosure); sovereign memory doctrine.
7. Identify the doctrinal pillar: evidence is retention;
   settlement is atomic.

**Failure modes.**

- Candidate claims settlement is rolled back.
- Candidate claims the anchor is optional.
- Candidate fails to distinguish evidence from settlement.

**Rubric.** As per §4.1.

### 4.8 Case C-08 — LICK key rotation grace window

**Case ID.** C-08.

**Scenario.** A LICK key family is rotated at 12:00 UTC. A
sovereign client signs an envelope with the old family at
12:15 UTC (within the 30-minute grace window) and another
envelope with the old family at 12:45 UTC (outside the
grace window).

**Candidate brief.** Defend the sovereign response to both
envelopes. Name the registry, the verification subsystem,
and the grace window posture.

**Panel brief.** Panel expects `KeyFamilyRegistry`,
`LickHmacVerifier`, `KeyRotator`, `SentinelEscalator`. The
panel expects the candidate to state that the first
envelope admits (the old family remains valid within the
grace window) and the second denies with
`reason=lick.kid_retired`.

**Model defence path.**

1. Identify the registry: `KeyFamilyRegistry`.
2. Identify the grace window: 30 minutes (default).
3. Identify the verification subsystem: `LickHmacVerifier`.
4. Identify the posture at 12:15: admitted.
5. Identify the posture at 12:45: denied with
   `reason=lick.kid_retired`.
6. Identify the SDK responsibility: the sovereign client SDK
   subscribes to the registry and picks up the new family
   automatically.
7. Identify the doctrinal pillar: rotation is a sovereign
   posture; clients are observers of the registry.

**Failure modes.**

- Candidate claims the grace window is a client-side
  configuration.
- Candidate claims the old family is retired instantly.
- Candidate proposes to sign with both the old and new
  families to bridge.

**Rubric.** As per §4.1.

### 4.9 Case C-09 — Break-glass drill

**Case ID.** C-09.

**Scenario.** The Reliability chamber rehearses
`drill-bg-01` at 14:00 UTC. Five Board of Reliability
members are on call; the chamber obtains 3-of-5 signatures
in 7 minutes. The break-glass is invoked against a
deliberately-stalled sandbox envelope.

**Candidate brief.** Defend the drill's doctrinal
legitimacy. Name the subsystems, the quorum, the ledger,
the Sentinel posture, and the evidence deposited.

**Panel brief.** Panel expects `BreakGlassCoordinator`,
`ReplayLedger`, `SentinelEscalator`, `EvidenceAnchorer`.
The panel expects the candidate to state that the quorum
is 3-of-5 by default, that the `ReplayLedger` row carries
the witness set, and that `SentinelState=CASE_ELEVATED` is
the doctrinal tier for every break-glass (drilled or
otherwise).

**Model defence path.**

1. Identify the coordinator: `BreakGlassCoordinator`.
2. Identify the quorum: 3-of-5 (default for `drill-bg-01`).
3. Identify the ledger row: `ReplayLedger` with the
   witness set and justification `"drill"`.
4. Identify the Sentinel posture: `CASE_ELEVATED`.
5. Identify the evidence: the ledger row, the Sentinel
   case, the KoreChain anchor.
6. Identify the doctrinal justification: drills rehearse
   the quorum and the interlock.
7. Identify the regulatory anchor: BIS PFMI P17;
   sovereign operating discipline.

**Failure modes.**

- Candidate claims a drill does not require quorum.
- Candidate claims no Sentinel case is opened.
- Candidate claims no ledger row is written.

**Rubric.** As per §4.1.

### 4.10 Case C-10 — Omnivision drift at end-of-day

**Case ID.** C-10.

**Scenario.** Omnivision UV detects a residual drift on a
single UETR at end-of-day. The drift is a missing KoreChain
anchor for a settlement event.

**Candidate brief.** Defend the sovereign response. Name the
drift plane, the escalation, the re-anchoring posture, and
the closeout.

**Panel brief.** Panel expects `OmnivisionUV`,
`EvidenceAnchorer`, `SentinelEscalator`, the Reliability
chamber, the Bond Court (if the drift is attributable to
breach), and the KoreChain validator set.

**Model defence path.**

1. Identify the drift detection: `OmnivisionUV`.
2. Identify the escalation: `CASE_OPEN`; elevation only on
   persistent drift.
3. Identify the re-anchor: the recovery envelope triggers
   the `EvidenceAnchorer` to re-anchor.
4. Identify the closeout: UV reconciles on the next epoch;
   zero drift is restored.
5. Identify the Bond Court role: if the drift is caused by
   operator breach, the Honour Ledger opens a review row.
6. Identify the doctrinal pillar: zero material drift at
   end-of-day.
7. Identify the regulatory anchor: BIS PFMI P23; sovereign
   memory.

**Failure modes.**

- Candidate claims UV is a reporting tool only.
- Candidate claims drift is acceptable if below 1%.
- Candidate fails to name the re-anchor.

**Rubric.** As per §4.1.

## 5. Composite Defence Drill

The composite drill is administered to candidates advancing from
Associate to Practitioner (not to Associate candidates at their
first sitting). It is referenced here for completeness and is
detailed in the instructor guide.

### 5.1 Structure

The composite drill is a single 90-minute sitting composed of
four cases (C-01, C-03, C-06, C-10) woven into a single
sovereign narrative: a corporate treasury customer is subject
to a sanctions interlock (C-06), retries with a mis-bound
clock (C-01), is later subject to a FROZEN instruction on a
separate UETR (C-03), and then UV detects a drift on the
sealed evidence (C-10). The candidate must defend the
sovereign response to all four in a single extended viva.

### 5.2 Panel composition

Four examiners plus the Academy Registrar chair; a Board of
Reliability observer; a Bond of Honour officer. Duration 90
minutes.

### 5.3 Scoring

The composite drill is scored out of 100:

- Narrative coherence: 25
- Subsystem naming: 25
- Regulatory anchoring: 20
- Doctrinal alignment: 20
- Prose discipline: 10

### 5.4 Gate

A pass on the composite drill is a precondition for
Practitioner candidacy. It is not a gate for Associate
certification; however, an Associate candidate who sits
the composite voluntarily and passes at the distinction band
is recorded on the Honour Ledger with commendation.

## 6. Evidentiary Recording & Retention

### 6.1 What is recorded

- A full audio recording of the viva.
- The written brief handed to the candidate.
- The candidate's sovereign narrative (opening and closing
  statements).
- The panel's questions.
- The panel's marks with rubric breakdown.
- A sealed evidence bundle anchored to KoreChain.

### 6.2 Retention

Seven years, per the sovereign data-governance policy.

### 6.3 Access

- The candidate: on request, once per cohort.
- The Board of Examiners: full access.
- The Bond Court: on request, indefinitely.
- External regulators: on sovereign warrant.

### 6.4 Anonymisation

Where a case bundle is used for teaching purposes in
subsequent cohorts, the candidate's identifying details are
anonymised; the sovereign narrative is preserved.

## 7. Closing Statement

The casebook is the sovereign record of how the Associate
defends conduct against the Kore Nation's production operating
doctrine. A candidate who defends cleanly, citing named
subsystems, real enum transitions, evidence artefacts, and
regulatory anchors, has demonstrated the sovereign literacy
required of an Associate. A candidate who cannot defend
cleanly is invited back to the handbook and the lab.

The viva is conducted under Bond of Honour; the panel sits
under Bond of Honour; the Bond officer observes under Bond
of Honour. There is no sovereign pretence in the viva. The
candidate either knows, or does not; the panel either
identifies the doctrine, or does not; and the record is
anchored to the sovereign chain so that the next cohort may
inherit the discipline.

## 8. Appendix — Additional cases for self-study

The following additional cases are available for self-study
beyond the ten scored cases. They are not included in the
viva but are representative.

### 8.1 C-11 — Rate-limit breach in a retry storm

A sovereign client under a network fault retries 128 times in
15 seconds, tripping the rate limit. The candidate defends
the throttle, names `RateLimiter`, cites the KorePulse
back-pressure signal, and identifies the correct remediation
(exponential back-off in the SDK; Reliability review of the
client configuration).

### 8.2 C-12 — Corridor manifest mid-flight reload

A manifest reload occurs during a stream of ingressing
envelopes. The candidate defends the sovereign response:
in-flight envelopes are bound by the manifest version
captured on their `gw_policy_decision` row; newly-ingressing
envelopes see the new manifest; Sentinel opens no case;
observability records the reload.

### 8.3 C-13 — CBPR+ validation drift

A client's PACS.008 emission drifts from CBPR+ because a
required intermediary chain field is unpopulated. The
candidate defends the orchestrator's refusal, names the
`EvidenceBroker`, cites the CBPR+ usage guideline, and
identifies the correct remediation (populate the field;
re-submit).

### 8.4 C-14 — Replay with sovereign witness

An operations engineer proposes a replay of a failed
envelope under sovereign witness. The candidate defends the
`ReplayLedger` row, the witness set, and the Sentinel
posture.

### 8.5 C-15 — Honour Ledger review

An operator is subject to an Honour Ledger review following
repeated near-misses. The candidate defends the
proportionate response: counselling, not suspension, unless
breach is attested.

### 8.6 C-16 — PASA node desk crossing evidence

A rail receipt arrives before the PASA node desk crossing is
confirmed. The candidate defends the sovereign discipline:
APO is not promoted to `AVAILABLE (2)` until the hub node
connectivity confirms the crossing.

### 8.7 C-17 — Sovereign regulator observation

A regulator observes a live settlement batch under sovereign
warrant. The candidate defends the observation protocol,
cites BIS PFMI P23, and identifies the read-only scope.

### 8.8 C-18 — KoreID persona tier escalation

A sovereign role asks an operator to act at a tier above
their KorePassport's current AAL. The candidate defends
the refusal, cites NIST SP 800-63-3, and identifies the
correct escalation path (passport re-attestation).

### 8.9 C-19 — Back-pressure from RailSync

RailSync signals back-pressure to the orchestrator. The
candidate defends the orchestrator's admission throttling,
names `RailBackPressureSignal`, and cites the KorePulse
interlock.

### 8.10 C-20 — Break-glass lift of a frozen envelope

A regulator issues a counter-instruction to lift a
`FROZEN (12)` envelope. The candidate defends the sovereign
acceptance of the counter-instruction, the Bond Court
ratification, and the Sentinel closure.

## 9. Appendix — Casebook revision history

| Revision | Date | Summary |
|----------|------|---------|
| 001 | Associate inaugural | Initial authoring per `docs/whitepapers/build/courses/AUTHORING_BRIEF.md` |

Subsequent revisions are ratified by the Board of Examiners
and recorded here. The casebook is a living record; as the
production codebase and regulatory environment evolve, so
the cases evolve.

## 10. Appendix — Panel discipline

Panel examiners are themselves bound by Bond of Honour.
Panel misconduct — leading the candidate, mocking the
candidate, asking out-of-scope questions — is a Bond
breach and is adjudicated by the Academy Registrar.

Panel examiners are expected to:

- Remain silent during the candidate's opening statement.
- Ask precise, doctrinally-anchored questions.
- Allow the candidate to finish each answer before moving
  on.
- Score the rubric independently before conferring.
- Preserve the evidentiary record.

## 11. Appendix — Candidate pre-viva preparation

The candidate is expected to:

- Re-read the handbook §4 (module deep-dive) and §5
  (cross-module flows) the week before.
- Re-work the mock Section B scenarios.
- Practise the opening and closing statements aloud.
- Attend the sovereign viva posture briefing at the
  Academy, which is delivered the day before.
- Arrive 30 minutes before the sitting with a valid
  KorePassport.

## 12. Appendix — Post-viva remediation

For a candidate who does not pass the viva:

- The panel records the dimensions on which the candidate
  fell short.
- The Academy recommends a remediation plan (typically a
  two-week handbook re-read plus a re-sit at the next
  cohort).
- The candidate is invited to the next cohort's viva
  without re-sitting the written or lab components unless
  those also fell short.
- The Honour Ledger is not engaged unless a Bond breach
  occurred during the viva.

## 13. Appendix — Canonical sovereign language for viva

Candidates are expected to use the following canonical
sovereign language in the viva. Deviations are tolerated if
the candidate's phrasing is equivalent; neologisms or
improvisations are marked down.

- "The sovereign posture under doubt is deny."
- "The envelope is admitted" / "the envelope is denied" (never
  "accepted" / "rejected").
- "The compartment is dependable" / "the compartment is
  spendable" (never "locked" / "unlocked").
- "The envelope is dispatched onto the rail."
- "The rail counterparty acknowledges."
- "Settlement is confirmed."
- "Sentinel opens a case at `CASE_OPEN`."
- "The break-glass is invoked by a 3-of-5 quorum of the Board
  of Reliability."
- "The regulator issues a sovereign FROZEN instruction."
- "Omnivision reconciles the drift."
- "Evidence is anchored on KoreChain."

## 14. Appendix — Panel scoring sheets

Each examiner completes a scoring sheet per candidate per
case. The scoring sheet carries:

| Field | Format |
|-------|--------|
| Candidate | Persona reference |
| Case | Case ID |
| Named subsystem | List of subsystems named |
| Enum transitions | List of transitions |
| Evidence | List of evidence artefacts cited |
| Regulatory anchor | Regulatory standards cited |
| Doctrinal pillar | Pillar cited |
| Prose discipline | 0–10 |
| Total | Sum per rubric |
| Examiner remark | Free text |

The scoring sheets are aggregated by the Academy Registrar
into the candidate's viva record and anchored to the
evidence store.

## 15. Appendix — Sovereign viva atmosphere

The viva is conducted in a sovereign examination room at the
Academy. The room is furnished with a panel bench, a
candidate podium, a sovereign observer seat, and a recording
apparatus. The atmosphere is formal but not hostile; the
sovereign posture is that the candidate is being trusted with
a sovereign credential and that the panel's role is to confirm
the trust.

The Academy's aspiration is that candidates leave the viva
with a clear sense of what they know, what they do not, and
where they stand on pathway. The viva is, in that sense, as
much a formative moment as a summative one.

## 16. Appendix — Post-sitting closeout

At the close of each sitting day, the Registrar:

1. Aggregates the scoring sheets.
2. Seals the evidentiary bundles.
3. Anchors the bundles on KoreChain.
4. Transmits the bundles to the Academy evidence store.
5. Posts the cohort's provisional marks to the Board of
   Examiners for ratification.

Ratified marks are communicated to candidates within
14 calendar days.
