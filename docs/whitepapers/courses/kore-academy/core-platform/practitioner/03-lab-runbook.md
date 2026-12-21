# Kore Academy — Core Platform — Practitioner (KN-P-CP)
# Lab Runbook — KN-CM-KA-CP-P-001-LAB

## 1. Abstract

This runbook is the sovereign laboratory instrument for the Core
Platform Practitioner credential (`KN-P-CP`). It specifies the
corridor topology used for examination, the pre-flight checklist a
candidate must complete before every laboratory session, the ten
numbered laboratory exercises (`L-01` through `L-10`), three advanced
exercises (`L-11` through `L-13`), the invariants a laboratory
arbiter enforces across every exercise, the incident doctrine a
candidate must follow if a laboratory invariant is breached, and the
submission and evaluation rubric the Sovereign Assessment Authority
applies to every laboratory submission. It is authored from the
production codebase and the sovereign operating doctrine of the Kore
Nation.

The laboratory exercises are conducted on a segregated `lab` corridor
plane that mirrors the production topology. The lab corridor plane
is administered by the Sovereign Examinations Board under Kore
Collective (Pty) Ltd, registration 2020/118214/07. Every laboratory
submission is LICK-signed, anchored on KoreChain, mirrored to the
Sovereign Audit Vault, and retained for the duration of the
credential plus a further twelve months.

The runbook is used by candidates (to pilot the exercises), by
laboratory arbiters (to conduct and mark the exercises), by the
Sovereign Assessment Authority (to calibrate and moderate the
marking), and by the Sovereign Audit Vault (to reconstitute
evidence on any Bond Court referral).

## 2. Sovereign Pillars Referenced

- **Fail-closed ingress.** Every laboratory exercise is conducted
  behind the same fail-closed gateway posture that governs
  production. A laboratory envelope that cannot be signed, cannot
  resolve a `CorridorManifest`, or cannot be entitled against the
  `GatewayPolicyScope` is rejected at the laboratory gateway — just
  as it would be in production.
- **APO state machine.** Every exercise that moves value moves it
  through `VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE`. No
  exercise permits a promotion without the evidence documented in
  the handbook §4.3.
- **Rail dispatcher.** Every exercise that dispatches on a rail uses
  `RailDispatcher` as the sole authority for rail selection. A
  candidate does not name a rail; a candidate names a corridor and
  a treasury intent, and the dispatcher resolves the rail.
- **Entitlement-aware gateway.** Every exercise is pinned to a
  specific persona and a specific entitlement matrix. An exercise
  that requires promotion to `SPENDABLE` requires a treasury
  counter-signature; the candidate does not hold that signature.
  The arbiter holds it.
- **Evidence brokerage.** Every submission is an `EvidenceBroker`
  pack, not a narrative. A narrative without the pack does not
  satisfy the exercise.
- **Active-active AKS posture.** Two of the advanced exercises
  deliberately exercise a regional failover; the candidate must
  demonstrate that the invariants of the Kore Nation hold across
  the failover.

## 3. Corridor Topology

### 3.1 Lab corridor plane

The laboratory corridor plane is a parallel deployment of the Kore
Nation production topology, run in two Azure regions with matching
AKS clusters under a single Traffic Manager profile
(`kore-lab-tm.trafficmanager.net`). The primary region is
`South Africa North` and the secondary region is
`Europe West`. The lab plane is operated by the Sovereign
Examinations Board and is gated from the production plane by a
dedicated sovereign network boundary.

The laboratory corridor plane exposes the following corridors used
in this runbook:

| Corridor id | Jurisdictions | Rails | Asset classes | Used in |
|---|---|---|---|---|
| `KE-LAB-ZA-INT-FIAT` | ZA / ZA | PASA, SARB-RTGS | ZAR retail, ZAR corporate | L-01, L-02, L-03, L-04 |
| `KE-LAB-ZA-SWIFT-USD` | ZA / US | SWIFT, Fedwire | USD corporate | L-05, L-06, L-07 |
| `KE-LAB-EUR-TARGET2` | DE / NL | TARGET2 | EUR corporate | L-08 |
| `KE-LAB-ZA-PAYMENT-ID` | ZA / ZA | PASA-PID | ZAR retail | L-09 |
| `KE-LAB-BRIDGE-STABLECOIN` | ZA / multichain | KoreBridge (internal liquidity) | USDT TRC-20, USDC ERC-20 | L-10, L-11 |
| `KE-LAB-CBDC-BOC` | ZA / CN | CBDC relay | CNY | L-12 |
| `KE-LAB-MULTI-REGION-FAILOVER` | ZA / EU | PASA, TARGET2 | ZAR, EUR | L-13 |

### 3.2 Laboratory vaults

