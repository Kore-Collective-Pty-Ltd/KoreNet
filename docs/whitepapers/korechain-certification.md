# KoreNet Distributed Ledger Technology Certification (KoreChain-DLT)

**Publication.** KN-WP-023 · Certification · Distributed Ledger
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · operated by the Kore Academy Secretariat under Board of Examiners quorum.

![KoreChain-DLT Certification — sovereign hero plate](assets/heroes/korechain-certification.png)

> *Sovereign attestation for every hand that touches the double-anchored ledger.*

## 1. Abstract

The KoreNet Distributed Ledger Technology Certification — designated
KoreChain-DLT — is the sovereign certification pathway for every
operator, engineer, validator, bridge custodian, and auditor who touches
the double-anchored ledger surface of the Kore Nation. It is a direct
extension of the Kore Academy programme (KN-WP-022) and inherits the
Academy's constitutional posture in full: fail-closed by default,
evidence-driven, LICK-signed, KoreID-bound, and anchored to KoreChain.

KoreChain-DLT exists because distributed ledger technology inside the
Kore Nation is not a hobby network and not a settlement side-car. It is
the constitutional memory of the platform. Every sovereign balance,
every policy decision, every credential, every Sentinel enforcement
event, every KORS.GoLive arming is double-anchored: held simultaneously
in the PostgreSQL evidence plane and in the KoreChain distributed ledger,
with forward-chained SHA-256 hashes and Merkle-inclusion proofs binding
the two. An error at the ledger layer is an error at the sovereign
memory of the state. The programme that certifies ledger operators must
therefore carry the same weight as the programme that certifies
monetary, judicial, or constitutional officers.

The programme covers the full KoreChain module surface — validator
mesh, double-anchoring contract, proof services, external anchors to
Bitcoin and Ethereum, deterministic replay and recovery, and the Merkle
inclusion/exclusion proof layer — and the adjacent DLT modules:
KoreBridge (cross-chain and Bitcoin–Fiat bridge) and KoreMesh (quantum-
resistant satellite mesh transport for ledger distribution). It
produces credentials across all five Academy sovereign levels
(Associate, Practitioner, Engineer, Architect, Sovereign Auditor), with
an additional DLT-specific capstone — the Sovereign Validator Charter —
reserved for operators running validator nodes inside the BFT quorum.

This paper defines the DLT certification in sovereign institutional
terms. It is not a marketing document and it is not a generated
briefing. Every syllabus item, examination scenario, laboratory
corridor exercise, and credential level is drawn from the production
`KoreChain.Validators` source, the double-anchoring contract, the
validator charter, the KoreBridge atomic swap controller, the KoreMesh
transport layer, and the sovereign operating doctrine of the Kore
Nation.

---

> *The ledger is the memory of the Kore Nation. To touch it, one must first be attested to understand it.*

---

## 2. Sovereign Pillars

KoreChain-DLT carries the weight of the programme along the following
doctrinal pillars. Each pillar is a standing commitment — never an
aspiration — with enforcement attested across KoreChain, Sentinel, the
validator quorum, and the Academy Board.

| Pillar | Doctrine |
|---|---|
| Double-Anchor Literacy | Every candidate must reproduce the anchor from first principles |
| BFT Quorum Competence | ⌈2N/3⌉+1 thresholds, slashing conditions, view changes |
| External Anchor Practice | Bitcoin / Ethereum anchoring, re-org handling, finality windows |
| Proof-Service Fluency | Merkle inclusion and exclusion proofs, range proofs, replay proofs |
| Bridge Custodianship | KoreBridge atomic swap invariants and custodial release |
| Mesh Transport Rigour | KoreMesh quantum-resistant channel operation |
| Fail-Closed Ledger Posture | Any validation gap halts the anchor, never the audit record |

## 3. Scope & Positioning

