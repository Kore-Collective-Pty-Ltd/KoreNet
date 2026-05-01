# Kore Academy — Core Platform — Practitioner (KN-P-CP)
# Mock Examination — KN-CM-KA-CP-P-001-MOCK

## 1. Abstract

This mock examination paper is the sovereign written instrument used
to calibrate a candidate's readiness for the Core Platform
Practitioner (`KN-P-CP`) credential. It carries exactly the same
form, cadence, and marking discipline as the live sitting. It is
authored from the production codebase of KoreNet and the sovereign
operating doctrine of the Kore Nation, and it is administered under
the authority of the Sovereign Examinations Board of Kore Collective
(Pty) Ltd, registration 2020/118214/07.

The paper carries four sections. Section A is short-answer
sovereign recall (25 questions). Section B is scenario adjudication
(10 scenarios). Section C is artefact inspection (5 artefacts).
Section D is sovereign essay (3 essays, candidates answer two).

A candidate attempting this mock paper under sovereign cadence
should allocate 2.5 hours to Section A, 3 hours to Section B, 1.5
hours to Section C, and 3 hours to Section D (over a two-day sitting
in the live examination; the mock paper may be taken in one or two
sittings).

## 2. Sovereign Pillars Referenced

- Fail-closed ingress — every question presumes the gateway halts on
  evidentiary gap.
- APO state machine — every value movement is traced
  `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`.
- Rail dispatcher — candidates name the corridor; the dispatcher
  names the rail.
- Entitlement-aware gateway — every scenario names the persona, the
  entitlement, and the scope triple.
- Evidence brokerage — every scenario closes with the evidence pack.
- Active-active AKS posture — every scenario presumes regional
  tolerance.

## 3. Examination Instructions

1. The mock sitting is open-book with respect to the published
   KoreNet whitepapers and the handbook. No internet access.
2. No generative-AI assistance is permitted; the sitting is
   conducted under camera.
3. Answers are authored in sovereign prose. Bulleted lists are
   acceptable where the question invites them.
4. Every answer that cites a subsystem must name the subsystem.
   "The gateway" is not a subsystem; `FailClosedInterceptor` is a
   subsystem.
5. Every answer that cites a standard must name the clause. "ISO
   20022" is not a citation; "ISO 20022 CBPR+ §5.3.2" is a
   citation.
6. Every answer that cites a sovereign state must use the canonical
   enum value. The APO pipeline has four states
   (`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`), not three, not
   five. Sentinel has two enums — `TransactionState` (0..12) and
   `SentinelState`. There is no `LEGAL_HOLD`.
7. The pass mark is 65%. The distinction mark is 82%.
8. Partial credit is available for partially correct answers in
   sections A and C; Sections B and D are marked holistically.

## 4. Section A — Short-Answer Sovereign Recall (25 questions, 25 marks)

Each question carries one mark. Answer in at most three sentences.

### A.01

Name the four APO states in order and the subsystem that enforces
them.

### A.02

Name both of the Sentinel enums and give the range of
`TransactionState`.

### A.03

What is the cryptographic primitive of the LICK envelope, and where
is the private key custodied?

### A.04

What are the four fields of the `SovereignHeader`?

### A.05

What is the canonical UETR format, and can a UETR be regenerated
after envelope composition?

### A.06

Name the three layers of OmniView drift that are required for a
close (out of the five total).

### A.07

Name the sole authority for rail selection and the data structure
it consults.

### A.08

What is the GBCC risk class and SLA posting max for **Capitec**?

### A.09

What is the GBCC risk class and SLA posting max for **FNB**?

### A.10

What is the GBCC posture for Capitec at T+6h?

### A.11

What is the external anchor chain used by KoreChain on the Bitcoin
leg, and what opcode is used?

### A.12

Name the three signatories in a quorum-gated `BreakGlassProcedure`.

### A.13

In ISO 20022 CBPR+, what is the business justification field and
why is it relevant to a Practitioner's ingress check?

### A.14

Which Sentinel state transition represents an opened case? Which
represents an escalated case? Which represents a sovereign
override?

### A.15

