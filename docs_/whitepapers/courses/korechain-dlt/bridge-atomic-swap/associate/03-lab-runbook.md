# KoreChain-DLT — Bridge & Atomic Swap — Associate (KN-A-DLT-BAS) — Lab Runbook

## 1. Abstract

This runbook is the sovereign operating manual for the
laboratory component of the KoreChain-DLT Bridge & Atomic Swap
Associate credential. It is authored from the production
codebase and sovereign operating doctrine of the Kore Nation.
The runbook covers the sandbox corridor topology, the
pre-flight checklist, the ten numbered lab exercises (L-01
through L-10), three advanced exercises for candidates
preparing for Practitioner progression, the laboratory
invariants, the incident doctrine, and the submission and
evaluation rubric.

Candidates arrive at the laboratory after completing the
handbook readings for the relevant week. The runbook assumes
handbook literacy; candidates who encounter gaps consult the
handbook, not the runbook. The invigilator does not explain
concepts covered in the handbook.

## 2. Sovereign Pillars

1. **Evidentiary discipline.** Every lab act produces evidence.
2. **Sovereign sequence.** Exercises are sat in order.
3. **Honour by timer.** Time budgets are sovereign.
4. **Fail-closed.** Attempts that fail fail visibly.
5. **No shortcuts.** The sovereign discipline is honoured.
6. **Bond of Honour.** Candidates are on Bond.
7. **Observability.** The invigilator observes.
8. **Zero placeholders.** All evidence is real.

## 3. Corridor Topology

### 3.1 Sandbox corridor

Candidates work on the sovereign sandbox corridor
`corridor:sandbox:ka-dlt-bas-a`. The corridor is isolated
from production; its inventory is sandbox inventory; its
counterparties are sovereign-controlled test VASPs.

### 3.2 Sandbox credentials

Each candidate is issued the following sovereign handles at
cohort opening:

- KoreID persona:
  `persona:kn:sandbox:ka-dlt-bas-a:candidate-<NNN>`
- Sovereign client config:
  `/home/candidate/.korenet/candidate-<NNN>.toml`
- LICK key family handle:
  `lick-family:sandbox:ka-dlt-bas-a:<NNN>`
- HSM handle (sandbox):
  `hsm:sandbox:ka-dlt-bas-a:<NNN>`
- Bridge sandbox entitlements:
  `entitlement:bridge:sandbox:propose,fund,claim,refund`

### 3.3 Endpoint map

| Endpoint | Host |
|----------|------|
| Gateway | `gw.sandbox.ka-dlt-bas-a.kore.net` |
| KoreBridge | internal via gateway |
| KoreVault | internal via gateway |
| KoreChain (read) | `chain.sandbox.ka-dlt-bas-a.kore.net` |
| Corridor plane (read) | internal via gateway |
| Observability | `obs.sandbox.ka-dlt-bas-a.kore.net` |
| Sentinel (read) | internal via gateway |

### 3.4 Port map

- 443 TLS 1.3 (sovereign mTLS).
- No plaintext ports are exposed.

### 3.5 Reset discipline

- Lab sessions are reset on sovereign cadence (end of each day
  at 18:00 UTC).
- Mid-session resets are at invigilator discretion on Bond of
  Honour infraction or systemic issue.
- Reset retains evidence anchors on the sandbox KoreChain.

## 4. Pre-Flight Checklist

Before any lab exercise, the candidate confirms the following.
Failing any check aborts the session until resolved.

1. Candidate handle issued and acknowledged.
2. Workstation NTP-synced; clock drift under 100 ms.
3. Sovereign client SDK installed and current.
4. LICK key family provisioned; candidate signs a known test
   body and verifies.
5. KoreID persona certificate valid.
6. Bridge sandbox entitlements visible in the entitlement
   endpoint.
7. Corridor manifest version recorded for the session.
8. Sandbox gateway health returns 200 on `/v1/health`.
9. Sandbox KoreBridge health returns 200 via gateway.
10. Sandbox KoreVault health returns 200 via gateway.
11. Sandbox KoreChain reader reachable; last anchor within 15
    minutes.
12. Observability dashboard loaded; candidate identifies own
    spans.
13. Sentinel case dashboard loaded; candidate identifies zero
    open cases.
14. Evidence folder created:
    `/home/candidate/evidence/<exercise>/`.