**KoreChain-DLT is** the canonical certification pathway for DLT operators
inside the Kore Nation ecosystem. It is operated by the Kore Academy
Secretariat under the Board of Examiners quorum and the sovereign
operator quorum of the Kore Society Sovereign DAO Cooperative.

| Dimension | Statement |
|---|---|
| Owned surface | DLT syllabus, validator laboratory, external-anchor laboratory, Sovereign Validator Charter |
| Primary flow | Enrol → Instruct → Lab (anchor + BFT + bridge) → Viva → Board-Attest → Issue → Re-attest |
| Upstream dependencies | Kore Academy, KoreID, LICK, Sentinel, KoreChain, KoreBridge, KoreMesh |
| Downstream consumers | KoreNet.API EntitlementResolver (`ledger.*` scopes), KoreChain validator charter, GBCC bridge onboarding |
| Regulatory classification | ISO 23257 (DLT reference architecture), FATF VASP guidance, ISO/TC 307 (blockchain & DLT), NIST IR 8202 (blockchain technology overview) |

**KoreChain-DLT is not** any of the following:

- It is not a generic blockchain training. The doctrine here is
  double-anchored, sovereign ledger operation inside a fail-closed
  financial platform, not a consumer-grade crypto curriculum.
- It is not a shortcut to validator status. Certification is a
  necessary but not sufficient precondition; the Sovereign Validator
  Charter additionally requires institutional accreditation, a
  sovereign bond, and a KoreChain validator slot.
- It is not a replacement for the Academy's Core Certification. Every
  KoreChain-DLT credential is issued as an extension of an active
  Academy credential in the Ledger, Chain & Bridge (LCB) track.

## 4. DLT Credential Levels

KoreChain-DLT mirrors the five Academy levels and adds the Sovereign
Validator Charter. Each level inherits the authority mode of the parent
Academy credential (see KN-WP-022 § 4) and applies it specifically to
the DLT surface.

### 4.1 DLT Associate (KN-A-DLT)

**Authority mode.** `observe` on `ledger.*`.

DLT Associates may read KoreChain ledger state, fetch Merkle proofs,
reconcile double-anchor deltas, subscribe to `korechain.anchor.*`
KorePulse topics, and walk external anchors on Bitcoin and Ethereum.
They may not submit transactions, propose anchors, or participate in
the validator quorum.

### 4.2 DLT Practitioner (KN-P-DLT)

**Authority mode.** `operate` on `ledger.*`.

DLT Practitioners may submit KoreChain transactions under
policy-bounded corridors, run proof services against the live ledger,
operate the KoreBridge atomic swap dispatcher under Architect
supervision, and process routine external-anchor confirmations. They
may not alter the validator charter, the anchor contract, or the
bridge custody policy.

### 4.3 DLT Engineer (KN-E-DLT)

**Authority mode.** `change` on `ledger.*`.

DLT Engineers may propose and execute changes to the KoreChain module
surface, the validator charter, the double-anchor contract, the
KoreBridge atomic swap controller, and the KoreMesh transport layer.
Every change is gated by GOVERNANCE_PIPELINE (proposal → dual-review →
Sentinel simulation → canary → production) and co-signed by a second
DLT Engineer and an Architect. DLT Engineers are the accountable
individuals for Mean-Time-To-Recovery on any ledger-layer incident.

### 4.4 DLT Architect (KN-X-DLT)

**Authority mode.** `approve` on `ledger.*`.

DLT Architects hold cross-module authority across the DLT surface.
They approve validator charter amendments, bridge custody changes,
external-anchor contract revisions, and any change that crosses the
sovereignty boundary (e.g. a new treaty-bound external anchor, a new
sovereign validator slot). DLT Architects chair the DLT dual-review
board and are the second signer on every DLT change.

### 4.5 DLT Sovereign Auditor (KN-SA-DLT)

**Authority mode.** `attest` on `ledger.*`.