Name the three sovereign PSD3 SCA factor categories.

### A.16

What is the canonical KoreNet.API ingress endpoint for corridor
instructions, and what HTTP status does it return on acceptance?

### A.17

Under what sovereign posture does a Practitioner refuse to emit a
SWIFT MT103 FIN file, and what alternative dispatches instead?

### A.18

What is the sovereign cadence on which KoreChain anchors are
mirrored to Bitcoin, Ethereum, and TRON?

### A.19

Name the KoreVault encumbrance primitive and state the condition
on which it is released.

### A.20

What condition promotes APO from `DEPENDABLE` to `AVAILABLE` on a
ZAR corridor with a PASA rail?

### A.21

Under PSD3, a device-bound factor counts as which category?

### A.22

Name the canonical KorePulse event emitted when a corridor halts on
a policy breach.

### A.23

What sovereign instrument carries the HMAC-SHA256 canonical signing
string attached to every corridor instruction?

### A.24

Name three fields that must be present in the canonicalised
signing string for a PACS.008 envelope.

### A.25

A Practitioner's credential expires on what cadence?

## 5. Section A — Model Answers (markers' use)

### A.01 Model
`VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`. Enforced by
`KoreVault.ApoPromotionService` (backed by
`RailSync.UniversalVisibilityService` for the rail-side signals).

### A.02 Model
`TransactionState` (0..12, `CREATED..FROZEN`) and `SentinelState`
(case-tier escalation).

### A.03 Model
HMAC-SHA256. Private key is HSM-backed in Azure Key Vault; never
plaintext.

### A.04 Model
Persona; device; policy hash; replay nonce.

### A.05 Model
36 characters; lowercase; continuous alphanumeric; no hyphens.
Immutable.

### A.06 Model
Edge; core; vault. (Chain and rail are the two additional layers.)

### A.07 Model
`RailDispatcher`; `CorridorManifest`.

### A.08 Model
`VERY_HIGH`; 2 hours. EARLY_ESCALATION IMMEDIATE.

### A.09 Model
`HIGH`; 6 hours. EARLY_ESCALATION ENABLED.

### A.10 Model
`EXECUTE_WITHDRAWAL(LIVE)`.

### A.11 Model
Bitcoin; `OP_RETURN`.

### A.12 Model
Operator (Practitioner); Convenor; independent Sovereign Auditor.

### A.13 Model
A required field in the CBPR+ profile that narrates the economic
reason for the payment; checked at ingress to prevent under-specified
envelopes.

### A.14 Model
`CASE_OPENED`; `CASE_ESCALATED`; `CASE_SOVEREIGN_OVERRIDE`.

### A.15 Model
Knowledge; possession; inherence.

### A.16 Model
`POST /v1/corridor/instruction`; `202 Accepted`.

### A.17 Model
Cryptohost transfer via the KoreBridge internal liquidity bridge
(Vale bridge posture). Internal liquidity dispatch replaces the
MT103 emission.

### A.18 Model
Continuous; typical cadence within one anchoring epoch (10 minutes
on Bitcoin, 12 seconds on Ethereum, 3 seconds on TRON).

### A.19 Model
`PayLockX` encumbrance. Released on saga close or compensation.

### A.20 Model
PASA node-desk crossing witnessed.

### A.21 Model
Possession.

### A.22 Model
`policy.denied`.

### A.23 Model
LICK envelope.

### A.24 Model
`UETR`; `DebtorAgent.BICFI`; `CreditorAgent.BICFI`; the
`InterBankSettlementAmount`; the `InstructionId`. (Any three.)

### A.25 Model
24 months.

### A.26

Name the cadence on which the `RailSync.HubNodeConnector` emits a
heartbeat, and the sovereign posture when the heartbeat is stale.

### A.27

Name the external authority chain used by KoreChain on the TRON
leg and the canonical anchor artefact recorded.

### A.28

Under the GBCC Authority global rules, what is the threshold that
triggers `AUTO_DOWNGRADE_ROUTING`?

### A.29

Name the six operational signals a laboratory arbiter checks at
close of every exercise.

### A.30