15. Invigilator acknowledgement recorded on Bond ledger.
16. Candidate recites Bond of Honour; invigilator counter-signs.

## 5. Lab Exercises

### 5.1 L-01 — Onboarding and canonical envelope

**Outcome mapping.** LO-BAS-A-05, LO-BAS-A-17.

**Pre-conditions.** Pre-flight complete.

**Objective.** Submit a canonical `SwapProposal` envelope to the
sandbox gateway; receive admission; capture evidence.

**Sovereign commands.**

```bash
korecli bridge propose \
  --corridor corridor:sandbox:ka-dlt-bas-a \
  --leg-a-ledger kn-fiat \
  --leg-a-currency ZAR \
  --leg-a-amount-minor 100000 \
  --leg-b-ledger external-chain \
  --leg-b-asset-class USDC \
  --leg-b-amount-minor 5000 \
  --expiry PT30M \
  --preimage-path ./preimage.bin \
  --out ./proposal.json
```

**Expected observable state.**

- Gateway returns HTTP 201 with `proposal_id`.
- `bridge.proposal.created` event on the event stream.
- Swap row at `SwapState.PROPOSED`.
- Observability dashboard shows the candidate's spans.

**Pass criteria.**

- The proposal is admitted.
- The canonical body passes signature verification in the
  evidence artefact.
- The candidate identifies the hash lock and expiry.

**Failure branches.**

- Unsigned body: admission denied with `reason=lick_signature_missing`.
- Corridor not whitelisted: denied with
  `reason=corridor_not_whitelisted`.
- Expiry outside tolerance: denied with
  `reason=expiry_outside_tolerance`.

**Evidentiary artefacts.**

- `proposal.json`.
- Gateway response (200 line `proposal.admitted`).
- Span identifier.
- Evidence bundle at
  `/home/candidate/evidence/L-01/`.

**Time budget.** 45 minutes.

### 5.2 L-02 — Fund leg A

**Outcome mapping.** LO-BAS-A-01, LO-BAS-A-03, LO-BAS-A-17.

**Gate exercise.**

**Objective.** Fund leg A of the proposal from L-01 from the
sandbox vault compartment; observe `SwapState` transition to
`FUNDED`.

**Sovereign commands.**

```bash
korecli bridge fund \
  --proposal-id <proposal_id> \
  --leg A \
  --out ./funding-receipt.json
```

**Expected observable state.**

- `bridge.swap.funded` event.
- Swap row at `FUNDED`.
- Vault compartment `ApoState` at `DEPENDABLE (1)`.
- `BridgeInventory` updated.

**Pass criteria.**

- Funding receipt signed by sandbox funder persona.
- Compartment APO correct.
- Inventory delta consistent with funding.

**Failure branches.**

- Compartment not `AVAILABLE (2)`: funding denied with
  `reason=compartment_not_available`.
- HSM quorum refused: funding denied with
  `reason=custody_quorum_shortfall`.

**Evidentiary artefacts.**

- `funding-receipt.json`.
- Compartment snapshot pre and post.
- Inventory snapshot pre and post.

**Time budget.** 60 minutes.

### 5.3 L-03 — Hand-inspect the HTLC

**Outcome mapping.** LO-BAS-A-02.

**Objective.** Hand-inspect the HTLC envelope; identify hash
lock, time-lock, dual-leg construction.

**Sovereign commands.**

```bash
korecli bridge show-htlc --proposal-id <proposal_id>
```

**Expected observable state.** The displayed HTLC envelope.

**Pass criteria.**

- Candidate identifies the SHA-256 hash lock.
- Candidate identifies the time-lock.
- Candidate identifies leg A and leg B.
- Candidate confirms preimage is NOT stored on the bridge.

**Failure branches.**

- None (this is an inspection exercise).

**Evidentiary artefacts.**

- Candidate annotation in
  `/home/candidate/evidence/L-03/htlc-annotation.md`.

**Time budget.** 30 minutes.

### 5.4 L-04 — Custody quorum discipline

**Outcome mapping.** LO-BAS-A-03.

**Objective.** Attempt a single-signature custody move;
observe HSM refusal; then attempt with quorum; observe
success.

**Sovereign commands.**

```bash
korecli vault compartment bridge-lock \
  --compartment-id <id> --sig-mode single
# expect denial
korecli vault compartment bridge-lock \
  --compartment-id <id> --sig-mode quorum
```

