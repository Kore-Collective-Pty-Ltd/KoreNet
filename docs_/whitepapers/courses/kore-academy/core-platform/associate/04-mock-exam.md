# Kore Academy — Core Platform — Associate (KN-A-CP) — Mock Examination

## 1. Abstract

This mock examination is the sovereign institutional rehearsal of
the written examination component of the Kore Academy Core Platform
Associate credential (`KN-CM-KA-CP-A-001`). It is authored from the
production codebase and sovereign operating doctrine of the Kore
Nation and is representative of the shape, difficulty, and depth of
the live sitting. Candidates completing the mock with a score at or
above the distinction band (80%) may consider themselves on
pathway to sit the live examination without further remediation.
Candidates completing below the pass band (60%) must revisit the
handbook and lab before sitting.

The mock is presented in four sections: Section A (short-answer),
Section B (scenario), Section C (artefact inspection), and
Section D (doctrinal essay). The live examination follows the same
structure; model answers and mark allocations are set out
section-by-section.

## 2. Sovereign Pillars

1. **No placeholder answers.** Every question is answerable from
   the handbook, syllabus, or codebase; every model answer names
   real components.
2. **APO/TransactionState/SentinelState rigour.** The three state
   machines of the platform are tested severally and in
   combination; confusion between them is a typical failure mode.
3. **Regulatory anchoring.** ISO 20022 CBPR+, SWIFT CSCF,
   FATF Rec 16, PSD2/PSD3, and the BIS PFMI are tested directly.
4. **Fail-closed defaults.** Candidates who admit envelopes
   under doubt fail the corresponding question; the doctrine is
   deny-first.
5. **Bond of Honour.** Invigilation breaches null the sitting.
6. **Evidence discipline.** Every scenario answer must trace back
   to an evidence artefact.
7. **Sovereign language.** Answers are in formal third-person
   British English; first-person informal prose loses marks.

## 3. Examination Instructions

### 3.1 Sitting rules

- Duration: 180 minutes, continuous.
- Venue: Kore Academy sovereign examination centre or approved
  remote sovereign invigilation platform.
- Identity: Candidate presents KorePassport at the `CitizenOnly`
  tier as ID.
- Invigilation: One invigilator per six candidates, recorded.
- Breaks: None permitted.

### 3.2 Allowed material

- Blank paper for working.
- Pen.
- Approved scientific calculator (with no programmable memory).
- No access to the handbook, syllabus, runbook, or open internet.

### 3.3 Mark allocation

| Section | Questions | Marks |
|---------|----------:|------:|
| A — Short-answer | 30 | 60 |
| B — Scenario | 10 | 60 |
| C — Artefact inspection | 6 | 30 |
| D — Doctrinal essay | 3 (choose 2) | 50 |
| **Total** |  | **200** |

### 3.4 Pass thresholds

- Pass: 120 / 200 (60%).
- Distinction: 160 / 200 (80%).
- Mandatory outcome gate: candidates must score at least 50% on
  Section B (scenario) to pass, regardless of aggregate.

### 3.5 Time guidance

| Section | Recommended time |
|---------|-----------------:|
| A | 40 minutes |
| B | 70 minutes |
| C | 30 minutes |
| D | 40 minutes |

## 4. Section A — Short-Answer Questions

Each question is worth 2 marks. Model answers cite concrete
modules, classes, enums, or workflows as required. Candidates are
expected to answer in 3–6 sentences per question.

### 4.1 Q1 — Name the four states of the APO pipeline in order.

**Model answer.** The APO (Available-for-Pay-Out) pipeline
traverses `VISIBLE (0) → DEPENDABLE (1) → AVAILABLE (2) →
SPENDABLE (3)`. The `ApoState` enum is declared in
`RailSync.Module/Services/UniversalVisibilityService.cs`. Promotion
to `AVAILABLE` requires confirmation of PASA rail node-desk
crossing; promotion to `SPENDABLE` requires the final sovereign
acknowledgement.

### 4.2 Q2 — What is the name of the ASP.NET middleware that gates the gateway's ingress?

**Model answer.** The `FailClosedInterceptor`, registered at
position zero in the gateway pipeline, halts any envelope that
does not satisfy the full policy predicate and emits a
`policy.denied` KorePulse signal. Its charter is fail-closed
ingress: nothing passes without a signed envelope.

### 4.3 Q3 — Distinguish `TransactionState` from `SentinelState`.

**Model answer.** `TransactionState` (0..12, `CREATED..FROZEN`),
declared in `Sentinel.Module/Enums/SentinelEnums.cs`, records the
lifecycle of a single transaction. `SentinelState`, declared in
`KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`, records the
tier of a Sentinel case escalation and runs from `CASE_OPEN`
through `ERROR_REQUIRES_HUMAN`. The two enums are orthogonal: a
transaction in `SETTLED (7)` may still be attached to a
`CASE_OPEN` case (for post-settlement review), and vice versa.

