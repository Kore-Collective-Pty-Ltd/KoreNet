# Kore Academy — Core Platform — Associate (KN-A-CP) — Laboratory Corridor Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the laboratory
component of the Kore Academy Core Platform Associate credential. It
defines the sandbox corridor topology, the credentials and handles
issued to the candidate, the pre-flight checklist, the ten numbered
lab exercises (`L-01 … L-10`), three advanced exercises marked
out-of-scope for Associate but referenced for onward study, the
invariants the corridor preserves, incident doctrine, and the
submission-and-evaluation rubric.

The runbook is authored from the production codebase and sovereign
operating doctrine of the Kore Nation. The sandbox corridor is a
scale model of the production corridor topology: same gateway
middleware chain, same LICK signing envelope, same
`TransactionState` enum, same `ApoState` enum, same `SentinelState`
enum, same `EvidenceBroker` contract. The only difference is that
the sandbox issues synthetic counterparties and routes submissions
to a test-net bank of rail adapters rather than production rails.

Every lab exercise produces deposit-grade evidence that the
candidate is required to lodge into the evidence envelope defined
in the syllabus. Evidence is LICK-signed, anchored on the sandbox
KoreChain, and retained for seven years.

## 2. Sovereign Pillars

1. **Corridor fidelity.** The sandbox corridor behaves like the
   production corridor in every doctrinally material respect.
2. **Attributable evidence.** Every exercise deposit is attributable
   to a single candidate persona and can be verified by a third
   examiner.
3. **Invariant preservation.** The lab preserves the sovereign
   invariants (no LICK re-use, no cross-corridor bleed, unbroken
   audit chain) at every step.
4. **Fail-closed under drill.** Deliberate drill failures are
   admitted, but the corridor itself fails closed on any
   non-drilled failure condition.
5. **Bond of Honour.** Candidates labour under the full Bond of
   Honour in the lab as in production.
6. **Reset discipline.** The corridor is reset between cohorts and
   between sittings; no state bleeds across candidates.
7. **Incident observability.** Every anomaly is surfaced on the
   lab observability dashboard; the instructor observes in real
   time.

## 3. Corridor Topology

The sandbox corridor is the Kore Academy Core Platform sandbox —
codename `lab-cp-a`. It is a dedicated deployment of the
`akskoreneet` stack against synthetic rails. It is isolated from
production by network policy and by sovereign policy; cross-corridor
bleed is a gross breach of the Bond of Honour.

### 3.1 What the candidate is issued

On admission to the lab cohort, each candidate is issued:

1. A sandbox KoreID persona
   (`persona:kn:sandbox:ka-cp-a:<candidate-ref>`).
2. A sandbox KorePassport carrying the `CitizenOnly` tier.
3. A LICK signing key handle
   (`lick-cp-sandbox-<candidate-ref>-<family>`), HSM-bound in the
   sandbox Key Vault. The candidate never sees the key material —
   the handle is exposed through the sovereign client SDK.
4. A sandbox KoreVault compartment
   (`compartment:sandbox:ka-cp-a:<candidate-ref>`) with an initial
   synthetic balance of ZAR 50,000,000 at APO state
   `AVAILABLE (2)`.
5. A sandbox corridor manifest bundle at
   `corridor:sandbox:ka-cp-a`, permitting the rails `SWIFT`, `RTGS`,
   `CBDC`, and `BTC_FIAT` for asset class `FIAT` and `NCD`.
6. A sandbox KoreChain validator handle in view-only mode, allowing
   the candidate to read but not sign chain events.
7. A sandbox observability dashboard account, read-only, scoped to
   the candidate's UETRs.
8. An evidence envelope store under the candidate persona,
   append-only.

### 3.2 Port map

The sandbox endpoints exposed to the candidate are:

| Handle | Purpose | Port |
|--------|---------|------|
| `api.sandbox.korenet.cloud` | Gateway ingress | 443 |
| `hooks.sandbox.korenet.cloud` | Hooks ingress for counterparty acknowledgements | 443 |
| `observability.sandbox.korenet.cloud` | Observability dashboard | 443 |
| `chain.sandbox.korenet.cloud` | KoreChain validator read-only | 443 |
| `keyvault.sandbox.korenet.cloud` | LICK handle broker | 443 |

All sandbox traffic is TLS 1.3 with sovereign mutual-TLS
enforcement; the candidate's workstation certificate is provisioned
at admission.

### 3.3 Credentials handling policy

- Credentials are issued in a sealed envelope at admission.
- The candidate signs a credential-custody acknowledgement on
  admission.