**Expected observable state.**

- First attempt denied with
  `reason=custody_quorum_shortfall`.
- Second attempt succeeds; compartment locked.

**Pass criteria.**

- Candidate explains why the first attempt is refused.
- Candidate identifies the quorum parameters.

**Failure branches.**

- Insufficient quorum simulation fails: the candidate cannot
  force the HSM to accept a single signature.

**Evidentiary artefacts.**

- Both command traces.
- HSM audit trail (sandbox extract).

**Time budget.** 45 minutes.

### 5.5 L-05 — Witness committee attestation

**Outcome mapping.** LO-BAS-A-04.

**Gate exercise.**

**Objective.** Observe the witness committee attestation on
leg A funding from L-02; identify the witnesses; verify the
attestation signatures.

**Sovereign commands.**

```bash
korecli bridge witnesses --swap-id <swap_id>
korecli bridge verify-witness-attestation --swap-id <swap_id>
```

**Expected observable state.**

- Three witness attestations present.
- All signatures verify.

**Pass criteria.**

- Candidate identifies three sovereign witness personas.
- Candidate explains the quorum.
- Candidate cites the witness rotation cadence.

**Failure branches.**

- If fewer than three witnesses attest, the swap remains at
  `FUNDED` pending committee quorum; the candidate reports the
  shortfall to the invigilator.

**Evidentiary artefacts.**

- Witness attestation bundle.
- Verification report.

**Time budget.** 45 minutes.

### 5.6 L-06 — Preimage reveal and claim

**Outcome mapping.** LO-BAS-A-01, LO-BAS-A-07.

**Objective.** Coordinate counterparty funding of leg B in the
sandbox; reveal preimage; observe `CLAIMED` transition.

**Sovereign commands.**

```bash
korecli bridge counterparty-fund \
  --swap-id <swap_id> --leg B \
  --sandbox-counterparty vasp:sandbox:ct-01
korecli bridge claim \
  --swap-id <swap_id> --preimage-path ./preimage.bin
```

**Expected observable state.**

- Counterparty funding completes; witness attestation on
  leg B.
- Preimage verification succeeds.
- Swap at `CLAIMED`.
- Fee ledger populated.

**Pass criteria.**

- Candidate identifies the claim witness report.
- Candidate cites the `ClaimProofWindow`.
- Candidate inspects the fee ledger rows.

**Failure branches.**

- Preimage mismatch: claim denied with
  `reason=preimage_mismatch`.
- Outside `ClaimProofWindow`: claim denied with
  `reason=claim_outside_window`.

**Evidentiary artefacts.**

- Counterparty funding receipt.
- Claim witness report.
- Fee ledger extract.

**Time budget.** 75 minutes.

### 5.7 L-07 — Expiry-triggered refund

**Outcome mapping.** LO-BAS-A-13.

**Gate exercise.**

**Objective.** Submit a new proposal; fund leg A; withhold
counterparty funding of leg B; observe expiry; observe
refund.

**Sovereign commands.**

```bash
korecli bridge propose --corridor corridor:sandbox:ka-dlt-bas-a \
  ... --expiry PT5M
korecli bridge fund --proposal-id <id> --leg A
# do NOT fund leg B
# wait for expiry
korecli bridge show --swap-id <id>
```

**Expected observable state.**

- After expiry, `HtlcTimekeeper` signals.
- `RefundConductor` invokes refund.
- Swap at `REFUNDED`.
- Compartment encumbrance released.

**Pass criteria.**

- Candidate reports the refund sequence.
- Candidate cites the refund path.
- Candidate verifies compartment release.

**Failure branches.**

- If the refund does not trigger, the candidate reports to the
  invigilator and opens a Sentinel `CASE_OPEN` on the sandbox
  platform.

**Evidentiary artefacts.**

- Refund event trace.
- Compartment snapshot post-refund.

**Time budget.** 60 minutes.

### 5.8 L-08 — Reentrancy guard observation

**Outcome mapping.** LO-BAS-A-08.

**Objective.** Observe the `ReentrancyGuard` in action.

**Sovereign commands.** (Invigilator-coordinated replay of a
reentrancy pattern against a candidate swap.)

```bash
korecli bridge replay-reentrancy --swap-id <swap_id>
```

**Expected observable state.**

- First claim invocation proceeds.
- Second claim invocation denied with
  `reason=reentrancy`.