DLT Sovereign Auditors carry the highest DLT credential. They hold
read-everything, change-nothing authority over the KoreChain surface,
with the distinguishing power to issue Sovereign Anchor Attestations
(the quarterly verification that the production ledger's double-anchor
is in honest state), Sovereign Bridge Attestations (verification of
KoreBridge custody invariants), and Sovereign Mesh Attestations
(verification of KoreMesh transport integrity). Auditors sign the
annual State of the Ledger report, published to the Sovereign Auditor
corpus.

### 4.6 Sovereign Validator Charter (KN-SVC)

**Authority mode.** Operates a validator slot inside the KoreChain BFT
quorum.

The Sovereign Validator Charter is the capstone credential. It is
issued only to:

- An operator holding a KN-X-DLT credential in good standing.
- Sponsored by an institution holding a current KoreChain Validator
  Accreditation (see § 9).
- Posting a sovereign bond against slashing conditions.
- Approved unanimously by the Board of Examiners.
- Ratified at the next quarterly Sovereign Readiness Attestation.

Chartered Validators operate a named slot inside the production
validator set. Their operational posture is governed by the KoreChain
validator charter: liveness thresholds, signing promptness, correct
fork-choice behaviour, honest double-anchor submission, and mandatory
view-change participation. Violations trigger slashing and, on repeat,
revocation of the Charter.

## 5. DLT Certification Tracks

KoreChain-DLT organises its curriculum around five production tracks.
A candidate may hold credentials across tracks; the EntitlementResolver
composes them at runtime.

### 5.1 Validator Operations Track (VO)

**Focus.** KoreChain validator node lifecycle, BFT quorum operation,
fork choice, view change, slashing avoidance, validator key management.

**Source of truth.** `src/KoreNet.Chain.Validator.Worker/`,
`src/KoreNet.Chain.Validator/`, `tests/KoreNet.Chain.Validators.Tests/`,
the validator charter in `docs/korechain/validator-charter.md`.

### 5.2 Double-Anchor & Proofs Track (DAP)

**Focus.** Double-anchoring contract, forward-chained SHA-256 record
hashes, Merkle tree construction, inclusion and exclusion proofs,
replay proofs, range proofs, deterministic ledger replay.

**Source of truth.** `src/KoreNet.Chain.Anchor/`,
`src/KoreNet.Chain.Proofs/`, the double-anchor contract in
`docs/korechain/double-anchor-contract.md`.

### 5.3 External Anchors Track (EA)

**Focus.** Bitcoin and Ethereum anchoring, TRON anchor pool,
re-organisation handling, external-anchor finality windows, watch-only
wallet operation, anchor confirmation logic.

**Source of truth.** `src/KoreNet.Chain.External.Btc/`,
`src/KoreNet.Chain.External.Eth/`, `Nethereum` integrations,
configuration in `charts/korechain-external-anchor/`.

### 5.4 Bridge & Atomic Swap Track (BAS)

**Focus.** KoreBridge cross-chain bridge, atomic swap invariants,
HTLC construction, custodial escrow, bridge reconciliation,
Bitcoin–Fiat liquidity flow, bridge incident response.

**Source of truth.** `src/KoreNet.Bridge/`,
`src/KoreNet.Bridge.AtomicSwap/`, the bridge operations playbook in
`docs/korebridge/operations-playbook.md`.

### 5.5 Mesh & Transport Track (MT)

**Focus.** KoreMesh satellite mesh, quantum-resistant channel
operation, ground-station pairing, link budget assessment, mesh fork
avoidance, fall-back terrestrial transport.

**Source of truth.** `src/KoreNet.Mesh/`,
`src/KoreNet.Mesh.Transport/`, the mesh operations manual in
`docs/koremesh/operations-manual.md`.

## 6. Curriculum Canon

The KoreChain-DLT curriculum canon is drawn verbatim from production
artefacts. The table below names the canonical source for each canon
domain; every syllabus item is traceable to a commit and a production
deployment.