### 4.4 Q4 — Define LICK and name its cryptographic primitive.

**Model answer.** LICK is the Kore Nation's sovereign signing
envelope. Every gateway call carries a LICK envelope comprising
the HMAC-SHA256 signature of the canonical body using a
HSM-backed key keyed by `kid`. The envelope is declared in the
`LICK` module; keys live in Azure Key Vault HSM key families
registered in the `KeyFamilyRegistry`.

### 4.5 Q5 — What is a UETR and what is its operational length?

**Model answer.** A UETR is a Unique End-to-End Transaction
Reference, a UUIDv4 propagated across rails and through every
platform subsystem for traceability. The reference form is 36
characters with hyphens; the operational form (for rail framing)
is 32 hex characters without hyphens. UETRs are generated at
admission and are immutable thereafter.

### 4.6 Q6 — Define `GatewayPolicyScope`.

**Model answer.** `GatewayPolicyScope` is the triple
`(entitlement, rail, corridor)` resolved on every gateway admission
by the `EntitlementValidator` from the KoreID persona certificate
and the `SovereignHeader`. Any requested operation whose resolved
scope does not admit it is denied with
`reason=scope.corridor_rail_mismatch` or
`reason=entitlement.denied`.

### 4.7 Q7 — Name the subsystem that signs evidence receipts.

**Model answer.** `EvidenceBroker`. It is the sole authorised
signer of evidence receipts in the platform; signatures carry the
`X-Evidence-Kid` and are anchored on KoreChain for sovereign
memory.

### 4.8 Q8 — What is the `SovereignHeader`?

**Model answer.** The `SovereignHeader` is the signed request
header carrying the persona, device, geographic origin, and
policy hash. It is verified by `HeaderValidator`; omission of the
header returns `policy.denied` with `reason=header.missing`.

### 4.9 Q9 — Define `IdempotencyTicket`.

**Model answer.** An `IdempotencyTicket` is the deterministic
de-duplication handle assigned to each envelope on admission.
Ticket collisions return the original response without creating
a new orchestration plan; the ticket is recorded on
`gw_idempotency` with a 24-hour TTL.

### 4.10 Q10 — Define `SubmissionEnvelope`.

**Model answer.** A `SubmissionEnvelope` is the signed ISO 20022
PACS.008 framing emitted by RailSync onto the chosen rail. It
carries the UETR in the `PmtId/UETR` element and is
CBPR+-conformant.

### 4.11 Q11 — Define `CorridorManifest`.

**Model answer.** A `CorridorManifest` is a YAML-declared bundle
of permitted (jurisdiction, rail, asset-class) triples per
corridor. The `CorridorResolver` consults the manifest on every
gateway admission and on every rail dispatch.

### 4.12 Q12 — Define `BreakGlassProcedure`.

**Model answer.** A `BreakGlassProcedure` is a quorum-gated
override sequence registered with Sentinel. Default quorum is
3-of-5 Board of Reliability signatures. Every breakglass is
recorded on the `ReplayLedger` with the justification and
witness set.

### 4.13 Q13 — Define `ReplayLedger`.

**Model answer.** The `ReplayLedger` is an append-only record of
every replay of a gateway envelope. Each row carries the replay
UUID, the originating UETR, the invoking persona, the
justification, the witness set, and a link to the resulting
Sentinel case.

### 4.14 Q14 — Define `ActiveActiveTopology`.

**Model answer.** The `ActiveActiveTopology` is the Kore Nation's
regional AKS posture: `akskoreneet` clusters serving ingress
simultaneously under an Azure Traffic Manager sovereign health
probe. Region selection is automatic on probe failure.

### 4.15 Q15 — Define `GatewayTelemetry`.

**Model answer.** `GatewayTelemetry` is the OpenTelemetry span set
emitted for every sovereign hop, namespaced `gw.*` at the gateway,
`orch.*` at the orchestrator, `rail.*` at RailSync, and
`vault.*` at KoreVault. Spans carry the UETR as a tag.

### 4.16 Q16 — What does CBPR+ stand for and what does it govern?

**Model answer.** CBPR+ — Cross-Border Payments and Reporting
Plus — is the ISO 20022 usage guideline governing cross-border
SWIFT traffic. The gateway enforces CBPR+ conformance on every
PACS.008 emission.

### 4.17 Q17 — What is the role of PACS.002?