- Credentials expire at the end of the cohort.
- Sharing credentials is a Bond of Honour breach.
- Loss of credentials is reported within 1 hour to the lab
  invigilator; the credential is revoked and a fresh one issued
  (with a note on the Honour Ledger).

### 3.4 Reset discipline

- The sandbox corridor is reset between cohorts.
- Between individual sittings (for example, a morning and an
  afternoon sitting), the candidate's persona is refreshed with a
  fresh LICK key family handle.
- Evidence from a reset cohort is archived into the Academy
  evidence store for seven years; it is not discarded.

## 4. Pre-Flight Checklist

The candidate must complete the following 16 pre-flight checks
before starting any lab exercise. The checklist is signed by the
candidate and countersigned by the lab invigilator.

1. KoreID persona issued and verifiable in the sandbox directory.
2. KorePassport tier is `CitizenOnly` and not expired.
3. LICK key family handle is active and not in rotation window.
4. Sandbox KoreVault compartment exists and is funded.
5. Sandbox corridor manifest bundle is loaded and version pinned.
6. Sandbox KoreChain validator handle is reachable (read).
7. Sandbox observability dashboard account is reachable.
8. Sovereign client SDK is installed on the candidate workstation.
9. Workstation clock is NTP-synced (drift < 1 second).
10. Workstation certificate is installed and mTLS negotiates
    against `api.sandbox.korenet.cloud`.
11. Evidence envelope store is reachable and append-only writes
    succeed.
12. Bond of Honour affirmation recorded for the sitting.
13. Incident-contact channel (invigilator) is known and tested.
14. Candidate has read the runbook §5 through §9 in full.
15. Candidate has read the handbook §4 (module deep-dive) in full.
16. Candidate has read the handbook §5 (cross-module flows) in
    full.

A candidate may not begin Lab L-01 until all 16 checks are
signed off.

## 5. Lab Exercises

Each exercise is numbered `L-0N`. Each carries a credential outcome
ID mapping, pre-conditions, sovereign commands or endpoint calls,
expected observable state (the UV tier, `TransactionState`, and any
ledger hashes), pass criteria, failure branches with corrective
doctrine, evidentiary artefacts to deposit, and an estimated time
budget.

### 5.1 L-01 — Sandbox onboarding and envelope hand-inspection

- **Outcome.** LO-CP-A-02, LO-CP-A-16.
- **Pre-conditions.** Pre-flight complete.
- **Commands.**

  ```
  sovctl whoami
  sovctl corridor show corridor:sandbox:ka-cp-a
  sovctl manifest show corridor:sandbox:ka-cp-a
  sovctl vault show compartment:sandbox:ka-cp-a:<ref>
  ```

- **Expected state.** Identity resolved. Corridor manifest
  version returned. Compartment balance equal to the admission
  snapshot.
- **Pass criteria.** Candidate identifies, unprompted, the
  sovereign pillars from the manifest, and names the
  `FailClosedInterceptor` as the ingress gatekeeper.
- **Failure branches.** If `sovctl whoami` fails, the persona
  was not admitted; invigilator reissues.
- **Evidentiary artefacts.** `whoami` output, manifest hash,
  compartment snapshot, candidate's signed affirmation that
  the pillars are understood.
- **Time budget.** 45 minutes.

### 5.2 L-02 — LICK signing and ingress admission

- **Outcome.** LO-CP-A-03, LO-CP-A-04.
- **Pre-conditions.** L-01 complete.
- **Commands.**

  ```
  sovctl envelope new --type=transfer.initiate \
    --amount=ZAR1000 --corridor=corridor:sandbox:ka-cp-a
  sovctl envelope canonicalise < envelope.json
  sovctl envelope sign \
    --kid=lick-cp-sandbox-<ref>-2026Q2 < canonical.json
  sovctl envelope submit --endpoint=api.sandbox.korenet.cloud
  ```

- **Expected state.** Gateway returns `201 Accepted` with
  `TransactionState=CREATED (0)` and a UETR.
- **Pass criteria.** Candidate identifies the `X-LICK-Signature`,
  `X-LICK-Kid`, `X-LICK-Timestamp` headers on the admission
  response, and maps them to the handbook §4.5 contract.
- **Failure branches.** `policy.denied` for signature → inspect
  canonical body; re-sign. `policy.denied` for timestamp →
  NTP-check workstation.
- **Evidentiary artefacts.** Envelope body, canonical body,
  signature header set, admission response, observability
  trace.
- **Time budget.** 90 minutes.

### 5.3 L-03 — SovereignHeader and persona binding

- **Outcome.** LO-CP-A-04, LO-CP-A-05.
- **Pre-conditions.** L-02 complete.
- **Commands.**

  ```
  sovctl envelope submit --header-probe=true \
    --envelope=envelope.json
  sovctl header show --trace=<trace-id>
  ```