| Vault id | Jurisdiction | Key family | Rotation cadence | Used in |
|---|---|---|---|---|
| `LAB-KORE-ZAR-500M` | ZA | `lab-zar-2025-Q1` | 90 days | L-01..L-04, L-09 |
| `LAB-KORE-USD-100M` | ZA (KoreTreasury) | `lab-usd-2025-Q1` | 90 days | L-05..L-07 |
| `LAB-KORE-EUR-100M` | ZA (KoreTreasury) | `lab-eur-2025-Q1` | 90 days | L-08, L-13 |
| `LAB-KORE-STABLE-50M` | ZA (KoreTreasury) | `lab-stable-2025-Q1` | 90 days | L-10, L-11 |
| `LAB-KORE-CNY-200M` | ZA (KoreTreasury) | `lab-cny-2025-Q1` | 90 days | L-12 |

### 3.3 Personas

Three laboratory personas are provisioned per candidate:

- `lab-operator-<candidate-id>` — entitled for `rail.pasa.dispatch`,
  `rail.rtgs.dispatch`, `rail.swift.dispatch`, `rail.target2.dispatch`,
  `bridge.dispatch.internal`, `apo.promote.dependable`,
  `apo.promote.available`, `sentinel.incident.open`. This is the
  persona used for dispatch, arbitration, and escalation.
- `lab-convenor-<candidate-id>` — entitled for
  `manifest.countersign`, `breakglass.open`, `sentinel.override`,
  `apo.promote.spendable.countersign`. Used only where the exercise
  requires a Convenor counter-signature; invoked by the arbiter on
  the candidate's behalf.
- `lab-auditor-<candidate-id>` — entitled for
  `evidence.slice`, `replay.ledger.read`, `audit.pack.sign`. Used
  in advanced exercises that simulate a regulator observer.

## 4. Pre-Flight Checklist

A candidate must complete every item before beginning any exercise.
The arbiter blocks the start of an exercise where any item is
unsatisfied.

1. **Bond of Honour re-affirmation.** The candidate states their
   operator handle and reads the Bond of Honour re-affirmation
   (section 7 of the candidate brief) aloud; the arbiter
   counter-signs.
2. **Persona inventory.** The candidate resolves all three lab
   personas, verifies the device-bound certificates, and confirms
   the entitlement matrix per §3.3.
3. **LICK key family.** The candidate verifies the current LICK
   key family is in rotation, the HSM-backed private key is
   reachable, and a canonical signing smoke test round-trips a
   200-byte payload with deterministic signature.
4. **CorridorManifest freshness.** The candidate fetches the
   current `CorridorManifest` digest from the manifest service and
   confirms it matches the digest the arbiter has pinned in the
   session brief.
5. **KoreVault health.** The candidate lists the five lab vaults
   per §3.2, confirms health is `OK`, confirms no cover breach,
   and confirms the key rotation counter matches.
6. **RailSync heartbeat.** The candidate confirms every rail
   required for the session's exercises is emitting a heartbeat
   within the 15-second cadence (`RailSync.HubNodeConnector`).
7. **GBCC monitor.** The candidate confirms the GBCC per-bank
   overrides are loaded for every counterparty bank used in the
   session (FNB, ABSA, Capitec, Deutsche, ABN AMRO, JPMorgan,
   Citibank, Investec — per the GBCC SLA matrix).
8. **KoreChain health.** The candidate pings the KoreChain orderer,
   confirms the block height is advancing, and confirms the
   external anchor cadence is on schedule (Bitcoin `OP_RETURN`,
   Ethereum `AnchorContract`, TRON `AnchorTx`).
9. **OmniView drift.** The candidate confirms the OmniView drift
   vector is zero across all five layers (edge, core, vault,
   chain, rail).
10. **Sentinel baseline.** The candidate confirms no active cases
    on the corridors used in the session; a pre-existing case
    forces the arbiter to re-provision the corridor.
11. **Replay ledger window.** The candidate confirms the replay
    ledger has a write window available; a saturated window
    forces the arbiter to extend the window.
12. **KoreID session.** The candidate's KoreID session is current
    within the last 15 minutes; PSD3 strong-customer-authentication
    factors (knowledge, possession, inherence where enrolled) are
    all green.
13. **Workstation attestation.** The candidate's workstation
    attestation (MDM, disk encryption, EDR heartbeat, clock
    skew within 100 ms of the sovereign time source) is green.
14. **Network path.** The candidate confirms the sovereign network
    path is green; VPN posture is enforced; no split tunnel is
    active.
15. **Observer presence.** Where a regulator observer is enrolled,
    the candidate confirms the observer is in the session and the
    `CASE_REGULATOR_OBSERVING` case is open.
16. **Evidence pack target.** The candidate confirms the evidence
    pack target (submission object store) is reachable and
    write-enabled for the session.
17. **Time synchronisation.** The candidate confirms the sovereign
    time source (Stratum-1 time appliance under Kore Treasury) is
    reachable and the workstation clock is within tolerance.
18. **Arbiter session.** The candidate confirms the arbiter's
    session is active; no arbiter means no exercise.

## 5. Laboratory Exercises

### 5.1 L-01 — Compose, sign and dispatch a PASA envelope

**Objective.** Demonstrate the end-to-end gateway → dispatcher →
rail ack flow on the `KE-LAB-ZA-INT-FIAT` corridor, PASA rail.

**Input.**

- Debtor: `LAB-KORE-ZAR-500M` vault, ZAR 250,000.00.
- Creditor: `lab-creditor-01` demand account at FNB, ZA.
- Instruction type: ISO 20022 PACS.008 (CBPR+ profile).