**Model answer.** PACS.002 is the ISO 20022 payment status
report. It carries the rail counterparty's acknowledgement of
receipt; the platform maps `ACCP` to
`TransactionState=ACKNOWLEDGED (6)` and `SETTLED (7)` when the
settlement confirmation follows.

### 4.18 Q18 — Define FATF Recommendation 16.

**Model answer.** FATF Recommendation 16 (the Wire Transfer Rule)
requires originator and beneficiary attribution on every wire
transfer. The Kore Nation enforces a full attribution chain
bound to the LICK envelope and the corridor certificate.

### 4.19 Q19 — What is PSD2 SCA and how is it satisfied on the platform?

**Model answer.** PSD2 Strong Customer Authentication requires
multi-factor authentication plus dynamic linking for certain
payment categories. The Kore Nation satisfies SCA through the
LICK envelope, the KoreID persona certificate, and continuous
behavioural binding (device, geography, cadence).

### 4.20 Q20 — Name three BIS PFMI principles the platform directly anchors on.

**Model answer.** Principle 3 (framework for risk management),
Principle 17 (operational risk), and Principle 23 (disclosure).
Sentinel tier escalation satisfies P3; the Reliability chamber's
monitoring satisfies P17; the evidence chain on KoreChain
satisfies P23.

### 4.21 Q21 — What is the state value for `FROZEN` in `TransactionState`?

**Model answer.** `FROZEN = 12`. It is the sole frozen terminal;
there is no `LEGAL_HOLD` member.

### 4.22 Q22 — Name the Sentinel tier that signals "error — human required".

**Model answer.** `ERROR_REQUIRES_HUMAN` — the terminal tier of
`SentinelState`. It signals that automated handling has been
exhausted and human adjudication is required.

### 4.23 Q23 — Which subsystem confirms PASA rail node-desk crossing?

**Model answer.** `HubNodeConnector` inside RailSync. It probes
hub node connectivity and confirms UETR approval visibility; the
confirmation is the evidence required for the APO promotion to
`AVAILABLE (2)`.

### 4.24 Q24 — What is the retention window for `gw_policy_decision`?

**Model answer.** Seven years. Retention is enforced by the
retention agent under the sovereign data-governance policy.

### 4.25 Q25 — Name the platform's HSM key-family registry.

**Model answer.** `KeyFamilyRegistry`. It lists the active,
next, and retiring key families per environment; candidates for
registration must be FIPS 140-3 validated.

### 4.26 Q26 — What is the default idempotency window in seconds?

**Model answer.** 86,400 seconds (24 hours). Collisions within
the window return the original response; outside the window a
fresh admission is required.

### 4.27 Q27 — Which rail is deterministically chosen for a ZAR→GBP cross-border credit transfer on corridor `ZA-GB`?

**Model answer.** SWIFT, per the canonical
`CorridorManifest` for `ZA-GB` (asset class FIAT). The
`RailDispatcher` is deterministic under the same intent: same
amount, currency, charge-bearer, and corridor → same rail.

### 4.28 Q28 — What is a `SubmissionEnvelope`'s relationship to a `CdtTrfTxInf` block?

**Model answer.** The `CdtTrfTxInf` (Credit Transfer
Transaction Information) block is the transaction-level element
of a PACS.008 message; the `SubmissionEnvelope` wraps the full
PACS.008 body for rail transmission. A `SubmissionEnvelope`
always contains at least one `CdtTrfTxInf`.

### 4.29 Q29 — Name two sovereign defences against replay attacks.

**Model answer.** The 5-minute `X-LICK-Timestamp` window and the
`IdempotencyTicket` store. Either alone would be insufficient;
together they defend the envelope against both stale-ticket and
fresh-ticket replay.

### 4.30 Q30 — What is the sovereign interpretation of "fail closed"?

**Model answer.** The doctrine that, under any doubt or
validation gap, the platform denies the envelope rather than
admitting it. The `FailClosedInterceptor` embodies the doctrine;
it is the first middleware in the gateway pipeline and the
sovereign discipline of the Kore Nation.

## 5. Section B — Scenario Questions

Each scenario carries 6 marks and comprises a 150–300 word
narrative and 3–5 sub-questions. Candidates are expected to answer
in full sentences and to cite concrete subsystems.

### 5.1 S1 — Stalled hub-node in a SWIFT corridor

**Scenario.** A sovereign client submits a SWIFT ZAR→GBP
envelope on corridor `ZA-GB` at 09:00 UTC. The gateway admits;
the orchestrator plans; RailSync dispatches at 09:00:03. At
09:00:45, the rail receipt has not arrived. Sentinel has opened
a `CASE_OPEN` at 09:00:30 per the receipt-timeout policy.

**Sub-questions.**