| Canon Domain | Source of Truth |
|---|---|
| Validator canon | KoreChain validator charter, `KoreNet.Chain.Validator` source tree |
| Anchor canon | Double-anchoring contract, `KoreNet.Chain.Anchor` source tree |
| Proof canon | Merkle proof library, `KoreNet.Chain.Proofs` test corpus |
| External anchor canon | BTC/ETH anchor controller, `Nethereum` integration, anchor playbook |
| Bridge canon | KoreBridge atomic swap controller, custody invariant tests |
| Mesh canon | KoreMesh transport layer, satellite pairing records |
| Incident canon | Post-mortem corpus in `docs/korechain/incidents/` |
| Sovereignty canon | Validator accreditation charter, sovereign bond schema |

The canon is versioned in lockstep with the KoreChain release train.
Every production change that touches any item in the canon triggers a
canon republication, and every active DLT credential is re-attested
against the delta within 30 days.

## 7. Examination Architecture

KoreChain-DLT examinations are constructed from the three-layer Academy
architecture (KN-WP-022 § 7) with DLT-specific extensions in each
layer.

### 7.1 Written Examination

A policy-gated written paper drawn from the versioned DLT question
bank against the candidate's declared track and level. DLT papers
include protocol problems (e.g. reconstruct the forward-chained hash
given a transaction corpus), proof construction problems (e.g. produce
a Merkle inclusion proof by hand), and incident-analysis problems
(e.g. explain the cause and doctrinal response to a documented
post-mortem). Papers are sealed into the candidate's examination
envelope and LICK-signed.

### 7.2 DLT Laboratory Corridor

A live, isolated corridor inside the `akskoreneet-lab` cluster
carrying a mirror of the KoreChain module surface: a validator mesh
of five lab validators, a full anchor pipeline, a KoreBridge lab
instance paired with Bitcoin and Ethereum testnet endpoints, and a
KoreMesh transport loop.

DLT laboratory scenarios by level:

- **Associate.** Read Merkle proofs, reconcile a double-anchor
  delta, tail `korechain.anchor.*` topics, walk an external anchor.
- **Practitioner.** Submit transactions under policy, operate the
  atomic swap dispatcher under Architect supervision, process an
  external-anchor confirmation.
- **Engineer.** Propose and deploy a double-anchor contract change
  under canary; handle a simulated validator slash; deploy a new
  KoreBridge custody policy.
- **Architect.** Approve a cross-module change; handle a simulated
  sovereignty-boundary anchor migration; sign a bridge custody
  release.
- **Sovereign Auditor.** Sign a lab Sovereign Anchor Attestation;
  audit a lab incident reconstruction; sign a lab State of the
  Ledger report.
- **Sovereign Validator Charter.** Run a validator slot in the lab
  quorum for a fixed window under stress: latency injection, partial
  mesh partition, adversarial signing attempts. The candidate must
  maintain honest liveness and correct fork choice.

Every scenario outcome is anchored to KoreChain-lab and added to the
examination envelope.

### 7.3 DLT Viva & Case Defence

A viva voce defence before a quorum of the Board drawn from DLT
Sovereign Auditors. Candidates defend:

- A real production ledger incident from the past 12 months.
- A doctrinal question on the validator charter, the double-anchor
  contract, or the bridge custody policy.
- A forensic reconstruction of a lab scenario they failed and
  re-attempted.

Sovereign Validator Charter candidates additionally defend a sovereign
bond plan and sit a live adversarial viva in which the Board attempts
to induce slashing-grade errors under interview pressure.

A credential is issued only when all three layers produce a pass grade
and the Board of Examiners quorum signs the composite examination
envelope.

## 8. Board of Examiners (DLT Chapter)

The Board of Examiners operates a DLT Chapter drawn from holders of
KN-SA-DLT and KN-SVC credentials. The DLT Chapter signs every
KoreChain-DLT credential issuance under the same quorum posture as
the parent Academy (KN-WP-022 § 8), with the following DLT-specific
additions:

- Sovereign Validator Charter issuance requires unanimous DLT Chapter
  signature plus an institutional accreditation signature.