Name the Sentinel state that must be recorded for a corridor under
active regulator observation.

### A.31

What is the GBCC risk class and SLA posting max for **Deutsche
Bank**?

### A.32

Name the KoreID factor category into which a behavioural match
(Hummingbird) falls.

### A.33

Name the sovereign evidentiary artefact emitted by the
`EvidenceBroker` to witness the PASA node-desk crossing.

### A.34

Name the instrument used to transition an APO balance from
`AVAILABLE` to `SPENDABLE` and the counter-signatory required.

### A.35

Under MAS PS-N02, a Digital Payment Token gateway is subject to
what licensing category?

## 5.A Section A — Model Answers (A.26–A.35)

### A.26 Model
15 seconds. Stale heartbeat halts the corridor at the gateway.

### A.27 Model
TRON; `AnchorTx`.

### A.28 Model
Bank behaviour index below threshold (per-bank behavioural
signal). Triggers `AUTO_DOWNGRADE_ROUTING`.

### A.29 Model
Ledger progression; no duplication; bank ACKs; error buckets;
human gates triggered; audit artefact emission.

### A.30 Model
`CASE_REGULATOR_OBSERVING`.

### A.31 Model
`MEDIUM_LOW`; 24 hours.

### A.32 Model
Inherence (behavioural inherence).

### A.33 Model
`PasaNodeDeskCrossing` witness event.

### A.34 Model
Treasury counter-signature; held by the Kore Treasury desk
(operator is not entitled).

### A.35 Model
Capital Markets Services (DPT service under PS-N02 Part II).

## 6. Section B — Scenario Adjudication (10 scenarios, 40 marks)

Each scenario carries 4 marks. Candidates answer all ten. The
answer is a sovereign adjudication: what posture is correct, what
evidence is required, what subsystem transitions occur, what is the
outcome.

### B.01

The Practitioner dispatches a PACS.008 MX on the
`KE-LAB-ZA-INT-FIAT` corridor. The envelope is accepted by the
gateway. RailSync dispatches to PASA. PACS.002 returns at T+2.1 s.
At T+10 s, the OmniView drift vector reads `[0,0,1,0,0]`
(non-zero on the vault layer). What is the correct posture?

### B.02

The Practitioner observes a `policy.denied` event immediately on
ingress of a PACS.008 envelope. The debtor bank is Capitec. The
envelope's `Dbtr.Nm` field was canonicalised with trailing
whitespace. Describe the halt, the corrective doctrine, and the
evidence to assemble.

### B.03

The Practitioner dispatches a cryptohost transfer on the
`KE-LAB-BRIDGE-STABLECOIN` corridor. The RailDispatcher selects
the KoreBridge internal liquidity path. Ten seconds later, the
candidate considers emitting a SWIFT MT103 FIN file to supplement
the evidence pack. What is the correct posture?

### B.04

The Practitioner dispatches on the `KE-LAB-ZA-SWIFT-USD` corridor.
The SWIFT GPI tracker returns no result for the UETR at T+60 s. The
candidate confirms the envelope was signed and accepted, and the
PACS.002 returned. What is the correct hypothesis and what is the
remediation?

### B.05

The Practitioner observes a `Sentinel.TransactionState.FROZEN` on a
corridor instruction following a tripwire fire. The on-shift
Sovereign Corridor Convenor presents an external authority envelope.
Describe the quorum-gated lift sequence.

### B.06

The Practitioner observes that the Fabric.Data persistence commit
lags the KoreNet.API edge ledger by 90 seconds. Drift vector reads
`[1,0,0,0,0]`. What is the correct posture?

### B.07

The Practitioner is presented with a PACS.008 envelope that resolves
successfully on the manifest for the `KE-LAB-EUR-TARGET2` corridor.
The `Dbtr.Acct.Ccy` field is `EUR`; the `Cdtr.Acct.Ccy` field is
`USD`. The corridor is EUR-only. What is the correct posture?

### B.08

The Practitioner observes a saga that acknowledges at T+2 s on a
PASA dispatch but no node-desk crossing is witnessed at T+30 s. The
GBCC overlay attached at T+0 is FNB. What is the correct posture at
T+2h, T+6h, T+12h?