1. What `TransactionState` value is the envelope at 09:00:30?
   **Model answer.** `IN_PROGRESS (4)`, then escalating to
   `STALLED (10)` if the rail timeout elapses beyond 60 seconds.
2. What Sentinel tier is the case at?
   **Model answer.** `CASE_OPEN`, escalating to
   `CASE_ELEVATED` if the stall persists.
3. What evidence would the `EvidenceBroker` have sealed so far?
   **Model answer.** The admission evidence and the dispatch
   evidence; no rail receipt yet.
4. If the stall persists beyond 5 minutes, what is the doctrinal
   response?
   **Model answer.** The envelope escalates to
   `STALLED (10)` and Sentinel to `CASE_ELEVATED`; the
   Reliability chamber adjudicates with the hub node operator;
   compensation through a refund path may be authorised.
5. What is the role of `HubNodeConnector` in the recovery?
   **Model answer.** It continues to probe the hub node; on
   recovery, the receipt arrives; the envelope transitions to
   `ACKNOWLEDGED (6)` and then to `SETTLED (7)` after
   settlement confirmation.

### 5.2 S2 — Duplicate submission with drifted clock

**Scenario.** A sovereign client re-submits an envelope
10 minutes after the first submission with the same
intent but a fresh UETR. The workstation clock is 6 minutes
fast against NTP.

**Sub-questions.**

1. Does the second envelope collide with the idempotency store?
   **Model answer.** No, because the UETR is fresh. The
   idempotency key is not the UETR alone; it is the envelope
   fingerprint; if the intent fingerprint matches within the
   window, the second is collapsed; if not, it proceeds as a
   fresh envelope.
2. What does the gateway do about the clock drift?
   **Model answer.** The 5-minute `X-LICK-Timestamp` window
   rejects the envelope with `reason=timestamp.stale`.
3. What is the correct remediation?
   **Model answer.** NTP-sync the workstation; re-sign the
   envelope with a fresh timestamp.
4. Is a Sentinel case opened?
   **Model answer.** A case may be opened at `CASE_OPEN` for
   observability; no tier escalation if the client corrects.
5. Which handbook pitfall does this match?
   **Model answer.** Pitfall 15 — Using wall-clock time for
   replay defence (see handbook §20.3).

### 5.3 S3 — Attempted cross-corridor rerouting

**Scenario.** An operator attempts to re-route an envelope
admitted on corridor `ZA-GB` to corridor `ZA-EU` by editing the
orchestration plan directly against the database.

**Sub-questions.**

1. Is the operator permitted to do so?
   **Model answer.** No. Ad-hoc SQL on gateway tables is a
   Bond of Honour breach; the gateway's invariants (see
   lab runbook §7) forbid cross-corridor bleed.
2. What sovereign response is appropriate?
   **Model answer.** Sentinel opens a case at `CASE_ELEVATED`;
   Omnivision UV flags the drift; the operator persona is
   reviewed under the Honour Ledger.
3. How is the attempt detected?
   **Model answer.** UV drift reconciliation detects the
   divergence between the admitted policy decision and the
   orchestration plan; KoreChain anchors expose the drift.
4. What is the remediation?
   **Model answer.** Rollback via the recovery envelope;
   operator persona suspended pending Bond Court review.
5. What is the doctrinal lesson?
   **Model answer.** The corridor manifest is the authority;
   the database is not.

### 5.4 S4 — FROZEN with external authority

**Scenario.** A regulator issues a sovereign FROZEN
instruction against a UETR at 10:00 UTC. The envelope is at
`IN_PROGRESS (4)` at the time.

**Sub-questions.**

1. What is the new `TransactionState`?
   **Model answer.** `FROZEN (12)`, sealed by the regulator's
   external authority evidence.
2. Who authorises the freeze?
   **Model answer.** The Bond Court, upon receipt of the
   regulator's instruction; the freeze is countersigned by
   the Kore Nation's sovereign officer of the Bond.
3. Can the freeze be lifted?
   **Model answer.** Only by the external authority presenting
   a counter-instruction; the sovereign platform never
   self-lifts a `FROZEN (12)` envelope.
4. What Sentinel tier attaches?
   **Model answer.** `CASE_ELEVATED` initially, `CASE_SEALED`
   once the freeze is bonded.
5. What evidence is retained?
   **Model answer.** The regulator's instruction; the Bond
   Court minute; the seal; the KoreChain anchor of all three.

### 5.5 S5 — Sanctions interlock trip

**Scenario.** A counterparty screening hit is returned on a
beneficiary institution at admission.

**Sub-questions.**

1. What is the gateway's response?
   **Model answer.** `policy.denied` with `reason=sanctions`;
   the envelope does not reach the orchestrator.