- Bridge custody policy changes require DLT Chapter dual-review.
- External-anchor contract revisions require DLT Chapter dual-review.
- The DLT Chapter publishes a quarterly State of the Ledger report
  signed by the full seated chapter.

## 9. Sovereign Validator Accreditation (Institutional)

The Sovereign Validator Charter (§ 4.6) is issued only to operators
sponsored by an institution holding a live KoreChain Validator
Accreditation. Institutional accreditation is itself an Academy
credential (KN-WP-022 § 10.1) with DLT-specific requirements:

- A live GBCC record and Sentinel enforcement register.
- A Sovereign Bond, denominated in sovereign-grade collateral, posted
  against slashing conditions and published to the Sovereign Auditor
  corpus.
- At least one KN-SA-DLT credential held by a named officer of the
  institution.
- A dedicated HSM-backed validator signing floor.
- A documented disaster-recovery posture with a dual-site warm
  standby.
- A sovereign treaty clause (where applicable) with the institution's
  home jurisdiction.

Accreditation is renewed annually under DLT Chapter quorum signature
and is ratified at the quarterly Sovereign Readiness Attestation.

## 10. Issuance, Binding & Revocation

KoreChain-DLT credentials are issued and maintained under the same
evidence-bound, short-lived attestation model as the parent Academy
(KN-WP-022 § 9), with DLT-specific amplifications.

**Validity window (DLT).**

| Level | Validity | Re-attestation cadence |
|---|---|---|
| DLT Associate | 18 months | 9 months |
| DLT Practitioner | 12 months | 6 months |
| DLT Engineer | 12 months | 6 months |
| DLT Architect | 12 months | 6 months |
| DLT Sovereign Auditor | 12 months | 3 months |
| Sovereign Validator Charter | 12 months | 3 months |

DLT credentials are shorter-lived than their parent Academy
credentials because the ledger surface changes at a higher cadence
than the platform at large.

**Revocation (DLT triggers).**

- Any validator-attributable slashing event.
- Any double-anchor divergence attributable to the holder.
- Any KoreBridge custody-invariant breach attributable to the
  holder.
- Any KoreChain Sentinel case-file escalation naming the holder.
- The parent Academy credential is revoked, downgraded, or lapses.

Revocation writes a `credential.revoked` KorePulse signal, anchors the
revocation record on KoreChain, and flushes the EntitlementResolver
cache inside KoreNet.API so subsequent `ledger.*` ingress from the
holder is fail-closed.

## 11. Laboratory Corridor Topology

The KoreChain-DLT Laboratory Corridor is a permanent, isolated
environment inside the `akskoreneet-lab` cluster. Its topology is
published here for transparency; every DLT candidate is familiarised
with this topology as part of the Associate syllabus.

| Component | Count | Role |
|---|---|---|
| Lab validators | 5 | BFT quorum practice, slashing simulation |
| Lab anchor chain | 1 | Double-anchor contract practice |
| Lab BTC endpoint | 1 (testnet) | External anchor practice |
| Lab ETH endpoint | 1 (testnet) | External anchor practice |
| Lab TRON endpoint | 1 (testnet) | External anchor practice |
| Lab KoreBridge | 1 | Atomic swap practice |
| Lab KoreMesh | 3 (terrestrial simulated) | Transport practice |
| Lab Sentinel | 1 | Enforcement simulation |
| Lab KorePulse | 1 | Observability simulation |

The corridor is reset to a canonical corpus at the start of every
candidate slot; all lab activity is evidence-anchored to KoreChain-lab,
which is itself double-anchored to a lab BTC testnet address.

## 12. Integration with KoreNet Runtime

KoreChain-DLT is first-class inside the runtime. Three integration
surfaces are worth naming explicitly.

### 12.1 Ledger-Scoped EntitlementResolver