**Procedure.**

1. Compose the PACS.008 envelope. Generate a UETR per the
   canonical 36-character lowercase continuous alphanumeric format
   (no hyphens). Bind the envelope to the persona
   `lab-operator-<candidate-id>`.
2. LICK-sign the envelope. Attach the canonical signing string
   hash to the `EvidenceBroker` envelope slot.
3. Submit the envelope to `POST /v1/corridor/instruction` on
   `KoreNet.API`. Confirm 202 Accepted.
4. Poll the saga status; confirm the saga transitions to
   `ACKED` within 2.5 seconds.
5. Verify APO `VISIBLE → DEPENDABLE` on `LAB-KORE-ZAR-500M`.
6. Witness the PASA node-desk crossing; verify APO
   `DEPENDABLE → AVAILABLE`.
7. Arbiter counter-signs `AVAILABLE → SPENDABLE`.
8. Confirm the KoreChain double-anchor commits within 60 seconds.
9. Assemble the evidence pack: envelope, signatures, rail ack,
   node-desk crossing witness, KoreChain anchor, OmniView drift
   vector.

**Expected evidence.** Envelope hash, LICK fingerprint, UETR, saga
state transcript, APO transition ledger, rail ack, KoreChain anchor
reference, OmniView drift vector snapshot.

**Marking.** See §9. A pass requires all nine steps above and a
zero drift vector at close.

### 5.2 L-02 — Reject a malformed envelope

**Objective.** Demonstrate the fail-closed discipline.

**Input.** A PACS.008 envelope with a canonicalisation defect (the
candidate is given an envelope where the `CdtrAgt/FinInstnId/BICFI`
element is whitespace-padded, causing the canonical signing string
to drift).

**Procedure.**

1. Attempt to dispatch the envelope. Observe the
   `FailClosedInterceptor` halt.
2. Capture the gateway reject log; identify the field and the
   reason.
3. Record the `policy.denied` event and the associated Sentinel
   case (`CASE_OPENED`).
4. Author a rejection narrative: field, reason, corrective
   doctrine (§4.1.3 of the handbook), and a link to the
   canonicalisation rule (ISO 20022 canonicalisation guidance).
5. Submit the rejection narrative and the evidence pack (reject
   log, policy.denied event, Sentinel case reference) to the
   arbiter.

**Expected evidence.** Reject log, policy.denied KorePulse event,
Sentinel case id, narrative.

**Marking.** A pass requires correct field identification, correct
corrective doctrine, and a Sentinel case open-and-close record.

### 5.3 L-03 — Recover from an idempotent retransmission

**Objective.** Demonstrate the `IdempotencyTicket` and
`ReplayLedger` disciplines.

**Input.** A duplicate submission of the L-01 envelope.

**Procedure.**

1. Submit the envelope a second time with the same UETR.
2. Observe the `IdempotencyTicket` de-dup hit.
3. Confirm the `ReplayLedger` records the replay attempt with
   the reason `duplicate-uetr`.
4. Confirm the saga state is unchanged.
5. Confirm no rail dispatch is re-emitted and no APO promotion
   re-occurs.
6. Assemble the evidence pack: replay ledger entry, saga state
   transcript, RailSync dispatch ledger showing no re-emission.

**Expected evidence.** Replay ledger entry, saga snapshot,
dispatch ledger.

**Marking.** A pass requires a single rail dispatch and a single
APO promotion for the UETR across both submissions.

### 5.4 L-04 — Arbitrate an OmniView drift

**Objective.** Demonstrate the drift doctrine.

**Input.** A synthetic drift (the arbiter injects a vault ledger
entry that does not have a corresponding edge ledger entry).

**Procedure.**

1. Detect the drift on the OmniView dashboard.
2. Open a Sentinel case (`CASE_ESCALATED`).
3. Freeze the corridor (`Sentinel.TransactionState.FROZEN`).
4. Narrow the drift — identify the unreconciled ledger layer.
5. Trace the source to the synthetic injection.
6. Compose the reconciliation envelope.
7. Convenor counter-signs the reconciliation.
8. Apply the reconciliation; confirm drift returns to zero.
9. Close the Sentinel case.
10. Assemble the evidence pack: drift vector time series,
    Sentinel case trail, reconciliation envelope, drift-zero
    confirmation.

**Expected evidence.** Drift vector time series, Sentinel case
trail, reconciliation envelope, drift-zero confirmation, KoreChain
anchor of the reconciliation.

**Marking.** A pass requires correct drift narrowing, a quorum-gated
reconciliation, and a zero drift at close.

### 5.5 L-05 — Dispatch an MX PACS.008 on a SWIFT corridor

**Objective.** Demonstrate the MX dispatch discipline (ISO 20022
XML, production UETR full length, production TRN).

**Input.**

- Debtor: `LAB-KORE-USD-100M` vault.
- Creditor: `lab-creditor-05` demand account at JPMorgan, US.
- Instruction type: PACS.008 MX (ISO 20022) — **not** MT103 FIN.
- UETR: 36-character lowercase continuous alphanumeric, no hyphens.