2. What Sentinel tier is opened?
   **Model answer.** `CASE_ELEVATED`; sanctions interlocks are
   always elevated by doctrine.
3. What is deposited in evidence?
   **Model answer.** The admission attempt, the screening
   service response, the denial, and the Sentinel case.
4. What is the doctrinal language for the denial?
   **Model answer.** "Sovereign sanctions interlock trip."
5. What is the operator's next step?
   **Model answer.** Do not retry; escalate to the Compliance
   chamber; do not attempt to bypass the interlock.

### 5.6 S6 — Orchestrator CBPR+ validation failure

**Scenario.** The `EvidenceBroker` detects a missing intermediary
chain field on an otherwise valid envelope.

**Sub-questions.**

1. What is the orchestrator's response?
   **Model answer.** `VALIDATION_FAILED`; the envelope moves
   to `CANCELLED (8)` via the compensation path.
2. What is deposited in evidence?
   **Model answer.** The admission, the plan, the validation
   report naming the missing field, the cancellation.
3. What is the correct remediation?
   **Model answer.** Re-admit with the intermediary chain
   populated; do not amend in place.
4. What regulatory standard is in play?
   **Model answer.** ISO 20022 CBPR+.
5. What Sentinel tier attaches?
   **Model answer.** `CASE_OPEN`; elevation only if the
   pattern recurs.

### 5.7 S7 — Active-active regional failover under load

**Scenario.** The primary region is marked degraded by the
Traffic Manager probe at peak load.

**Sub-questions.**

1. What happens to in-flight envelopes on the primary?
   **Model answer.** They are drained; new ingress shifts to
   secondary; drained envelopes continue under their admitted
   scope.
2. What `TransactionState` do stalled envelopes escalate to?
   **Model answer.** `STALLED (10)` if the receipt timeout
   elapses; otherwise they continue to `ACKNOWLEDGED (6)`.
3. What Sentinel tier is opened on the failover?
   **Model answer.** `CASE_OPEN` on each drained envelope;
   `CASE_ELEVATED` on the region itself.
4. Who adjudicates the recovery?
   **Model answer.** The Reliability chamber, per the
   region-switch SLA.
5. What is the sovereign posture?
   **Model answer.** No sovereign region is a single point of
   failure; the active-active topology absorbs the failover.

### 5.8 S8 — KoreChain anchor failure

**Scenario.** A KoreChain anchor transaction fails to confirm
for a sealed evidence bundle.

**Sub-questions.**

1. What is the platform's response?
   **Model answer.** The evidence is retried on a back-off
   schedule; Sentinel opens a case at `CASE_OPEN`.
2. Does the anchor failure block `SETTLED (7)`?
   **Model answer.** No; settlement proceeds, but the anchor
   must succeed within the retention window.
3. What is the escalation if the anchor persists failing?
   **Model answer.** `CASE_ELEVATED`; the Reliability chamber
   investigates the chain node.
4. Can evidence be accepted without an anchor?
   **Model answer.** Only temporarily; a permanent absence of
   an anchor is a sovereign breach and triggers an Honour
   Ledger review.
5. What is the canonical recovery?
   **Model answer.** Re-anchor via the recovery envelope;
   Omnivision UV drift reconciliation picks up the residual
   drift; the anchor lands in the next epoch.

### 5.9 S9 — LICK key rotation

**Scenario.** A LICK key family is rotated mid-day; a client
signs with the old family 10 minutes after rotation.

**Sub-questions.**

1. What is the gateway's response?
   **Model answer.** Admits: the old family remains valid
   through the rotation grace window (30 minutes) as
   configured in the `KeyFamilyRegistry`.
2. What happens at the end of the grace window?
   **Model answer.** The old family is retired; the gateway
   denies with `reason=lick.kid_retired`.
3. How does the client discover the new family?
   **Model answer.** The sovereign client SDK subscribes to
   the `KeyFamilyRegistry` and picks up the new family
   automatically.
4. What Sentinel tier attaches?
   **Model answer.** `CASE_OPEN` on any denial during the
   transition window.
5. What is the doctrinal lesson?
   **Model answer.** Key rotation is a sovereign posture;
   clients must observe the registry.

### 5.10 S10 — Break-glass drill

**Scenario.** The Reliability chamber invokes `drill-bg-01` to
rehearse break-glass invocation.

**Sub-questions.**

1. What quorum is required?
   **Model answer.** 3-of-5 Board of Reliability signatures
   (default quorum for `drill-bg-01`).
2. What is recorded on the `ReplayLedger`?
   **Model answer.** The replay record with invoking persona,
   justification, witness set, and the resulting Sentinel
   case.
3. What is the doctrinal justification for a drill?
   **Model answer.** The sovereign posture requires regular
   rehearsal of emergency procedures; drills ensure the
   quorum, the ledger, and the Sentinel interlock work.