The EntitlementResolver inside KoreNet.API distinguishes `ledger.*`
scopes from the general Academy scopes. Any instruction that touches
the KoreChain module surface (anchor submission, proof request, bridge
dispatch, mesh submission) is additionally evaluated against the
caller's DLT credential set. An Academy credential alone is not
sufficient to execute against `ledger.*`; a matching DLT credential
must be live and of the required level.

### 12.2 Validator Charter Enforcement

The KoreChain validator charter consumes the Sovereign Validator
Charter credential set as its source of truth for membership. A
validator slot without a live KN-SVC credential is refused the
heartbeat and is excluded from the BFT quorum at the next view change.
Slashing conditions emit `credential.slashed` KorePulse events that
propagate immediately to the Board and the EntitlementResolver.

### 12.3 Bridge Custody Binding

The KoreBridge atomic swap controller binds custody operations to a
named DLT Architect and a named DLT Sovereign Auditor. A custody
release without both signatures is rejected by the controller and the
attempted release is logged to Sentinel as a case-file at the highest
severity band.

## 13. Evidence Envelope & KoreChain Anchoring

Every DLT credential, examination, viva recording, bridge audit, and
validator charter decision produces an evidence envelope of the
canonical Academy shape (KN-WP-022 § 12) extended with DLT-specific
fields:

```
{
  "credential_id": "kn-dlt-cred-2026-000042",
  "holder_kore_id": "kid_8B4F2A9C1E6D7F3A",
  "track": "VO",
  "level": "DLT Engineer",
  "scope": {
    "modules": ["KoreChain", "KoreBridge"],
    "ledger_operations": ["anchor.submit", "bridge.dispatch"],
    "external_anchors": ["BTC", "ETH"],
    "validator_slots": null
  },
  "issued_at": "2026-04-19T13:14:00Z",
  "valid_until": "2027-04-19T13:14:00Z",
  "reattest_at": "2026-10-19T13:14:00Z",
  "parent_academy_credential": "kn-acad-cred-2026-000137",
  "exam_envelope_hash": "sha256:b7f2a9c3e6d5f8a1b4c7e2d9f3a6b8c1e4f7d5a2a3f7b2c8e1d4f9a6b5c2e8d1",
  "lab_corridor_run_id": "lab-run-2026-04-19-a7f3c8e2b1d9",
  "board_quorum": {
    "dlt_chapter_signatures": [
      "kid_DLT1:MEQCIHn4K9pX2mQ5rT8vB3wR1sA7yF0cE6zD4oL8qN9uW3bH",
      "kid_DLT2:MEUCIQDp3nK8oX7mR4vT2wB5sY9aE1hC6zJ0qL7pN8dR4uW3",
      "kid_DLT3:MEUCIF2qL0pX5mT7rB9vC3wN1sA8yH4kE6zJ7pR2qN9uW5dB"
    ],
    "minute_ref": "kn-dlt-min-2026-000018"
  },
  "lick_signature": "lick-hs256:k3nDltCert2026_b8e3d7f2a5c1e7b1d4a7f3c8e2b1d9f4a6c5e8b2d7f1a9c4",
  "kore_chain_anchor": {
    "tx_id": "0x8b4f2a9c1e6d7f3ab5c2e8d1f4a7b9c3e6d5f8a1b4c7e2d9f3a6b8c1e4f7d5a2",
    "merkle_proof": "d7f1a9c4e6b8d3f5a2c9e7b1d4a7f3c8e2b1d9f4a6c5e8b2a3f7b2c8e1d4f9a6",
    "block_height": 7_432_118
  }
}
```

Sovereign Validator Charter envelopes additionally carry the institutional
accreditation reference, the sovereign bond identifier, the treaty clause
(where applicable), and the named validator slot identifier.

## 14. Continuous Re-Attestation (DLT)

Re-attestation of DLT credentials draws from four additional
production-triggered sources on top of the general Academy triggers:

- Any change to the KoreChain validator charter.
- Any change to the double-anchor contract.
- Any change to the KoreBridge custody policy.
- Any externally-triggered anchor re-organisation (e.g. a Bitcoin
  re-org beyond the finality window) that reaches the KoreChain anchor
  pool.

Re-attestation papers are smaller, delta-focused examinations that
verify the holder has absorbed the change. Failing a DLT re-attestation
leads to a graceful downgrade or, on repeated failure, revocation.

## 15. Audit & Regulatory Posture

KoreChain-DLT maintains a posture compatible with the sovereign
regulators and the institutional framework under which the Kore Nation
operates, with specific alignment to the DLT standards community:

- **ISO 23257** — Blockchain and distributed ledger technologies —
  Reference architecture.
- **ISO/TS 23258** — Blockchain — Taxonomy and ontology.
- **ISO/IEC 27001 A.7.2.2** — Information security awareness, education
  & training (carried through the parent Academy alignment).
- **NIST IR 8202** — Blockchain Technology Overview.
- **FATF Recommendation 15** — Virtual assets and VASP guidance.
- **Wolfsberg Group Principles on the use of DLT for financial
  services** — Where applicable to the Bridge and Settlement surfaces.
- **Basel Committee on Banking Supervision Principles for Operational
  Resilience** — Where applicable to validator operations.

Every audit produces a Sovereign Ledger Attestation that is published
(in redacted form) to the Sovereign Auditor corpus and anchored on
KoreChain.

## 16. Governance & Sovereign Accountability

KoreChain-DLT reports up into Kore Academy (KN-WP-022 § 15) and
through the Academy into the Kore Society Sovereign DAO Cooperative
via the GOVERNANCE_PIPELINE. Additional DLT-specific governance
touchpoints:

- **Quarterly State of the Ledger.** The DLT Chapter publishes a full
  report: validator quorum health, anchor continuity, bridge custody
  state, mesh transport state, revocations and slashing events,
  accredited institutions, active Charter holders.
- **Sovereign Ledger Bond of Honour.** Every Engineer-and-above DLT
  holder and every Chartered Validator signs a ledger-specific Bond
  of Honour binding them to the double-anchor doctrine, the validator
  charter, and the bridge custody policy.
- **Annual Validator Review.** Every Sovereign Validator Charter is
  reviewed annually by the DLT Chapter with a full adversarial
  simulation in the laboratory corridor; Charters that fail review
  are suspended pending remediation.
- **Slashing Register.** A public (within the Sovereign Auditor
  corpus) register of every slashing event, its attribution, and its
  remediation.

## 17. Rollout & Operating Cadence

KoreChain-DLT is live. The table below names the current production
cadence:

| Cycle | Cadence | Output |
|---|---|---|
| DLT cohort intake | Monthly | Candidate enrolments onto each DLT track |
| Written papers | Weekly | Sealed DLT examination envelopes |
| Laboratory corridor runs | Continuous | Per-candidate `akskoreneet-lab` DLT runs |
| DLT Chapter sittings | Fortnightly | DLT credential issuance minutes |
| Re-attestation | Rolling | Per-credential delta papers |
| Canon republication | Triggered on KoreChain production delta | Versioned DLT canon publication |
| State of the Ledger | Quarterly | DLT Chapter report |
| Annual Validator Review | Yearly | Per-Charter adversarial review |

## 18. Closing Statement

The KoreChain ledger is the constitutional memory of the Kore Nation.
The individuals, services, and institutions who touch it must be
attested with rigour equal to the authority they carry. KoreChain-DLT
is the instrument by which that attestation is produced, signed, and
maintained over time. A credential from this programme — and above
all a Sovereign Validator Charter — is a cryptographic and
constitutional artefact: it can be verified, audited, and if
necessary revoked, under the same doctrine that governs every other
act of state inside the Kore Nation.

Where this paper and the running platform diverge, the platform is the
authority. The programme is a mirror of the ledger it attests against,
and its highest duty is to remain faithful to that mirror.

---

*End of paper.*