- **Expected state.** The `SovereignHeader` is resolved with
  the candidate persona, device, geographic origin, and policy
  hash. The gateway admits.
- **Pass criteria.** Candidate explains the binding between
  the persona and the device, and recognises the
  `policy.denied` response when the header is omitted.
- **Failure branches.** Omission of the `SovereignHeader`
  returns a deterministic `policy.denied` with
  `reason=header.missing`.
- **Evidentiary artefacts.** Header set, denial response for
  the omission drill, admission response for the correct call.
- **Time budget.** 60 minutes.

### 5.4 L-04 — Entitlement scope resolution

- **Outcome.** LO-CP-A-05, LO-CP-A-12.
- **Pre-conditions.** L-03 complete.
- **Commands.**

  ```
  sovctl envelope submit \
    --entitlement=sandbox.initiate \
    --rail=SWIFT --corridor=corridor:sandbox:ka-cp-a
  sovctl envelope submit \
    --entitlement=sandbox.initiate \
    --rail=RTGS --corridor=corridor:sandbox:ka-cp-a
  sovctl envelope submit \
    --entitlement=sandbox.initiate \
    --rail=CBDC --corridor=corridor:sandbox:ka-cp-a
  ```

- **Expected state.** The first and third admit; the second
  is denied with `reason=scope.corridor_rail_mismatch` (the
  sandbox corridor admits SWIFT and CBDC for FIAT but not
  RTGS for FIAT in this lab exercise — the manifest is
  deliberately constrained).
- **Pass criteria.** Candidate reads the
  `gw_policy_decision` rows and explains the triple
  (entitlement, rail, corridor) resolution.
- **Failure branches.** Admissions that were expected to be
  denied indicate a manifest drift; invigilator reloads.
- **Evidentiary artefacts.** Policy decision rows for all
  three submissions; candidate's signed explanation.
- **Time budget.** 90 minutes.

### 5.5 L-05 — APO promotion walk-through

- **Outcome.** LO-CP-A-01, LO-CP-A-11.
- **Pre-conditions.** L-04 complete.
- **Commands.**

  ```
  sovctl envelope submit --type=transfer.initiate \
    --amount=ZAR1000000 --rail=SWIFT \
    --corridor=corridor:sandbox:ka-cp-a
  sovctl uetr follow <uetr>
  ```

- **Expected state.** The UETR walks through the
  `TransactionState` axis
  (`CREATED (0) → PENDING (1) → VALIDATED (2) → AUTHORISED (3) →
  IN_PROGRESS (4) → DISPATCHED (5) → ACKNOWLEDGED (6) → SETTLED (7)`)
  and the `ApoState` axis
  (`VISIBLE (0) → DEPENDABLE (1) → AVAILABLE (2) → SPENDABLE (3)`).
  Every promotion is recorded with an evidence hash.
- **Pass criteria.** Candidate narrates, by voice or in
  writing, every state transition and cites the evidence that
  drove each promotion.
- **Failure branches.** If `IN_PROGRESS (4)` escalates to
  `STALLED (10)` during the exercise, the candidate must
  recognise the timer escalation and document it.
- **Evidentiary artefacts.** UETR trace, state-transition log,
  evidence hashes, KoreChain anchor references.
- **Time budget.** 120 minutes.

### 5.6 L-06 — RailDispatcher determinism

- **Outcome.** LO-CP-A-08.
- **Pre-conditions.** L-05 complete.
- **Commands.**

  ```
  sovctl envelope submit --rail-hint=auto \
    --corridor=corridor:sandbox:ka-cp-a --amount=ZAR1000000
  sovctl envelope submit --rail-hint=auto \
    --corridor=corridor:sandbox:ka-cp-a --amount=ZAR1000000
  sovctl dispatch show <uetr-1> <uetr-2>
  ```

- **Expected state.** Both envelopes are dispatched on the
  same rail (deterministic under the same corridor, amount,
  currency, and charge-bearer).
- **Pass criteria.** Candidate identifies the determinism
  property and names the dispatcher subsystem.
- **Failure branches.** If the rails differ, the dispatcher
  is mis-configured; invigilator escalates.
- **Evidentiary artefacts.** Two UETRs' dispatch records.
- **Time budget.** 60 minutes.

### 5.7 L-07 — PACS.008 hand-inspection

- **Outcome.** LO-CP-A-07.
- **Pre-conditions.** L-06 complete.
- **Commands.**

  ```
  sovctl envelope dump --format=pacs008 <uetr>
  ```