4. What Sentinel tier attaches?
   **Model answer.** `CASE_ELEVATED` — every break-glass is
   elevated by doctrine, drilled or otherwise.
5. What is the closeout?
   **Model answer.** The chamber closes the case with a
   written sovereign narrative; the drill is appended to the
   annual reliability review.

## 6. Section C — Artefact Inspection

Each inspection carries 5 marks. Candidates are presented with a
real-shaped envelope fragment and asked to identify errors,
missing fields, or anti-patterns.

### 6.1 I1 — Canonicalisation error

```json
{
  "type": "transfer.initiate",
  "uetr": "0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02",
  "amount_minor": 100000,
  "currency": "zar",
  "charge_bearer": "SHAR",
  "corridor": "corridor:sandbox:ka-cp-a"
}
```

**Errors.** The `currency` field is lower-case; the canonical
form is upper-case `ZAR` per ISO 4217. The envelope will be
rejected by the `Canonicaliser` with a normalisation error.

### 6.2 I2 — Missing `policy_hash`

```json
{
  "type": "transfer.initiate",
  "uetr": "0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02",
  "amount_minor": 100000,
  "currency": "ZAR",
  "corridor": "corridor:sandbox:ka-cp-a"
}
```

**Errors.** The `policy_hash` field is absent. The
`EntitlementValidator` rejects with
`reason=policy_hash.missing`.

### 6.3 I3 — PACS.008 with a missing UETR

```xml
<CdtTrfTxInf>
  <PmtId>
    <EndToEndId>EXAMPLE-001</EndToEndId>
  </PmtId>
  <IntrBkSttlmAmt Ccy="ZAR">1000.00</IntrBkSttlmAmt>
  <ChrgBr>SHAR</ChrgBr>
</CdtTrfTxInf>
```

**Errors.** The `UETR` element is absent. CBPR+ requires the
UETR; the `EvidenceBroker` rejects the envelope.

### 6.4 I4 — Sentinel event with a fabricated state

```json
{
  "event": "TRANSACTION_STATE_TRANSITION",
  "uetr": "0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02",
  "from_state": "ACKNOWLEDGED",
  "to_state": "LEGAL_HOLD",
  "from_value": 6,
  "to_value": 13
}
```

**Errors.** `LEGAL_HOLD (13)` is fabricated; the real enum has
13 values (0..12) and the frozen terminal is `FROZEN (12)`.
This event is rejected by Sentinel on ingestion.

### 6.5 I5 — Policy decision with a mismatched triple

```
decision_id       = ...
uetr              = ...
persona           = persona:kn:sandbox:ka-cp-a:candidate-001
entitlement       = sandbox.initiate
rail              = RTGS
corridor          = corridor:sandbox:ka-cp-a
decision          = ADMIT
```

**Errors.** For this sandbox corridor, RTGS is not admitted for
FIAT; the decision should be `DENY` with
`reason=scope.corridor_rail_mismatch`. An `ADMIT` on this triple
is a manifest drift.

### 6.6 I6 — Break-glass with insufficient quorum

```json
{
  "procedure": "drill-bg-01",
  "invoking_persona": "persona:kn:sandbox:ka-cp-a:invigilator-01",
  "witnesses": [
    "persona:kn:sandbox:ka-cp-a:reliability-02"
  ]
}
```

**Errors.** Only one witness is recorded; the minimum quorum is
3-of-5. The invocation is rejected by
`BreakGlassCoordinator`.

## 7. Section D — Doctrinal Essay

Candidates answer two of the three prompts in 500–800 words each.
Each essay carries 25 marks. Model paragraph outlines are
provided.

### 7.1 E1 — Why fail-closed is the sovereign posture

**Outline.**

- Para 1. Statement of the doctrine. The Kore Nation admits no
  envelope under doubt; the default is deny.
- Para 2. Codebase manifestation. The `FailClosedInterceptor`
  middleware at position zero of the gateway pipeline; the
  explicit predicate composition; the `policy.denied` response.
- Para 3. Regulatory anchoring. PSD2 SCA, BIS PFMI P17, FATF
  Rec 16; each aligns with fail-closed as the sovereign posture.
- Para 4. Comparison to fail-open postures in legacy systems;
  the sovereign lesson.
- Para 5. Conclusion. The sovereign virtue of caution; the
  Bond of Honour restatement.

### 7.2 E2 — The orthogonality of `TransactionState` and `SentinelState`

**Outline.**

- Para 1. The two axes defined. `TransactionState` is per-UETR
  transaction lifecycle; `SentinelState` is per-case Sentinel
  escalation.