- Sentinel `CASE_ELEVATED` opened automatically.

**Pass criteria.**

- Candidate explains the state lock.
- Candidate reads the case file.

**Failure branches.**

- If the reentrancy pattern does not trigger, the candidate
  reports to the invigilator.

**Evidentiary artefacts.**

- Reentrancy attempt trace.
- Case file.

**Time budget.** 45 minutes.

### 5.9 L-09 — KoreChain anchor verification

**Outcome mapping.** LO-BAS-A-11.

**Objective.** Retrieve a `BridgeAttestation` anchor for a swap;
verify the anchor on KoreChain.

**Sovereign commands.**

```bash
korecli chain read-anchor --ref <attestation_ref>
korecli chain verify-anchor --ref <attestation_ref> \
  --artefact ./attestation.json
```

**Expected observable state.**

- Anchor is present on-chain.
- Digest verification succeeds.

**Pass criteria.**

- Candidate confirms the digest match.
- Candidate reads the anchor transaction height.

**Failure branches.**

- Digest mismatch: the candidate reports to the invigilator.

**Evidentiary artefacts.**

- Anchor read output.
- Verification report.

**Time budget.** 45 minutes.

### 5.10 L-10 — End-to-end drill and incident dossier

**Outcome mapping.** LO-BAS-A-01, LO-BAS-A-06, LO-BAS-A-14,
LO-BAS-A-15, LO-BAS-A-17.

**Gate exercise.**

**Objective.** Execute an end-to-end atomic swap from proposal
to claim; observe a staged sovereign intervention; author a
`BridgeIncidentDossier`.

**Sovereign commands.** (Multi-step; the candidate composes the
full pipeline from prior exercises and adds the intervention
and dossier.)

```bash
# propose, fund, counterparty fund, witness, claim
...
# staged: the invigilator injects a stuck state
korecli bridge stage-stuck --swap-id <swap_id>
# observe SovereignIntervention
korecli bridge intervention-propose --swap-id <swap_id> \
  --narrative ./narrative.md
# invigilator countersigns quorum
korecli bridge intervention-invoke --swap-id <swap_id>
# author dossier
korecli bridge dossier-author --swap-id <swap_id> \
  --out ./dossier.md
```

**Expected observable state.**

- Swap completes under intervention.
- Dossier authored contemporaneously.
- Evidence anchored.

**Pass criteria.**

- The swap resolves.
- The dossier meets the canonical dossier structure.
- Anchor references are included in the dossier.

**Failure branches.**

- Insufficient quorum: invigilator does not countersign; the
  candidate reports the shortfall.
- Retrospective dossier authoring: the sovereign policy
  rejects; candidate re-authors contemporaneously.

**Evidentiary artefacts.**

- Full end-to-end trace.
- Dossier `.md`.
- Anchor references.

**Time budget.** 180 minutes.

## 6. Advanced Exercises

### 6.1 A-01 — Custody key rotation under load

The candidate triggers a custody key rotation while a swap is
in flight. The sovereign discipline allows the old family to
sign within a 30-minute grace window. The candidate observes
the rotation, notes the grace window, and verifies the new
family is in effect post-window.

### 6.2 A-02 — Multi-corridor inventory drift

The candidate operates across two sandbox corridors; observes
inventory on both; induces a drift event; reconciles via
Omnivision.

### 6.3 A-03 — Witness committee rotation mid-swap

The candidate submits a swap that spans a witness rotation
window. The swap completes under the committee version at
admission; the new committee attests subsequent swaps.

## 7. Laboratory Invariants

1. Every proposal is signed.
2. Every funding is compartment-encumbered.
3. Every claim is preimage-verified.
4. Every refund is compartment-released.
5. Every intervention is quorum-gated.
6. Every event is anchored.
7. Every artefact is evidence.
8. Every drift is reconciled.
9. Every case is closed.
10. Every candidate is on Bond.

## 8. Incident Doctrine

### 8.1 Pause

On any anomaly the candidate pauses the exercise and notifies
the invigilator.

### 8.2 Escalate

The invigilator escalates material anomalies to the
Reliability chamber sandbox support.

### 8.3 Evidence

Evidence is captured contemporaneously.

### 8.4 Resume

Resumption is sanctioned by the invigilator.

## 9. Submission & Evaluation Rubric