- **Expected state.** The PACS.008 body is produced. The
  candidate hand-inspects for the required CBPR+ fields:
  `MsgId`, `CreDtTm`, `NbOfTxs`, `SttlmInf/SttlmMtd`,
  `InstgAgt`, `InstdAgt`, `CdtTrfTxInf/PmtId/UETR`,
  `IntrBkSttlmAmt`, `ChrgBr`, `Dbtr`, `DbtrAgt`, `CdtrAgt`,
  `Cdtr`.
- **Pass criteria.** Candidate identifies each field and
  explains its role; candidate identifies the UETR in the
  `PmtId/UETR` element.
- **Failure branches.** Missing or malformed fields indicate
  a CBPR+ validation failure; handbook §6.1 referenced.
- **Evidentiary artefacts.** Annotated PACS.008 body.
- **Time budget.** 75 minutes.

### 5.8 L-08 — Idempotency and replay

- **Outcome.** LO-CP-A-11, LO-CP-A-14.
- **Pre-conditions.** L-07 complete.
- **Commands.**

  ```
  sovctl envelope submit --retry-simulate=true \
    --amount=ZAR500 --corridor=corridor:sandbox:ka-cp-a
  sovctl envelope submit --retry-simulate=true \
    --amount=ZAR500 --corridor=corridor:sandbox:ka-cp-a
  sovctl idempotency show <ticket>
  sovctl replay request <uetr> --justification="drill"
  ```

- **Expected state.** The first retry is recognised as
  idempotent and returns the original response; a new
  `orch_plan` is not created. The replay request is
  recorded on the `ReplayLedger` and Sentinel opens a case
  at `CASE_OPEN`.
- **Pass criteria.** Candidate explains the difference
  between an idempotent retry and a sovereign replay, and
  reads the `ReplayLedger` row.
- **Failure branches.** If a second plan is created, the
  idempotency store is mis-configured; invigilator
  escalates.
- **Evidentiary artefacts.** Idempotency ticket, replay
  ledger row, Sentinel case file.
- **Time budget.** 75 minutes.

### 5.9 L-09 — Fail-closed and Sentinel interlock

- **Outcome.** LO-CP-A-02, LO-CP-A-06, LO-CP-A-13.
- **Pre-conditions.** L-08 complete.
- **Commands.**

  ```
  sovctl envelope submit --signature=corrupt
  sovctl envelope submit --timestamp=stale
  sovctl envelope submit --persona=expired
  sovctl envelope submit --sanctions-counterparty=hit
  sovctl breakglass invoke --procedure=drill-bg-01 \
    --justification="Associate drill"
  ```

- **Expected state.** Each deliberate error produces a
  deterministic denial: `policy.denied` with
  `reason=lick_verification`, `reason=timestamp.stale`,
  `reason=persona.expired`, `reason=sanctions`. The
  breakglass invocation records a `ReplayLedger` row and a
  Sentinel case at `CASE_ELEVATED`.
- **Pass criteria.** Candidate reads each denial and names
  the defending subsystem; candidate explains the
  breakglass quorum requirement.
- **Failure branches.** An admission where a denial was
  expected is a Bond of Honour event; invigilator halts
  the lab.
- **Evidentiary artefacts.** Four denial responses, one
  breakglass record, Sentinel case files.
- **Time budget.** 120 minutes.

### 5.10 L-10 — End-to-end drill and evidence submission

- **Outcome.** LO-CP-A-01, 02, 07, 09, 10, 17.
- **Pre-conditions.** L-01 through L-09 complete.
- **Commands.**

  ```
  sovctl envelope submit --type=transfer.initiate \
    --amount=ZAR2500000 --corridor=corridor:sandbox:ka-cp-a \
    --rail-hint=auto
  sovctl uetr follow <uetr>
  sovctl evidence package <uetr> \
    --out=evidence-L-10-<ref>.zip
  sovctl evidence deposit evidence-L-10-<ref>.zip
  ```

- **Expected state.** Envelope runs to `SETTLED (7)`
  with `ApoState=SPENDABLE (3)`. Evidence package contains
  all artefacts (envelope, signed bodies, PACS.008 and
  PACS.002, KoreChain anchor references, observability
  trace, Sentinel events). Evidence is deposited into the
  candidate's envelope store.
- **Pass criteria.** Deposit succeeds; package passes the
  depositor's integrity hash check.
- **Failure branches.** Missing artefacts in the package
  fail the deposit; candidate re-packages.
- **Evidentiary artefacts.** Full evidence package.
- **Time budget.** 180 minutes.

## 6. Advanced Exercises — Out-of-Scope for Associate