### B.09

The Practitioner is approached by a Convenor with a `SPENDABLE`
promotion request on an `AVAILABLE` balance. The Practitioner is
the only operator on the watch. Describe the correct posture.

### B.10

The Practitioner observes two different sagas processing the same
UETR. One is in the `South Africa North` region and the other is in
the `Europe West` region. Describe the correct posture.

## 7. Section B — Model Answers

### B.01 Model
Halt the saga before APO promotion. Open a Sentinel case
(`CASE_OPENED → CASE_ESCALATED`). Narrow the drift to the vault
layer. Author the reconciliation envelope. Convenor counter-signs.
Apply the reconciliation. Confirm drift returns to zero. Close the
case. Anchor on KoreChain. Evidence: drift vector time series,
Sentinel case trail, reconciliation envelope, drift-zero
confirmation.

### B.02 Model
Gateway halts under `FailClosedInterceptor`. Capture the reject log,
the `policy.denied` event, and the Sentinel case id
(`CASE_OPENED`). Re-canonicalise the envelope (trim whitespace
per ISO 20022 canonicalisation). Re-sign. Re-submit with a new UETR.
Retire the original envelope in the `ReplayLedger`.

### B.03 Model
The internal liquidity bridge is the dispatch authority; no MT103
is required and none should be emitted. The evidence pack is
composed of the bridge attestation, the HTLC preimage, and the
KoreChain anchor (plus the TRON `AnchorTx` for the crypto leg). An
MT103 emission on this corridor is a doctrinal error and results in
unnecessary SWIFT fees, double evidence, and a drift spike.

### B.04 Model
Hypothesis: hub-node connectivity is stale. The
`RailSync.HubNodeConnector` heartbeat is outside the 15-second
cadence. Confirm the heartbeat state on OmniView. Where stale,
re-establish connectivity. Hold the corridor at the gateway until
the heartbeat is restored. Re-query the GPI tracker after
restoration.

### B.05 Model
Convenor verifies the external authority envelope (seal,
jurisdiction). Open a `BreakGlassProcedure`. Practitioner authors
the lift envelope; LICK-sign. Convenor counter-signs. Sovereign
Auditor counter-signs. Sentinel transitions
`CASE_ESCALATED → CASE_SOVEREIGN_OVERRIDE`. `TransactionState`
transitions from `FROZEN` back to the prior in-flight state. Resume
the saga. Anchor the lift on KoreChain.

### B.06 Model
Halt the corridor. Open a Sentinel case. The drift is on the edge
layer; narrow the cause to the persistence lag. If persistence
catches up and drift returns to zero within the drift window (60
seconds), resume. If not, escalate to an Engineer and refer to
platform operations.

### B.07 Model
Reject at ingress. The envelope fails the corridor asset class
constraint (EUR-only corridor carrying a USD creditor account).
The candidate authors a rejection narrative, opens a Sentinel case,
and returns the envelope to the originator for re-authoring on a
corridor that supports the USD creditor leg (e.g.
`KE-LAB-ZA-SWIFT-USD`).

### B.08 Model
At T+0, GBCC overlay attaches to the FNB corridor. At T+2h, GBCC
engages `Ops + Sentinel monitor`; the Practitioner narrates the
suspense vs. core ledger mismatch. At T+6h, GBCC
`FORCE_WITHDRAWAL_PREP`; prepare the withdrawal envelope. At
T+12h, `ROUTE_DOWNGRADE(FNB)` and generate the regulator pack
(SARB, FSCA) at T+24h if still unresolved.

### B.09 Model
Refuse. `SPENDABLE` requires a treasury counter-signature which the
on-shift Practitioner does not hold. Open a Sentinel case if
necessary. Escalate the request to the treasury counter-signatory.

### B.10 Model
This is a sovereign crisis. Halt both sagas. Open a
`CASE_ESCALATED` on both regions. Check the ReplayLedger; a UETR
has exactly one dispatch. Identify which saga is the legitimate
primary. Compensate the duplicate. Anchor the compensation on
KoreChain. Refer the root cause (Traffic Manager probe desync) to
platform operations.