**Procedure.**

1. Compose the PACS.008 MX. Confirm the TRN is in production
   format. Confirm the UETR is 36 characters, lowercase, no
   hyphens, and is not re-used.
2. LICK-sign; dispatch.
3. Confirm the RailDispatcher selects SWIFT.
4. Confirm the RailSync emits the MX message and the PACS.002
   ack returns.
5. Confirm the UETR is visible on the SWIFT GPI tracker (via
   the sovereign hub-node connector).
6. Confirm APO promotes per §4.3 on Fedwire IMAD/OMAD
   confirmation.
7. Assemble evidence: MX XML, PACS.002, GPI tracker view, IMAD,
   OMAD, KoreChain anchor.

**Expected evidence.** MX XML hash, PACS.002, GPI tracker output,
IMAD, OMAD, KoreChain anchor.

**Marking.** A pass requires an MX (not MT) envelope, a production
UETR format (36 chars, no hyphens), and the UETR visible on the
GPI tracker.

### 5.6 L-06 — Sentinel escalation drill

**Objective.** Demonstrate the Sentinel dual-enum model and the
escalation ladder.

**Input.** A synthetic policy breach: the candidate attempts a
dispatch on the `KE-LAB-ZA-SWIFT-USD` corridor outside the
corridor's defined operating window.

**Procedure.**

1. Observe the gateway halt.
2. Capture the `policy.denied` event.
3. Open the Sentinel case: `TransactionState: FAILED`; `SentinelState:
   CASE_OPENED → CASE_ESCALATED`.
4. Author the escalation narrative.
5. Convenor counter-signs the escalation.
6. Close the case: `SentinelState: CASE_CLOSED`.
7. Assemble evidence: policy.denied event, Sentinel case trail,
   narrative, KoreChain anchor.

**Expected evidence.** policy.denied event, Sentinel case trail,
narrative, KoreChain anchor.

**Marking.** A pass requires the correct dual-enum transitions
(the candidate must NOT cite a fabricated `LEGAL_HOLD`),
correct corrective doctrine, and a clean close.

### 5.7 L-07 — KoreChain anchor inspection

**Objective.** Demonstrate the double-anchor discipline.

**Input.** The evidence pack from L-05.

**Procedure.**

1. Retrieve the KoreChain anchor reference.
2. Inspect the Merkle inclusion proof.
3. Inspect the external anchors (Bitcoin `OP_RETURN`, Ethereum
   `AnchorContract`, TRON `AnchorTx`).
4. Verify the external anchors are committed within the target
   cadence.
5. Author a sovereign anchor narrative.
6. Submit to the arbiter.

**Expected evidence.** KoreChain anchor reference, Merkle proof,
external anchor references, cadence witness, narrative.

**Marking.** A pass requires all four anchor references, a valid
Merkle proof, and a correct cadence witness.

### 5.8 L-08 — TARGET2 dispatch in an EU corridor

**Objective.** Demonstrate a TARGET2 MX dispatch.

**Input.**

- Debtor: `LAB-KORE-EUR-100M` vault.
- Creditor: `lab-creditor-08` demand account at Deutsche Bank, DE.
- Instruction type: PACS.008 MX (TARGET2 profile).

**Procedure.**

1. Compose and LICK-sign the envelope.
2. Dispatch.
3. Confirm the RailDispatcher selects TARGET2.
4. Confirm the TARGET2 confirmation returns.
5. Confirm the GBCC per-bank posture for Deutsche Bank is
   honoured (GBCC_RISK_CLASS: MEDIUM_LOW, SLA_POSTING_MAX: 24h).
6. Confirm APO promotes per §4.3.
7. Assemble evidence.

**Expected evidence.** MX XML hash, TARGET2 ack, GBCC posture
snapshot, APO transition ledger, KoreChain anchor.

**Marking.** A pass requires correct GBCC posture honouring.

### 5.9 L-09 — PASA Payment-ID dispatch

**Objective.** Demonstrate the PASA Payment-ID rail.

**Input.** A PASA-PID instruction on the `KE-LAB-ZA-PAYMENT-ID`
corridor, creditor at Capitec.

**Procedure.**

1. Compose, sign, dispatch.
2. Confirm the RailDispatcher selects PASA-PID.
3. Confirm the real-time acknowledgement returns.
4. Note Capitec's GBCC posture (GBCC_RISK_CLASS: VERY_HIGH,
   SLA_POSTING_MAX: 2h, EARLY_ESCALATION: IMMEDIATE).
5. Demonstrate the candidate would exit on first SLA breach per
   the GBCC global rule.
6. Assemble evidence.

**Expected evidence.** PASA-PID ack, GBCC posture snapshot, APO
transition ledger.

**Marking.** A pass requires a correct Capitec posture and a
narrated exit-on-first-breach discipline.

### 5.10 L-10 — Internal liquidity bridge dispatch (cryptohost)

**Objective.** Demonstrate the internal liquidity discipline for
cryptohost operations — **not** a SWIFT FIN emission.