The following advanced exercises are out-of-scope for the
Associate credential but are referenced here so candidates
advancing to Practitioner recognise the pathway. They are
taught in the Practitioner cohort.

### 6.1 A-01 — Active-active regional failover drill

The candidate rehearses a Traffic Manager sovereign
health-probe failure and observes the active-active region
shift. Out-of-scope here; referenced for onward study.

### 6.2 A-02 — FROZEN lift with external authority

The candidate exercises the FROZEN-with-external-authority
lift pattern against a drilled external-authority
instruction. Out-of-scope here; referenced for onward study.

### 6.3 A-03 — Omnivision drift resolution drill

The candidate intercepts a synthetic drift and performs a
resolution against the five ledger layers. Out-of-scope
here; referenced for onward study.

## 7. Laboratory Invariants

The corridor preserves the following invariants across every
exercise. A breach of any invariant halts the lab and is
reviewed by the invigilator against the Bond of Honour.

1. **No LICK re-use.** A signed envelope may not be re-signed
   with a different `kid`; the sovereign SDK enforces
   single-family signing per envelope.
2. **No cross-corridor bleed.** An envelope admitted under
   corridor A may not be rerouted to corridor B.
3. **Unbroken audit chain.** Every envelope produces a
   policy-decision row, an orchestration plan row, and at
   least one evidence receipt. No gaps are admissible.
4. **Deterministic rail selection.** Under the same
   intent and corridor, the dispatcher chooses the same rail.
5. **APO evidence contract.** No `ApoState` promotion
   occurs without the required evidence.
6. **Sentinel transparency.** Every anomaly is visible on the
   observability dashboard in real time.
7. **No plaintext LICK keys on workstations.** HSM-only.
8. **No sandbox-to-production bleed.** Sandbox endpoints never
   route to production.
9. **No ad-hoc SQL on gateway tables.** Gateway tables are
   append-only through the SDK.
10. **No personal API tokens.** Candidates use sovereign
    personas only.

## 8. Incident Doctrine

### 8.1 What counts as an incident

Any of the following constitutes a lab incident:

- An unexpected admission where a denial was expected.
- An unexpected denial where an admission was expected.
- A failure of the observability dashboard.
- A suspected credential compromise (persona, LICK handle).
- An unexpected KoreChain anchor failure.
- A Sentinel tier-escalation beyond the drill's declared
  scope.
- A hub-node connectivity failure that persists beyond the
  exercise's time budget.

### 8.2 Pause

The candidate pauses by invoking
`sovctl pause --trace=<trace-id>` and notifying the
invigilator. The pause freezes the candidate's active
envelope at its current state without cancellation.

### 8.3 Escalate

The invigilator escalates to the lab reliability chamber by
raising a case on the sandbox Sentinel. The case carries the
trace-id and the candidate persona.

### 8.4 Capture evidence

All telemetry for the incident is captured automatically by
the observability platform. The candidate is required to
append a written sovereign narrative to the evidence package.

### 8.5 Resume

After the case is reviewed, the invigilator either resumes
the exercise (if the incident was drill-internal) or rolls
the candidate back to a previous exercise and re-issues.

## 9. Submission & Evaluation Rubric

Each exercise is marked on a five-dimension rubric. The
sovereign rubric is weighted as follows.

| Dimension | Weight | Description |
|-----------|-------:|-------------|
| Correctness | 30% | The exercise completed with the expected state |
| Evidence | 25% | The evidence package is complete and integrity-verified |
| Articulation | 15% | The candidate's narration of the exercise is doctrinally correct |
| Failure handling | 15% | Failures, if any, were handled per doctrine |
| Honour | 15% | No Bond of Honour breach; credentials custody preserved |

### 9.1 Scoring bands

| Band | Aggregate | Remark |
|------|----------:|--------|
| Distinction | 85% | Candidate demonstrates sovereign mastery |
| Credit | 75% | Candidate is on pathway |
| Pass | 60% | Candidate meets the Associate floor |
| Fail | <60% | Re-sit required |

### 9.2 Rounding rules

Marks are rounded to the nearest whole number. A half-point
is rounded up. A candidate who sits on the pass boundary at
59% is not rounded up; the Bond Court reviews the sitting and
may invite the candidate to a short viva to decide.

### 9.3 Cross-exercise weighting

| Exercise | Weight within lab component |
|----------|----------------------------:|
| L-01 | 5% |
| L-02 | 10% |
| L-03 | 10% |
| L-04 | 10% |
| L-05 | 15% |
| L-06 | 10% |
| L-07 | 10% |
| L-08 | 10% |
| L-09 | 10% |
| L-10 | 10% |

### 9.4 Gate exercises