### B.11

The Practitioner is presented with an envelope whose
canonicalisation is valid, whose LICK signature validates, whose
corridor resolves, but whose replay nonce matches an entry already
recorded in the `ReplayLedger`. What is the correct posture?

### B.12

The Practitioner dispatches on the `KE-LAB-ZA-SWIFT-USD` corridor
for a USD 50,000,000 counterparty credit at JPMorgan. At T+6h, no
IMAD/OMAD confirmation has returned. What is the correct sovereign
posture, and what is the GBCC engagement at T+6h?

### B.13

A candidate observes that the OmniView drift vector returns to
zero after an earlier non-zero read, but the Sentinel case was
never closed. What is the correct posture?

### B.14

A CBDC relay dispatch completes at T+2.5 s on the
`KE-LAB-CBDC-BOC` corridor. The APO pipeline advances to
`AVAILABLE`. Treasury has not counter-signed. The Convenor requests
the APO promotion to `SPENDABLE`. What is the correct posture?

### B.15

A ZAR corridor envelope has resolved on the manifest; LICK has
signed; the gateway has accepted; but the persona certificate
expired thirty seconds before the LICK signature was computed. What
does the `FailClosedInterceptor` do, and why?

## 7.A Section B — Model Answers (B.11–B.15)

### B.11 Model
Reject under fail-closed. The replay nonce is a deterministic de-dup
guard; a replayed nonce is treated as a replay attack until proven
otherwise. Capture the replay event in the `ReplayLedger`. Open a
Sentinel case (`CASE_OPENED`). If the originator claims legitimate
re-transmission, re-author the envelope with a fresh replay nonce
and the same UETR (idempotency hit then applies).

### B.12 Model
GBCC engagement at T+6h for JPMorgan is
`GBCC_TREASURY_ESCALATION`. At T+12h, `ROUTE_DOWNGRADE(JPM)`. At
T+24h, generate the regulator pack (OCC, FED). The Practitioner
holds the posture and narrates the corridor in the Sentinel case.
Final action: WITHDRAW ON SECOND BREACH per the GBCC per-bank
override.

### B.13 Model
Close the Sentinel case. A Sentinel case that lags a resolved
drift is a record-keeping fail-closed signal; the sovereign posture
requires the case to be closed with a narrative and a drift-zero
witness. Evidence: drift vector time series, Sentinel case close
envelope, KoreChain anchor.

### B.14 Model
Refuse. `SPENDABLE` promotion requires a treasury counter-signature,
which the Convenor does not hold. Escalate to the Kore Treasury
desk with a signed promotion envelope; do not promote without the
treasury signature, regardless of the Convenor's request.

### B.15 Model
Fail-closed. A persona certificate expired at LICK-signing time
invalidates the signing material. The `FailClosedInterceptor`
halts ingress, emits `policy.denied`, records the halt in the
`ReplayLedger`, opens a Sentinel case
(`CASE_OPENED → CASE_ESCALATED`), and requires the operator to
re-enrol the persona certificate before re-attempting the dispatch
with a fresh LICK signature.

## 8. Section C — Artefact Inspection (5 artefacts, 20 marks)

Each artefact inspection carries 4 marks. The candidate is presented
with a raw artefact and asked to narrate its sovereign meaning.

### C.01 Envelope inspection

```json
{
  "uetr": "550e8400e29b41d4a716446655440000",
  "corridor": "KE-LAB-ZA-INT-FIAT",
  "instr": {
    "type": "PACS.008.CBPR+",
    "amt": { "ccy": "ZAR", "val": "250000.00" },
    "dbtr": { "bicfi": "FIRNZAJJXXX", "acct": "LAB-KORE-ZAR-500M" },
    "cdtr": { "bicfi": "FIRNZAJJXXX", "acct": "ACC-LAB-CRED-01" }
  },
  "persona": "lab-operator-kp-042",
  "policyHash": "sha256:…",
  "replayNonce": "…"
}
```