- Para 2. Why the orthogonality is essential. A `SETTLED (7)`
  transaction may still be a `CASE_OPEN` case (post-settlement
  review); a `FROZEN (12)` transaction is always
  `CASE_ELEVATED` at minimum.
- Para 3. Pedagogical failure mode. Candidates who conflate the
  two axes fail to read Sentinel events correctly.
- Para 4. Doctrinal implication. The two axes support different
  kinds of sovereign oversight; transaction settlement and
  sovereign adjudication are distinct operations.
- Para 5. Conclusion. Master the orthogonality and the platform
  becomes transparent.

### 7.3 E3 — The APO pipeline as a custody spendability ladder

**Outline.**

- Para 1. Statement of the ladder.
  `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`.
- Para 2. Evidence required for each promotion. Admission; rail
  receipt; PASA node desk crossing; sovereign acknowledgement.
- Para 3. Why the ladder matters. Premature spendability is the
  classic settlement failure; the sovereign posture holds
  spendability until the node desk has crossed.
- Para 4. The hub-node connectivity precondition. Without hub
  node connectivity the UETR has no approval visibility; no
  promotion to `AVAILABLE (2)` without approval.
- Para 5. Conclusion. The APO ladder is the sovereign
  expression of settlement discipline.

## 7.4 Marking Guidance

Strong answers identify the decisive subsystem, keep `TransactionState`,
`SentinelState`, and `ApoState` orthogonal, and state the minimum evidence that
would support the claimed result.

Top scripts also make the evidence threshold explicit. Weak scripts often reach
the right conclusion but never say which envelope field, policy decision,
receipt, or denial artefact is the decisive proof that makes the answer safe.

## 8. Marking Matrix

| Section | Max | Weight |
|---------|----:|-------:|
| A | 60 | 30% |
| B | 60 | 30% |
| C | 30 | 15% |
| D | 50 | 25% |

Aggregated out of 200. Pass 120, Distinction 160.

### 8.1 Partial-credit rules

- Section A: 2 marks full correct, 1 mark substantially correct
  but missing a named subsystem, 0 marks wrong or absent.
- Section B: 6 marks full answer with evidence; partial
  credit per sub-question (1–2 marks each).
- Section C: 5 marks for a complete identification with remedy;
  partial credit for identification only.
- Section D: rubric-scored: 5 marks thesis, 5 marks doctrine,
  5 marks codebase anchoring, 5 marks regulatory anchoring,
  5 marks prose discipline.

## 9. Appeals Doctrine

### 9.1 Who may appeal

A candidate who sits the examination may appeal the decision to
the Board of Examiners within 28 days of the sitting.

### 9.2 Grounds for appeal

- Procedural breach during the sitting.
- Marking error (factual or arithmetic).
- New evidence not available at the sitting.

### 9.3 Appeals panel

Three examiners from the Core Platform chamber, chaired by the
Academy Registrar.

### 9.4 Remedy

- Re-mark of the paper (no change; reduction is barred).
- Re-sit at the next cohort.
- For confirmed procedural breaches, a directed re-sit at a
  time set by the Academy.

### 9.5 Bond of Honour integration

An appeal is an honourable act; there is no penalty for
appealing. However, vexatious or repeated appeals without
substance may be reviewed by the Honour Ledger.

## 10. Closing Statement

This mock examination is an honest rehearsal of the Associate
sitting. The candidate who works the mock with the same
discipline as the live examination — closed-book, timed, in
sovereign prose — has the best preparation for the actual
sitting. The Kore Nation does not examine for cleverness; it
examines for literacy, discipline, and doctrinal fidelity. The
candidate who demonstrates those three virtues will pass, and
the candidate who demonstrates them at the distinction band is
on pathway to Practitioner.

The Bond of Honour is affirmed at the start of every sitting
and again at the end. The candidate who signs and abides has
already begun the sovereign career.

## 11. Appendix — Additional reference questions

The following additional short-answer questions are available
for self-rehearsal. They are not part of the mock scored set
but are representative.

- R1. Name the subsystem that resolves the corridor manifest.
  **Model answer.** `CorridorResolver`.
- R2. Name the subsystem that resolves the entitlement triple.
  **Model answer.** `EntitlementValidator`.
- R3. Name the subsystem that signs rail envelopes for emission.
  **Model answer.** `SubmissionSigner`.
- R4. Name the subsystem that records idempotency tickets.
  **Model answer.** `IdempotencyStore`.
- R5. Name the subsystem that replays envelopes under
  sovereign witness.
  **Model answer.** `ReplayConductor`.
- R6. Name the subsystem that publishes evidence onto KoreChain.
  **Model answer.** `EvidenceAnchorer`.