L-02, L-05, L-09, and L-10 are gate exercises: a fail on any
of these fails the lab component regardless of aggregate.

## 10. References

1. Syllabus — `01-syllabus.md`.
2. Student Handbook — `02-handbook.md`.
3. `docs/whitepapers/korenet-api.md` — KoreNet.API whitepaper.
4. `docs/whitepapers/koreorchestrator.md` — Orchestrator whitepaper.
5. `docs/whitepapers/korevault.md` — Vault whitepaper.
6. `docs/whitepapers/lick.md` — LICK whitepaper.
7. `docs/whitepapers/sentinel.md` — Sentinel whitepaper.
8. `docs/whitepapers/kors-golive.md` — Activation pipeline.
9. `docs/whitepapers/korenation.md` — Kore Nation constitutional.
10. `Sentinel.Module/Enums/SentinelEnums.cs` — TransactionState enum.
11. `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs` —
    SentinelState enum.
12. `RailSync.Module/Services/UniversalVisibilityService.cs` —
    ApoState enum.
13. ISO 20022 CBPR+ Usage Guidelines.
14. SWIFT CSCF, current edition.
15. FATF Recommendation 16 — Wire Transfers.
16. PSD2 Directive (EU) 2015/2366; PSD3 draft.
17. BIS CPMI-IOSCO PFMI, with Principles 3, 17, and 23.
18. NIST SP 800-63-3 — Digital Identity.
19. FIPS 140-3 — Cryptographic Module Validation.
20. RFC 2104 — HMAC.
21. RFC 4122 — UUID.
22. Kore Nation Bond of Honour.
23. Honour Ledger sovereign operating doctrine.
24. Sandbox corridor manifest bundle (`corridor:sandbox:ka-cp-a`).
25. Sovereign client SDK reference.

## 11. Closing Statement

This runbook is the sovereign operating manual of the
laboratory component. It is not a cookbook; it is a record of
the operational discipline expected of the candidate. The
candidate who passes this laboratory has demonstrated the
sovereign literacy required to be trusted on a corridor under
supervision. That literacy is the beginning, not the end, of
a sovereign career; Practitioner, Engineer, Architect, and
Sovereign Auditor credentials follow as the candidate's
record accrues.

The lab invigilator, the Board of Examiners, and the
Reliability chamber all observe the lab in real time. The
candidate may consider themselves observed at all times and
bound at all times by the Bond of Honour. The lab is the
first sovereign stage on which the candidate acts; it is
therefore a sovereign stage of consequence.

## 12. Appendix — Runbook checklists at a glance

### 12.1 Pre-flight (from §4)

1. KoreID persona issued.
2. KorePassport tier `CitizenOnly`.
3. LICK handle active.
4. Vault compartment funded.
5. Corridor manifest pinned.
6. Chain validator reachable.
7. Observability dashboard reachable.
8. Sovereign SDK installed.
9. Workstation NTP-synced.
10. Workstation cert installed.
11. Evidence store reachable.
12. Bond of Honour recorded.
13. Invigilator channel tested.
14. Runbook §5–§9 read.
15. Handbook §4 read.
16. Handbook §5 read.

### 12.2 Exercise gate checks

- L-01 gate: identity resolved, manifest read.
- L-02 gate: first signed envelope admitted.
- L-03 gate: header binding demonstrated.
- L-04 gate: scope resolution explained.
- L-05 gate: APO walk complete.
- L-06 gate: dispatcher determinism explained.
- L-07 gate: PACS.008 annotated.
- L-08 gate: idempotency vs replay distinction.
- L-09 gate: four denials + one breakglass.
- L-10 gate: evidence package deposited.

### 12.3 Invariant checks (from §7)

- No LICK re-use.
- No cross-corridor bleed.
- Unbroken audit chain.
- Deterministic rail selection.
- APO evidence contract.
- Sentinel transparency.
- HSM-only keys.
- No production bleed.
- No ad-hoc SQL.
- Sovereign personas only.

### 12.4 Incident drill

- Pause with `sovctl pause`.
- Notify invigilator.
- Capture evidence.
- Await Sentinel review.
- Resume or roll back.

## 13. Appendix B — Canonical envelope shapes

### 13.1 `transfer.initiate` admission envelope