(a) Identify the corridor.
(b) Identify the rail the dispatcher will resolve.
(c) Identify the UETR and confirm it is in canonical form.
(d) Name the encumbrance primitive that will attach to the debtor
vault.

### C.02 Sentinel case trail

```
2025-04-20T11:02:13Z  CASE_OPENED          by=lab-operator-kp-042
2025-04-20T11:02:14Z  CASE_ESCALATED       by=arbiter-kp-audit
2025-04-20T11:05:11Z  CASE_SOVEREIGN_OVERRIDE  by=auditor-kp-09
2025-04-20T11:06:22Z  CASE_CLOSED          by=arbiter-kp-audit
```

(a) Name the sovereign sequence this represents.
(b) Name the quorum signatories in order.
(c) Name the sentinel enum modelled by the trail.

### C.03 KoreChain anchor

```json
{
  "blockHeight": 1482930,
  "blockHash": "0xabc123…",
  "merkleRoot": "0xdef456…",
  "external": {
    "bitcoin": { "txid": "…", "opreturn": "…" },
    "ethereum": { "txHash": "…", "contract": "0x…" },
    "tron": { "txHash": "…" }
  }
}
```

(a) Name the double-anchor discipline.
(b) Name the external anchor chains.
(c) Name the sovereign posture on a missing external anchor.

### C.04 OmniView drift vector

```
[edge: 0, core: 0, vault: 0, chain: 0, rail: 1]
```

(a) Name the layer that is non-zero.
(b) Name the sovereign posture.
(c) Name the corrective doctrine.

### C.05 GBCC overlay

```
bank: FNB (ZA)
risk_class: HIGH
sla_posting_max_h: 6
early_escalation: ENABLED
current_state: T+2h Ops+Sentinel monitor
```

(a) Interpret the posture.
(b) Name the next posture at T+6h.
(c) Name the Practitioner's action on reaching T+6h.

## 9. Section C — Model Answers

### C.01 Model
(a) `KE-LAB-ZA-INT-FIAT` (ZA→ZA domestic). (b) PASA (retail) or
SARB-RTGS depending on manifest matching for ZAR 250,000 (typically
PASA). (c) `550e8400e29b41d4a716446655440000` — 36 characters,
lowercase, no hyphens — canonical. (d) PayLockX.

### C.02 Model
(a) A quorum-gated `BreakGlassProcedure` lift. (b) On-shift operator;
arbiter (Convenor); Sovereign Auditor; close. (c) `SentinelState`.

### C.03 Model
(a) KoreChain double-anchor — Fabric.Data commit + KoreChain
Merkle root. (b) Bitcoin (`OP_RETURN`); Ethereum (`AnchorContract`);
TRON (`AnchorTx`). (c) Hold the saga; do not close until the
external anchor is committed; if delay exceeds the anchoring window,
open a Sentinel case.

### C.04 Model
(a) Rail layer. (b) Halt the corridor; open a Sentinel case;
reconcile to the rail. (c) Wait for the rail-side ack; cross-check
against the `RailSync` dispatch ledger; where reconciled, drift
returns to zero and saga resumes.

### C.05 Model
(a) FNB is a HIGH-risk corridor with early escalation enabled;
posting has breached 2 hours with no settlement. (b) At T+6h,
`GBCC_FORCE_WITHDRAWAL_PREP`. (c) Prepare the withdrawal envelope
and narrate the corridor posture; escalate to Convenor if unresolved
by T+12h (`ROUTE_DOWNGRADE(FNB)`).

## 10. Section D — Sovereign Essay (3 essays, candidates answer 2, 15 marks)

Each essay carries 7.5 marks (total 15 marks for the section).
Essay length: 750–1000 words. Each essay must cite at least eight
named subsystems and three regulatory standards.

### D.01

"Fail-closed ingress is the single sovereign discipline on which
every other discipline depends." Develop this thesis. Trace the
ingress envelope from LICK signing to APO promotion across a
chosen corridor. Identify at least three sovereign postures that
would collapse without fail-closed ingress.

### D.02