### 9.1 Submission

Candidates submit evidence folders for each exercise at the end
of each session. The folder is LICK-signed by the candidate and
counter-sealed by the invigilator.

### 9.2 Evaluation

| Dimension | Weight | Source |
|-----------|-------:|--------|
| Envelope discipline | 20% | Evidence bundle |
| State machine literacy | 20% | Trace evidence |
| Evidence discipline | 20% | Evidence bundle |
| Regulatory alignment | 10% | Candidate narrative |
| Sovereign discipline | 15% | Invigilator observation |
| Prose discipline | 15% | Dossier and annotations |

Overall lab mark is 100 of the 300 available across written,
lab, and viva (i.e., 30% of aggregate).

## 10. References

1. KoreBridge whitepaper.
2. KoreVault whitepaper.
3. KoreChain whitepaper.
4. KoreNation whitepaper.
5. Sentinel whitepaper.
6. LICK whitepaper.
7. `Sentinel.Module/Enums/SentinelEnums.cs`.
8. `KoreNet.Sentinel.Contracts/Enums/SentinelEnums.cs`.
9. ISO 20022 tokenisation messaging usage guideline.
10. FATF Recommendation 16.
11. MiCAR.
12. MAS PS-N02.
13. UK JMLSG.
14. BIS CPMI, cross-border DLT interoperability.
15. NIST SP 800-63-3.
16. FIPS 140-3.
17. RFC 2104, 4122, 6234.
18. Sandbox corridor manifest.
19. Sovereign client SDK reference.
20. Kore Academy standing orders.
21. Sandbox KoreChain reader docs.
22. Bond of Honour.
23. Honour Ledger doctrine.
24. Sovereign CLI reference (`korecli`).
25. Observability dashboard reference.

## 11. Closing Statement

The lab runbook is the sovereign operating manual of the
Associate laboratory phase. The Bond of Honour binds every
lab session; the invigilator observes; the Board of Examiners
will receive the evidence envelope on seal day. The lab is a
sovereign place; it is honoured as such.

## 12. Appendix A — Canonical CLI invocations

### 12.1 Propose

```bash
korecli bridge propose \
  --corridor <corridor> \
  --leg-a-ledger <ledger> \
  --leg-a-currency <ccy> \
  --leg-a-amount-minor <n> \
  --leg-b-ledger <ledger> \
  --leg-b-asset-class <class> \
  --leg-b-amount-minor <n> \
  --expiry <iso8601-duration> \
  --preimage-path <path> \
  --out <path>
```

### 12.2 Fund

```bash
korecli bridge fund --proposal-id <id> --leg <A|B> --out <path>
```

### 12.3 Claim

```bash
korecli bridge claim --swap-id <id> --preimage-path <path>
```

### 12.4 Refund

```bash
korecli bridge refund --swap-id <id>
```

### 12.5 Show

```bash
korecli bridge show --swap-id <id>
```

### 12.6 Intervention

```bash
korecli bridge intervention-propose --swap-id <id> --narrative <path>
korecli bridge intervention-invoke --swap-id <id>
```

### 12.7 Anchors

```bash
korecli chain read-anchor --ref <ref>
korecli chain verify-anchor --ref <ref> --artefact <path>
```

## 13. Appendix B — Canonical envelope shapes (lab)

The lab uses the envelope shapes defined in the handbook §14.
Candidates who need to re-inspect the shapes consult the
handbook; the runbook does not duplicate.

## 14. Appendix C — Observability reference

Observability spans emitted during the lab:

- `bridge.propose` (request span).
- `bridge.fund` (funding span).
- `bridge.claim` (claim span).
- `bridge.refund` (refund span).
- `bridge.witness.attest` (witness span).
- `bridge.attestation.publish` (attestation span).
- `bridge.intervention.invoke` (intervention span).
- `chain.anchor` (anchor span).
- `vault.compartment.bridge.*` (vault compartment span).

Candidates identify their spans by persona in the observability
dashboard.

## 15. Appendix D — Lab infractions and consequences

| Infraction | Consequence |
|------------|-------------|
| Unsigned body submitted | Session paused; admission denied; Bond note recorded |
| Reusing proposal IDs | Session paused; new IDs required |
| Using production persona in sandbox | Session paused; invigilator investigates |
| Retrospective dossier authoring | Dossier rejected; re-author |
| Assisting another candidate | Both candidates paused; Bond Court referral |
| Sharing preimages with non-claimants | Bond Court referral |
| Skipping a gate exercise | Session aborted for the day |