**Input.** A cryptohost transfer on the
`KE-LAB-BRIDGE-STABLECOIN` corridor: ZAR from
`LAB-KORE-ZAR-500M` into USDT TRC-20 inventory via the KoreBridge
internal liquidity bridge (the Vale bridge cryptohost posture).

**Procedure.**

1. Compose the cryptohost envelope; bind to the KoreBridge
   internal liquidity path — do not emit a SWIFT MT103 FIN file.
2. LICK-sign.
3. KoreBridge opens an HTLC pair: fiat leg on the ZAR vault
   (PayLockX encumbrance), crypto leg on USDT TRC-20.
4. Confirm the bridge attestation.
5. Confirm the claim proof within the ClaimProofWindow.
6. Confirm the APO pipeline across both legs.
7. Assemble evidence: bridge attestation, HTLC preimage, TRON
   `AnchorTx`, KoreChain anchor.

**Expected evidence.** Bridge attestation, HTLC preimage, TRON
`AnchorTx`, KoreChain anchor, APO transition ledger, PayLockX
encumbrance/release pair.

**Marking.** A pass requires NO SWIFT FIN emission, a valid
HTLC preimage, and a valid TRON anchor.

## 6. Advanced Exercises

### 6.1 L-11 — BreakGlass lift of a FROZEN terminal

**Objective.** Demonstrate the quorum-gated override discipline.

**Input.** A FROZEN corridor instruction (arbiter sets it up
beforehand; candidate inherits).

**Procedure.**

1. Verify the external authority envelope.
2. Open a `BreakGlassProcedure` instance.
3. Author the lift envelope; LICK-sign.
4. Convenor counter-signs; Sovereign Auditor counter-signs.
5. Confirm the Sentinel override transitions from
   `CASE_ESCALATED` to `CASE_SOVEREIGN_OVERRIDE`.
6. Confirm the `TransactionState` transitions from `FROZEN` back
   to the prior in-flight state.
7. Resume the saga.
8. Anchor the lift on KoreChain.
9. Assemble evidence.

**Expected evidence.** External authority envelope, three LICK
signatures, Sentinel override event, KoreChain lift anchor, drift
vector snapshot at lift.

### 6.2 L-12 — CBDC relay dispatch

**Objective.** Demonstrate a CBDC relay on the Bank of China
bridge corridor.

**Input.** A CBDC envelope on `KE-LAB-CBDC-BOC`.

**Procedure.**

1. Compose, LICK-sign, dispatch.
2. RailDispatcher selects CBDC relay via the Bank of China
   bridge.
3. Confirm the relay ack within 2.5 seconds.
4. Confirm the APO pipeline.
5. Assemble evidence.

**Expected evidence.** CBDC relay ack, bridge attestation,
KoreChain anchor, APO transition ledger.

### 6.3 L-13 — Active-active regional failover drill

**Objective.** Demonstrate the Kore Nation tolerates a regional
failover without evidence corruption.

**Input.** An active saga in the primary region
(`South Africa North`). The arbiter simulates a regional failure
(health probe red on the primary).

**Procedure.**

1. Observe the Traffic Manager probe transition.
2. Confirm the saga replays on the secondary region
   (`Europe West`) with the same UETR and the same envelope hash.
3. Confirm the ReplayLedger shows no duplicate dispatch.
4. Confirm OmniView drift returns to zero within 60 seconds.
5. Assemble evidence: probe history, replay ledger, drift vector
   time series, saga re-execution transcript.

**Expected evidence.** Traffic Manager probe history, ReplayLedger
cross-region diff, OmniView drift vector time series, saga
re-execution transcript.

### 6.4 L-14 — GBCC posture drill across eight banks

**Objective.** Demonstrate the GBCC Authority per-bank override
discipline at Practitioner depth.

**Input.** Eight envelopes dispatched against eight counterparty
banks: FNB, ABSA, Capitec, Investec, Deutsche Bank, ABN AMRO,
JPMorgan, Citibank. The arbiter injects a synthetic SLA-posting
breach on each corridor at the prescribed GBCC SLA band.

**Procedure.**

1. Dispatch all eight envelopes. Confirm the RailDispatcher
   resolves the correct rail for each counterparty.
2. At T+0, witness the GBCC overlay attach to each corridor.
3. At T+2h on the Capitec corridor, observe
   `GBCC_FORCE_WITHDRAWAL_PREP`; narrate the posture.
4. At T+2h on the FNB corridor, observe `Ops + Sentinel monitor`;
   narrate.
5. At T+6h on the FNB corridor, observe
   `GBCC_FORCE_WITHDRAWAL_PREP`; narrate. At T+6h on the Capitec
   corridor, observe `EXECUTE_WITHDRAWAL(LIVE)`; demonstrate the
   exit-on-first-breach discipline.
6. At T+6h on the Investec corridor, observe the
   `GBCC_TREASURY_ESCALATION`. Narrate.
7. At T+12h on the Capitec corridor, observe `ROUTE_EXIT`; narrate.
8. At T+24h on the ABSA corridor, observe
   `GBCC_COMPLIANCE_ESCALATION`; narrate.
9. At T+24h on the Citibank corridor, observe `GBCC_LEGAL_PREP`;
   narrate.