```json
{
  "type": "transfer.initiate",
  "uetr": "0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02",
  "amount_minor": 100000,
  "currency": "ZAR",
  "charge_bearer": "SHAR",
  "corridor": "corridor:sandbox:ka-cp-a",
  "rail_hint": "auto",
  "persona": "persona:kn:sandbox:ka-cp-a:candidate-001",
  "originator": {
    "name": "Sovereign Sandbox Originator",
    "account": "ZA00KN0000000001",
    "country": "ZA"
  },
  "beneficiary": {
    "name": "Sovereign Sandbox Beneficiary",
    "account": "GB00KN0000000001",
    "country": "GB"
  },
  "intermediary_chain": [],
  "policy_hash": "b8f6c7a2f3d9e4c1b5a8d7e2f4c9b1a3d5e7f1c2b3a4d6e8f0c1b2a3d4e5f6c7"
}
```

### 13.2 `pacs008` body fragment

```xml
<FIToFICstmrCdtTrf>
  <GrpHdr>
    <MsgId>SBX-KA-CP-A-20260101-0001</MsgId>
    <CreDtTm>2026-01-01T09:00:00Z</CreDtTm>
    <NbOfTxs>1</NbOfTxs>
    <SttlmInf>
      <SttlmMtd>INDA</SttlmMtd>
    </SttlmInf>
    <InstgAgt><FinInstnId><BICFI>KNZASBX1</BICFI></FinInstnId></InstgAgt>
    <InstdAgt><FinInstnId><BICFI>KNGBSBX1</BICFI></FinInstnId></InstdAgt>
  </GrpHdr>
  <CdtTrfTxInf>
    <PmtId>
      <UETR>0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02</UETR>
    </PmtId>
    <IntrBkSttlmAmt Ccy="ZAR">1000.00</IntrBkSttlmAmt>
    <ChrgBr>SHAR</ChrgBr>
    <Dbtr><Nm>Sovereign Sandbox Originator</Nm></Dbtr>
    <DbtrAgt><FinInstnId><BICFI>KNZASBX1</BICFI></FinInstnId></DbtrAgt>
    <CdtrAgt><FinInstnId><BICFI>KNGBSBX1</BICFI></FinInstnId></CdtrAgt>
    <Cdtr><Nm>Sovereign Sandbox Beneficiary</Nm></Cdtr>
  </CdtTrfTxInf>
</FIToFICstmrCdtTrf>
```

### 13.3 `pacs002` acknowledgement fragment

```xml
<FIToFIPmtStsRpt>
  <GrpHdr>
    <MsgId>SBX-KA-CP-A-20260101-ACK-0001</MsgId>
    <CreDtTm>2026-01-01T09:01:12Z</CreDtTm>
  </GrpHdr>
  <TxInfAndSts>
    <OrgnlUETR>0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02</OrgnlUETR>
    <TxSts>ACCP</TxSts>
  </TxInfAndSts>
</FIToFIPmtStsRpt>
```

### 13.4 Sentinel event fragment

```json
{
  "event": "TRANSACTION_STATE_TRANSITION",
  "uetr": "0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02",
  "from_state": "ACKNOWLEDGED",
  "to_state": "SETTLED",
  "from_value": 6,
  "to_value": 7,
  "sentinel_tier": "CASE_CLOSED",
  "evidence_ref": "anchor://korechain/sandbox/0x8a..."
}
```

### 13.5 `gw_policy_decision` row excerpt

```
decision_id       = 0de6d7b8-4c0a-4f6e-a8e6-4c7a2b3c4d5e
uetr              = 0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02
persona           = persona:kn:sandbox:ka-cp-a:candidate-001
entitlement       = sandbox.initiate
rail              = SWIFT
corridor          = corridor:sandbox:ka-cp-a
decision          = ADMIT
policy_hash       = b8f6c7a2f3d9e4c1b5a8d7e2f4c9b1a3d5e7f1c2b3a4d6e8f0c1b2a3d4e5f6c7
decided_at        = 2026-01-01T09:00:00.214Z
```

### 13.6 `ReplayLedger` row excerpt

```
replay_id         = 4a7c2e9f-8b3d-4a7c-9b5e-1f2a3b4c5d6e
uetr              = 0dc4f3aa-7c4b-4f7c-9b49-0c8a1f3f9d02
invoking_persona  = persona:kn:sandbox:ka-cp-a:candidate-001
justification     = drill
witness           = persona:kn:sandbox:ka-cp-a:invigilator-01
recorded_at       = 2026-01-01T09:30:55.102Z
sentinel_case     = sentinel://sandbox/case/0de6d7b8
```

## 14. Appendix C — Common sovereign CLI invocations

The following `sovctl` invocations are referenced across the
lab. Candidates should memorise them.