- R7. Name the subsystem that escalates Sentinel cases.
  **Model answer.** `SentinelEscalator`.
- R8. Name the subsystem that triggers hub-node probes.
  **Model answer.** `HubNodeConnector`.
- R9. Name the subsystem that chooses the dispatch rail.
  **Model answer.** `RailDispatcher`.
- R10. Name the subsystem that reconciles ledger drift across
  the five layers.
  **Model answer.** `OmnivisionUV`.
- R11. Name the subsystem that holds HSM key families.
  **Model answer.** Azure Key Vault HSM, indexed by
  `KeyFamilyRegistry`.
- R12. Name the subsystem that serialises the gateway's
  admission decisions.
  **Model answer.** The `gw_policy_decision` table via the
  `PolicyRecorder`.
- R13. Name the subsystem that drains in-flight envelopes on
  regional failover.
  **Model answer.** `ActiveActiveDrain`.
- R14. Name the subsystem that issues sovereign personas.
  **Model answer.** `KoreID` with `PersonaIssuer`.
- R15. Name the subsystem that records break-glass invocations.
  **Model answer.** `BreakGlassCoordinator` plus the
  `ReplayLedger`.
- R16. Name the subsystem that observes gateway telemetry.
  **Model answer.** The observability dashboard consuming the
  `GatewayTelemetry` OpenTelemetry spans.
- R17. Name the subsystem that scores sovereign personas under
  behavioural binding.
  **Model answer.** `BehaviouralScorer`.
- R18. Name the subsystem that carries corridor certificates.
  **Model answer.** `CorridorCertRegistry`.
- R19. Name the subsystem that seals the evidence envelope at
  the end of a lab.
  **Model answer.** `EvidenceSealer`.
- R20. Name the subsystem that records sovereign honour.
  **Model answer.** `HonourLedger`.

These twenty reference questions, together with the thirty
Section A questions above, give a candidate fifty rehearsal
short-answers at Associate depth.

## 12. Appendix B — Extended scenario bank

The following additional scenarios are available for
self-rehearsal.

### 12.1 XS1 — Corridor manifest mid-flight reload

A manifest reload occurs while envelopes are in flight. Which
envelopes are bound by the new manifest? **Answer.** Only
newly-ingressing envelopes; in-flight envelopes are bound by
the manifest version recorded on their `gw_policy_decision`
row. See handbook §19.1.

### 12.2 XS2 — Rate-limit breach by a bursty client

A client bursts above its entitlement envelope. What is the
response? **Answer.** `429 Too Many Requests` with
`policy.rate_exceeded`; a KorePulse back-pressure signal; a
Sentinel case at `CASE_OPEN`.

### 12.3 XS3 — Counter-forgery — sovereign countersignature

A corridor counterparty submits a counterparty acknowledgement
that fails the sovereign countersignature verification. What
is the response? **Answer.** The acknowledgement is rejected;
the envelope does not transition to `ACKNOWLEDGED (6)`;
Sentinel opens `CASE_ELEVATED`.

### 12.4 XS4 — Mis-routed CBDC envelope

A CBDC envelope is mis-routed to a SWIFT rail through a
misconfigured `RailDispatcher`. What is the sovereign
response? **Answer.** The dispatcher's determinism invariant
is breached; a Sentinel case is opened at `CASE_ELEVATED`;
Omnivision UV flags the drift; the misconfiguration is
rolled back.

### 12.5 XS5 — Omnivision UV drift at end-of-day

UV detects a residual drift on a single UETR at end-of-day.
What is the sovereign response? **Answer.** `CASE_OPEN`; the
Reliability chamber adjudicates; re-anchor via the recovery
envelope if the cause is a lost anchor event.

## 13. Appendix C — Extended artefact inspection bank

### 13.1 XI1 — Envelope with an expired persona

```json
{
  "persona": "persona:kn:sandbox:ka-cp-a:candidate-999-retired",
  "uetr": "..."
}
```

**Errors.** Expired personas are refused admission;
`policy.denied` with `reason=persona.expired`.

### 13.2 XI2 — Envelope with a mis-bound device

```json
{
  "persona": "persona:kn:sandbox:ka-cp-a:candidate-001",
  "device_fingerprint": "unknown-device-0001"
}
```

**Errors.** Device binding fails; `policy.denied` with
`reason=device.unbound`.

### 13.3 XI3 — Sentinel event with an impossible tier

```json
{
  "sentinel_tier": "CASE_DESTROYED"
}
```

**Errors.** `CASE_DESTROYED` is fabricated; the real enum
does not contain this value.

## 14. Appendix D — Glossary used in the mock

Candidates reference the handbook §26 glossary for terms used
in this examination. All terms in this mock are drawn from
the canonical glossary.