10. Assemble the evidence pack: GBCC overlay snapshots at each SLA
    band, the narrated posture at each band, the final regulator
    pack (where generated), and the Honour Ledger entries.

**Expected evidence.** GBCC overlay snapshots for all eight banks,
posture narratives, regulator packs where the corridor escalated
that far, Honour Ledger entries for each breach.

**Marking.** A pass requires correct SLA-band identification,
correct posture narration, and a demonstrated exit-on-first-breach
on the Capitec corridor. A Distinction requires a clean narration
across all eight corridors with a single evidence pack.

### 6.5 L-15 — Sovereign audit replay under regulator observer

**Objective.** Demonstrate the §5.5 flow with a candidate piloting
the replay under a live regulator observer.

**Input.** A closed corridor from a previous session (UETR
preserved from L-01). A regulator observer persona (simulated by
the arbiter's `lab-auditor-<candidate-id>` persona) is enrolled on
the session.

**Procedure.**

1. Retrieve the `EvidenceBroker` pack and the `ReplayLedger` slice
   for the UETR.
2. Retrieve the Fabric.Data persistence dump at the closing epoch.
3. Author the replay envelope; LICK-sign it.
4. `SagaReplay` replays the saga deterministically. Capture the
   replay transcript.
5. Compare the replay state to the closing state; confirm
   bit-identity.
6. Recompute the OmniView drift vector; confirm zero.
7. Re-verify the KoreChain Merkle inclusion proofs; confirm
   consistency across Bitcoin `OP_RETURN`, Ethereum
   `AnchorContract`, and TRON `AnchorTx`.
8. Assemble the audit pack; LICK-sign with the
   `lab-auditor-<candidate-id>` persona (invoked by the arbiter).
9. Deliver the pack on the observer channel; anchor the delivery
   on KoreChain.
10. Record the observer response in the Honour Ledger.

**Expected evidence.** Replay transcript, bit-identity witness,
drift vector snapshot, KoreChain re-verification, audit pack,
observer delivery anchor.

**Marking.** A pass requires bit-identity, zero drift, and a
clean audit pack delivery. A Distinction requires the candidate to
narrate each step in sovereign prose and to cite the relevant
Sentinel state at every transition.

## 7. Laboratory Invariants

The arbiter enforces the following invariants across every
exercise. A breach of any invariant aborts the exercise, opens a
Sentinel case on the candidate, and is recorded in the Honour
Ledger.

1. **No envelope unsigned.** Every envelope leaves the candidate
   console LICK-signed.
2. **No UETR reused.** A UETR is generated once; it is 36
   characters, lowercase, continuous alphanumeric, no hyphens.
3. **No APO skip.** An APO promotion skipping a state is an
   immediate fail.
4. **No rail chosen by the candidate.** The rail is chosen by the
   dispatcher.
5. **No premature visibility.** A credit is not posted on the
   creditor account until the PASA node-desk crossing is
   witnessed (for ZAR corridors) or the analogous rail
   confirmation (Fedwire IMAD/OMAD, TARGET2 ack, CBDC ack).
6. **No drift tolerated.** A non-zero OmniView drift vector at
   close is an immediate fail.
7. **No unanchored close.** A saga closes only after the
   KoreChain double-anchor is committed.
8. **No arbiter override.** An arbiter does not perform the
   candidate's steps; the arbiter holds the treasury
   counter-signature and the Convenor counter-signature, and
   performs them on request and never on initiative.
9. **No device outside the session.** A candidate does not leave
   their workstation during a running saga; the workstation
   attestation must remain green throughout.
10. **No Bond breach.** An Honour breach (e.g. persona sharing,
    evidence concealment, SLA-breach concealment) aborts the
    session, is referred to the Bond Court, and is recorded in
    the Honour Ledger.

## 8. Incident Doctrine

If a laboratory invariant is breached, or if the candidate
observes a laboratory environment failure (rail outage, KoreChain
outage, KoreVault outage), the following sequence is enforced.

1. **Halt.** The candidate halts all dispatch. The
   `FailClosedInterceptor` halts any in-flight envelope.
2. **Declare.** The candidate declares the incident on the
   arbiter channel. The declaration includes the corridor, the
   UETR, the observed symptom, and the candidate's hypothesis.
3. **Open.** The arbiter opens a Sentinel case
   (`CASE_OPENED → CASE_ESCALATED`).
4. **Preserve.** The candidate preserves the evidence as it
   stands — no remediation before the arbiter authorises it.
5. **Narrate.** The candidate authors an incident narrative:
   corridor, UETR, symptom, cause (if known), remediation plan.
6. **Authorise.** The arbiter authorises remediation or
   rollback.
7. **Resolve.** The candidate applies the remediation under the
   arbiter's supervision.
8. **Close.** The arbiter closes the Sentinel case.
9. **Anchor.** The incident and its resolution are anchored on
   KoreChain.
10. **Debrief.** The candidate is debriefed at the end of the
    session; the debrief is attached to the evidence pack.

## 9. Submission & Evaluation Rubric

### 9.1 Submission shape

Every laboratory submission is an `EvidenceBroker` pack,
LICK-signed by the candidate, with the following slots:

| Slot | Contents |
|---|---|
| `envelope.json` | Canonicalised instruction envelope |
| `envelope.lick.sig` | LICK signature over the canonicalised envelope |
| `saga.transcript.json` | Saga step trace with timestamps |
| `apo.ledger.json` | APO transition ledger |
| `rail.ack.*` | Rail acknowledgements (PACS.002, IMAD/OMAD, TARGET2 ack, PASA-PID ack, CBDC relay ack, bridge attestation) |
| `korechain.anchor.json` | KoreChain anchor reference and inclusion proof |
| `omniview.drift.json` | OmniView drift vector at close |
| `sentinel.case.json` | Sentinel case trail (where an incident occurred) |
| `narrative.md` | Sovereign narrative (at least 300 words) |
| `candidate.sig` | Candidate LICK signature over the pack |

### 9.2 Rubric

| Band | Score | Criteria |
|---|---|---|
| Distinction | 82–100 | All steps executed on first attempt; evidence complete; narrative articulates each transition in sovereign prose; no invariant breached. |
| Merit | 70–81 | All steps executed with at most one re-attempt; evidence complete; narrative covers each transition. |
| Pass | 65–69 | All steps executed; minor evidence gaps closed within the arbiter's window; narrative present but brief. |
| Fail | <65 | Any invariant breached, any evidence slot missing, any APO skip, any unanchored close. |

### 9.3 Moderation

Every laboratory submission is second-marked by a Sovereign
Moderator before the result is final. A third-mark is invoked where
the first two markers disagree by more than six points. The final
mark is anchored on KoreChain.

### 9.4 Appeals

A candidate may appeal a laboratory mark within fifteen sovereign
business days. The appeal is heard by the Sovereign Assessment
Authority. The original evidence pack is replayed; the drift vector
is recomputed; the anchors are re-verified. The appeal outcome is
anchored and mirrored to the Honour Ledger.

## 9.A Evidence pack anatomy — anchoring, slotting and signing

Every laboratory submission carries the same anatomy across ten
mandatory slots, plus conditional slots for incident and
bridge-specific evidence. A Practitioner must be able to assemble
the pack without reference to any template on the day of the
laboratory.

### 9.A.1 Mandatory slots

| Slot id | Filename | Signed by |
|---|---|---|
| `S-01` | `envelope.json` | candidate |
| `S-02` | `envelope.lick.sig` | candidate (HSM-backed key) |
| `S-03` | `saga.transcript.json` | candidate |
| `S-04` | `apo.ledger.json` | candidate |
| `S-05` | `rail.ack.*` | counterparty; witnessed by candidate |
| `S-06` | `korechain.anchor.json` | KoreChain orderer; witnessed by candidate |
| `S-07` | `omniview.drift.json` | OmniView; witnessed by candidate |
| `S-08` | `narrative.md` | candidate |
| `S-09` | `candidate.sig` | candidate (final sign-off) |
| `S-10` | `arbiter.countersig` | arbiter |

### 9.A.2 Conditional slots

| Slot id | Filename | Trigger |
|---|---|---|
| `S-11` | `sentinel.case.json` | incident or escalation |
| `S-12` | `gbcc.overlay.json` | corridor crosses a GBCC SLA band |
| `S-13` | `htlc.preimage.json` | bridge exercise |
| `S-14` | `bridge.attestation.json` | bridge exercise |
| `S-15` | `external.authority.envelope.json` | breakglass lift |
| `S-16` | `convenor.countersig` | breakglass lift or SPENDABLE promotion |
| `S-17` | `auditor.countersig` | audit replay |
| `S-18` | `regulator.observer.channel.json` | regulator observer present |

### 9.A.3 Signing order

1. Candidate signs the envelope (`S-02`).
2. Candidate signs the pack (`S-09`).
3. Arbiter counter-signs the pack (`S-10`).
4. Convenor counter-signs where required (`S-16`).
5. Auditor counter-signs where required (`S-17`).
6. KoreChain anchors the final signed pack.

## 9.B Laboratory timekeeping

Every laboratory session runs under the sovereign time source — a
Stratum-1 time appliance held by Kore Treasury. The candidate's
workstation clock is required to be within 100 ms of the sovereign
time source at all times. The arbiter will halt a session if the
clock skew exceeds 100 ms.

Exercise clocks are measured against the sovereign time source. A
timeline graph is included in the final evidence pack for every
exercise, plotting:

- T₀ — envelope composition complete.
- T₁ — envelope signed.
- T₂ — envelope accepted at the gateway (`202 Accepted`).
- T₃ — saga `ACKED`.
- T₄ — rail ack received.
- T₅ — APO `VISIBLE → DEPENDABLE`.
- T₆ — node-desk crossing witnessed (where applicable).
- T₇ — APO `DEPENDABLE → AVAILABLE`.
- T₈ — treasury counter-signature.
- T₉ — APO `AVAILABLE → SPENDABLE`.
- T₁₀ — saga close.
- T₁₁ — KoreChain double-anchor committed.
- T₁₂ — external anchors (Bitcoin, Ethereum, TRON) committed.

Deviation from the expected cadence is a laboratory signal, not
necessarily a laboratory fail. The arbiter reads the cadence and
narrates it.

## 10. References

1. KoreNet.API Whitepaper — sovereign gateway, ingress posture.
2. KoreOrchestrator Whitepaper — saga engine.
3. KoreVault Whitepaper — APO pipeline.
4. RailSync Whitepaper — rail dispatch and evidence brokerage.
5. KoreChain Whitepaper — double anchor.
6. Sentinel Whitepaper — dual-enum model.
7. LICK Whitepaper — envelope canonicalisation.
8. OmniView Whitepaper — five-layer drift.
9. KoreID Whitepaper — persona and entitlement.
10. GBCC Authority Whitepaper — per-bank overrides.
11. KORS GoLive Whitepaper — 19-section autonomous activation
    pipeline.
12. ISO 20022 CBPR+ Usage Guidelines.
13. SWIFT CSP Framework.
14. FATF Recommendation 16.
15. PSD3 SCA framework.
16. BIS PFMI.
17. PASA PCH rules.
18. SARB-RTGS participant manual.
19. TARGET2 participant manual.
20. Fedwire IMAD/OMAD specification.

## 10.A Corridor-to-regulator cross-reference

| Corridor id | Primary rail | Regulator(s) observed | GBCC posture reference |
|---|---|---|---|
| `KE-LAB-ZA-INT-FIAT` | PASA / SARB-RTGS | SARB, FSCA | FNB / ABSA / Capitec / Investec |
| `KE-LAB-ZA-SWIFT-USD` | SWIFT / Fedwire | OCC, FED | JPMorgan / Citibank |
| `KE-LAB-EUR-TARGET2` | TARGET2 | BaFin, ECB | Deutsche / ABN AMRO |
| `KE-LAB-ZA-PAYMENT-ID` | PASA-PID | SARB, FSCA | Capitec |
| `KE-LAB-BRIDGE-STABLECOIN` | KoreBridge internal liquidity | FATF Rec 16, JMLSG | — (non-bank bridge) |
| `KE-LAB-CBDC-BOC` | CBDC relay | PBoC, SARB | Bank of China |
| `KE-LAB-MULTI-REGION-FAILOVER` | PASA + TARGET2 | SARB, ECB | multi-bank |

## 10.B Candidate pre-read

Before the laboratory session the candidate must have read:

- Handbook §4 (five anchor modules) in full.
- Handbook §5 (cross-module flows) in full.
- Handbook §6 (regulatory anchors) §6.1–6.5.
- Handbook §7 (concept catalogue) §7.1–7.18 and §11.A.
- KoreNet.API whitepaper §1–8.
- KoreVault whitepaper §1–6.
- Sentinel whitepaper §1–3.
- LICK whitepaper §1–4.

The arbiter may challenge the candidate on any of the above at the
pre-flight checkpoint. A candidate who cannot answer a challenge
question at checkpoint level is deferred to the next session.

## 11. Closing Statement

This runbook is the operational conscience of the Core Platform
Practitioner credential. A candidate who completes every exercise
in these pages under arbiter supervision, who preserves every
invariant, who refuses every shortcut, and who anchors every
submission on KoreChain, has demonstrated that they are fit to
pilot the sovereign gateway, the saga engine, the custody surface,
the APO pipeline and the signing envelope of the Kore Nation.

The runbook is administered by the Sovereign Examinations Board
under Kore Collective (Pty) Ltd, registration 2020/118214/07,
and is reviewed annually by the Kore Academy faculty board.

Every laboratory session closes on the six canonical sovereign
operational signals. A session is certified as successful only
where every signal is green at close.

1. **Ledger progression.** CoreLedger advances
   `PENDING → POSTED → SETTLED`. KoreLedger advances
   `SYNCED → ANCHORED → VERIFIED`. No regression is tolerated.
2. **No duplication.** A single KoreID has at most one `POSTED`
   entry per instruction. A single UETR has at most one
   settlement attempt.
3. **Bank acknowledgements.** Ops ACK and SWIFT/rail ACK counters
   increment on dispatch. Silence is a signal, not a fail.
4. **Error buckets.** `compliance_blocked`, `schema_reject`, and
   `beneficiary_unmapped` are zero at close.
5. **Human gates triggered.** Tier-A events pause and wait for a
   human counter-signature; they do not auto-resolve.
6. **Audit artefact emission.** Evidence proof packs generate
   continuously and their hashes are anchored.

A candidate who closes every exercise on all six green signals has
acquitted the laboratory session and is eligible to proceed to the
written and viva stages of the credential.

A candidate who closes any exercise on a non-green signal is
referred to the next laboratory sitting. Referral is not a
punishment; it is a feature of the sovereign doctrine. A Practitioner
who is not yet ready to watch the corridor in production should not
be placed on watch; the laboratory is the last line of defence
before production, and the laboratory holds the line.

A candidate who commits an Honour breach during a laboratory
session is referred to the Bond Court, regardless of the laboratory
result. The Bond Court hears the matter within fifteen sovereign
business days. A finding against the candidate is recorded in the
Honour Ledger and the credential is not issued.