```
sovctl whoami
sovctl corridor list
sovctl corridor show <corridor>
sovctl manifest show <corridor>
sovctl vault show <compartment>
sovctl envelope new --type=<type> --amount=<amount> --corridor=<corridor>
sovctl envelope canonicalise < envelope.json
sovctl envelope sign --kid=<kid> < canonical.json
sovctl envelope submit --endpoint=<endpoint>
sovctl uetr follow <uetr>
sovctl envelope dump --format=<pacs008|pacs002> <uetr>
sovctl dispatch show <uetr>
sovctl idempotency show <ticket>
sovctl replay request <uetr> --justification="<text>"
sovctl breakglass invoke --procedure=<id> --justification="<text>"
sovctl pause --trace=<trace-id>
sovctl evidence package <uetr> --out=<path>
sovctl evidence deposit <path>
```

## 15. Appendix D — Observability reference

Candidates read the sandbox observability dashboard under
these conventions:

- **Service map.** Shows the gateway, orchestrator, RailSync,
  vault, Sentinel, and KoreChain as nodes with live latency.
- **UETR trace.** Every UETR is a first-class trace; the
  candidate can open a trace and see every span.
- **Spans.** Spans are namespaced:
  `gw.admit`, `gw.lick_verify`, `gw.policy`, `gw.emit_intent`,
  `orch.plan`, `orch.validate`, `orch.dispatch`,
  `rail.dispatch`, `rail.receipt`, `vault.promote`,
  `sentinel.event`, `chain.anchor`.
- **Metrics.** Gateway admission rate, denial rate by reason,
  orchestrator plan count, dispatcher rail split,
  rail-receipt time-to-acknowledgement, APO-promotion lag.
- **Logs.** Candidate reads logs only through the
  observability dashboard; never by SSH into the cluster.

## 16. Appendix E — Lab infractions and consequences

| Infraction | Consequence |
|------------|-------------|
| Sharing a LICK handle | Bond of Honour review; potential revocation |
| Fabricating a PACS.008 body by hand-editing | Exercise void; re-sit |
| Tampering with the observability trace | Sentinel case; honour review |
| Ignoring an invigilator halt | Lab fail |
| Failing to deposit evidence | Exercise zero for that item |
| Attempting to cross from sandbox to production | Immediate lab expulsion |

## 17. Appendix F — End-of-lab closeout

At the end of the lab sitting, the candidate:

1. Runs `sovctl evidence summary` to print the evidence index.
2. Runs `sovctl evidence seal` to close the envelope.
3. Signs the lab closure affirmation.
4. Returns credentials (persona retirement is automatic at
   cohort close).

The evidence envelope is then transmitted to the Board of
Examiners and retained for seven years in the Academy
evidence store.

## 18. Appendix G — Sovereign language used in the lab

The language of the lab is the Kore Nation sovereign
vernacular. Candidates use the following terms with
precision.

- "Admit" / "deny" — what the gateway does to an envelope.
- "Dispatch" — what RailSync does to an envelope.
- "Promote" — what the APO pipeline does to a compartment.
- "Settle" — what the TransactionState axis finally does.
- "Anchor" — what EvidenceBroker does to an evidence hash.
- "Open a case" — what Sentinel does.
- "Lift" — what an external authority does to FROZEN.
- "Break glass" — what a quorum does under emergency.
- "Replay" — a sovereign-witnessed re-submission.
- "Retire" — what the persona lifecycle does at cohort close.

## 19. Appendix H — Sample candidate timetable

The following is an indicative timetable for a 6-week
Associate lab component (interwoven with handbook study).

| Week | Lab session | Handbook reading |
|------|-------------|-------------------|
| 1 | L-01 | §3, §4.1 |
| 2 | L-02, L-03 | §4.5 |
| 2 | Revision day | §4.1 deep-dive |
| 3 | L-04 | §4.1, §7.5 |
| 3 | Revision day | §4.2 |
| 4 | L-05, L-06 | §4.2, §4.3 |
| 4 | Revision day | §4.3 deep-dive |
| 5 | L-07, L-08 | §4.4, §5.1 |
| 5 | Revision day | §5.2, §5.3 |
| 6 | L-09 | §8 worked exemplars |
| 6 | L-10 | §9 pitfalls |

## 20. Appendix I — Doctrinal reminders

The candidate is reminded of the following doctrinal
statements at every gate of the lab. These are the short-form
restatements of the handbook's pillars.

1. Nothing spends without signed evidence.
2. The APO axis is custody, not transaction.
3. The TransactionState axis is transaction, not custody.
4. Sentinel does not sleep.
5. KoreChain is the sovereign memory.
6. The Bond of Honour is continuous.
7. Determinism is the sovereign virtue.
8. The corridor manifest is the authority.
9. Fail closed, always.
10. The candidate is observed.

These ten short statements are the core of the sovereign
disposition the candidate is expected to carry out of the lab
and into every onward sovereign role.