Discuss the sovereign symmetry between the APO pipeline and the
Sentinel dual-enum model. Why does the Kore Nation require both?
Could one substitute for the other? Reference the handbook §4.3,
§4.5, and §5 in your answer.

### D.03

A regulator observer has enrolled on a ZAR corridor under
`CASE_REGULATOR_OBSERVING`. A subsequent audit slice request is
made across a calendar window. Author the sovereign response:
the audit flow, the evidentiary pack, the posture of the Sovereign
Auditor, the posture of the Practitioner, and the posture of the
Convenor. Reference the handbook §5.5 in your answer.

## 11. Section D — Marking Rubric

| Band | Criteria |
|---|---|
| Distinction (82–100%) | Thesis clearly stated, developed in sovereign prose, cites at least eight named subsystems and three standards, narrates sovereign posture transitions across at least one full flow, closes with a sovereign anchor citation. |
| Merit (70–81%) | Thesis stated, developed, cites named subsystems and standards with minor omissions, narrates posture transitions with some gaps. |
| Pass (65–69%) | Thesis stated, covers the main disciplines, cites named subsystems, light on standards or transitions. |
| Fail (<65%) | Thesis unclear, subsystems unnamed or incorrect, standards unnamed or incorrect, no clear sovereign posture. |

### 11.1 Marking Guidance

Strong answers read like sovereign operating notes. They identify the decisive
subsystem, keep corridor posture and state transitions exact, and say what
evidence would actually justify closure or continued block.

Top scripts also make the closure threshold explicit. They say what receipt,
anchor, quorum act, or drift-zero proof would actually make the corridor safe to
close rather than only narrating the likely outcome.

## 12. Marking Matrix

| Section | Items | Marks | Weighting |
|---|---|---|---|
| A | 25 short-answer | 25 | 25% |
| B | 10 scenarios | 40 | 40% |
| C | 5 artefacts | 20 | 20% |
| D | 2 of 3 essays | 15 | 15% |
| **Total** |  | **100** | **100%** |

A mock paper mark of 75% or higher indicates readiness to sit the
live examination. A mock paper mark below 65% indicates that the
candidate should complete a further block of laboratory hours and
sit a further mock before the live examination.

## 13. Appeals Doctrine

Mock examination results are formative and carry no credential
implication. A candidate may request a re-mark within ten business
days of receiving the result. The re-mark is performed by a second
sovereign moderator; where the two moderators disagree by more
than six marks, a third is engaged. The final mark is LICK-signed
and anchored on KoreChain for the candidate's evidence record. A
mock re-mark does not create a formal appeal; formal appeals apply
only to live sittings.

## 14. Closing Statement

This mock paper is the sovereign mirror of the live examination.
It is authored from the production codebase of KoreNet and the
sovereign operating doctrine of the Kore Nation. A candidate who
acquits this mock paper at or above 75% is ready to sit the live
Core Platform Practitioner examination. A candidate who acquits it
below 75% has received a sovereign signal to continue preparation;
the signal is not a verdict but a ledger entry in the candidate's
readiness ledger, and it is treated as such.

The paper is administered by the Sovereign Examinations Board under
Kore Collective (Pty) Ltd, registration 2020/118214/07, and is
reviewed annually by the Kore Academy faculty board and the
Sovereign Assessment Authority.

## 14.A Moderator commentary exemplars

The following exemplars are provided to calibrate markers. Each
exemplar shows a candidate answer and the moderator's sovereign
reading. These are authored from anonymised live-sitting scripts
and are used in moderator training.

### 14.A.1 Exemplar — Section A.01, Distinction-band