## 16. Appendix E — Sovereign CLI notes

`korecli` is the sovereign client SDK command-line tool. All
commands emit a canonical body, sign with LICK, and submit via
the gateway. The tool is installed on the sandbox workstation
and is not modifiable by candidates.

## 17. Appendix F — End-of-lab closeout

At the end of each lab session candidates:

1. Seal the evidence folder.
2. LICK-sign the seal.
3. Present to the invigilator.
4. Invigilator counter-seals.
5. Evidence is deposited in the cohort evidence seal.

## 18. Appendix G — Sovereign language

Lab-specific sovereign language:

- "Admits" / "denies" — gateway.
- "Funds" / "refunds" — bridge.
- "Reveals" — preimage.
- "Claims" — claimant.
- "Attests" — witness.
- "Anchors" — chain.
- "Intervenes" — sovereign.

Candidates who use other phrasings are corrected.

## 19. Appendix H — Sample candidate timetable

| Day | Session | Exercises |
|-----|---------|-----------|
| 1 | Morning | Pre-flight; L-01 |
| 1 | Afternoon | L-02 |
| 2 | Morning | L-03; L-04 |
| 2 | Afternoon | L-05 |
| 3 | Morning | L-06 |
| 3 | Afternoon | L-07 |
| 4 | Morning | L-08 |
| 4 | Afternoon | L-09 |
| 5 | Morning | L-10 (part 1) |
| 5 | Afternoon | L-10 (part 2) |
| 6 | Morning | A-01 (optional) |
| 6 | Afternoon | Closeout; seal |

## 20. Appendix I — Doctrinal reminders

- Partial fills do not touch inventory until the swap
  completes.
- Preimage is never stored on the bridge.
- Custody moves require quorum.
- Intervention requires quorum, witness countersignature, and a
  contemporaneous narrative.
- Dossiers are authored contemporaneously.
- Witnesses are sovereign, not advisory.
- Anchors are sovereign memory, not transactional participants.

## 21. Appendix J — Pre-flight script

A scripted pre-flight is provided to candidates:

```bash
korecli health gateway
korecli health bridge
korecli health vault
korecli chain read-last-anchor --corridor corridor:sandbox:ka-dlt-bas-a
korecli persona show --me
korecli entitlement list --me
korecli ntp-check
```

The script returns a summary that the candidate reads into the
evidence folder.

## 22. Appendix K — Closeout script

A scripted closeout is provided:

```bash
korecli evidence seal --folder /home/candidate/evidence
korecli evidence sign --seal <seal_id>
korecli evidence submit --seal <seal_id>
```

The closeout is sovereign and final.

## 23. Appendix L — Evidence folder layout

```
/home/candidate/evidence/
  L-01/
    proposal.json
    gateway-response.json
    span-ids.txt
    annotation.md
  L-02/
    funding-receipt.json
    compartment-pre.json
    compartment-post.json
    inventory-pre.json
    inventory-post.json
  L-03/
    htlc-annotation.md
  L-04/
    single-attempt-trace.json
    quorum-attempt-trace.json
    hsm-audit.json
  L-05/
    witness-attestations.json
    verification-report.md
  L-06/
    counterparty-funding-receipt.json
    claim-report.json
    fee-ledger.json
  L-07/
    refund-event.json
    compartment-post-refund.json
  L-08/
    reentrancy-trace.json
    case-file.json
  L-09/
    anchor-read.json
    verification-report.md
  L-10/
    full-trace.json
    dossier.md
    anchor-refs.txt
```

## 24. Appendix M — Bond of Honour affirmation

Candidates recite the Bond of Honour at the opening of each
lab session (short-form):

> "I affirm my Bond of Honour. I shall act in the sovereign
> interest of the Kore Nation. I shall not bypass the corridor
> manifest. I shall not misuse credentials. I shall honour the
> evidence chain. I submit to this Bond freely."

The short-form affirmation is recorded by the invigilator on
the cohort evidence seal.

## 25. Appendix N — Closing sovereign charge

The laboratory phase is a sovereign proving ground. Candidates
who complete it honourably carry forward the discipline of
sovereign bridge operation. The runbook is the sovereign manual
under which that proving is conducted.