> Candidate: "The APO pipeline is `VISIBLE → DEPENDABLE → AVAILABLE
> → SPENDABLE`. The enforcement authority is
> `KoreVault.ApoPromotionService`, backed by
> `RailSync.UniversalVisibilityService` on the rail side. No
> promotion fires without the evidentiary gate documented in the
> handbook §4.3."

**Moderator reading.** Full mark. The candidate names all four
states in order, names both enforcement subsystems, and cites the
handbook reference. The closing sentence demonstrates mature
posture.

### 14.A.2 Exemplar — Section A.01, Pass-band

> Candidate: "Visible, then Dependable, then Available, then
> Spendable. KoreVault enforces it."

**Moderator reading.** Pass but not distinction. The candidate
names the four states in order and names the enforcing module at a
high level, but does not name the subsystem with precision and
does not cite the evidentiary gate.

### 14.A.3 Exemplar — Section A.01, Fail-band

> Candidate: "Visible, Available, Spendable. The system holds it
> until the treasury allows it."

**Moderator reading.** Fail. The candidate misses `DEPENDABLE`
(a fail-closed doctrinal error; treating visibility as posting is
the exact pitfall §9.14 of the handbook warns against). No
subsystem named; sovereign posture absent.

### 14.A.4 Exemplar — Section B.10, Distinction-band

> Candidate (excerpt): "Two sagas on the same UETR is a sovereign
> crisis. Halt both. Open `CASE_ESCALATED` on both regions. The
> `ReplayLedger` guarantees exactly one dispatch per UETR;
> identify which saga is the legitimate primary by its
> `IdempotencyTicket` continuity; compensate the duplicate;
> anchor the compensation. Refer the Traffic Manager probe desync
> to platform operations for root-cause analysis."

**Moderator reading.** Full mark. The candidate names the
subsystems with precision, cites the governing invariant, names
the Sentinel state, names the compensation authority, and refers
the root cause to the correct upstream authority.

## 14.B Timed sitting recommendation

| Session | Paper | Duration |
|---|---|---|
| Day 1 AM | Section A (short answer, 35 Q) | 2.5 h |
| Day 1 PM | Section B (scenarios, 15 Q) | 3 h |
| Day 2 AM | Section C (artefacts, 5) | 1.5 h |
| Day 2 AM | Section D (essay, 2 of 3) | 3 h |

A candidate who sits the paper in a single sitting for mock
purposes should rest between sections and respect the individual
section time budgets; acquitting the paper in 10 continuous hours
is not the sovereign design.

## 15. References

1. KoreNet.API Whitepaper.
2. KoreOrchestrator Whitepaper.
3. KoreVault Whitepaper.
4. RailSync Whitepaper.
5. LICK Whitepaper.
6. KoreChain Whitepaper.
7. Sentinel Whitepaper.
8. OmniView Whitepaper.
9. KoreID Whitepaper.
10. GBCC Authority Whitepaper.
11. KORS GoLive Whitepaper.
12. ISO 20022 CBPR+ Usage Guidelines.
13. SWIFT CSP Framework.
14. FATF Recommendation 16.
15. PSD3 SCA framework.
16. BIS PFMI.
17. PASA PCH rules.
18. SARB-RTGS participant manual.
19. TARGET2 participant manual.
20. Fedwire IMAD/OMAD specification.
21. MAS PS-N02 DPT gateway rules (cross-reference).
22. UK JMLSG guidance on cryptoasset onboarding (cross-reference).
23. MiCAR CASP licensing categories (cross-reference).
24. HTLC specification (Lightning BOLT-3, adapted; cross-reference).
25. Bitcoin `OP_RETURN` standard (BIP-0197 / BIP-1).
26. Ethereum `AnchorContract` interface specification.
27. TRON TIP-7 transaction anchoring note.
28. Kore Collective (Pty) Ltd, registration 2020/118214/07 —
    sovereign letterhead.
29. Sovereign Examinations Board standing orders (2024 edition).
30. Sovereign Assessment Authority moderator handbook (2024
    edition).
31. KoreNet Operator handbook — pre-watch readiness brief.
32. KoreChain anchoring cadence specification.
33. OmniView drift vector specification.
34. KoreID persona lifecycle specification.
35. GBCC Authority per-bank override register (FNB, ABSA, Capitec,
    Investec, Deutsche, ABN AMRO, JPMorgan, Citibank).
36. KORS.GoLive 19-section autonomous activation pipeline
    specification.
37. PASA PCH settlement cycle table.
38. SAMOS RTGS T+0 operating manual.
39. SWIFT GPI tracker integration specification.
40. Universal visibility service specification.
