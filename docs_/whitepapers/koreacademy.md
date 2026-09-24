# Kore Academy — The KoreNet Certification Programme

**Publication.** KN-WP-022 · Certification · Sovereign Academy
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated by the Kore Academy Secretariat.

![Kore Academy — sovereign hero plate](assets/heroes/koreacademy.png)

> *Sovereign certification for every hand that touches the Kore Nation.*

## 1. Abstract

Kore Academy is the sovereign certification authority of the Kore Nation. It
is the only body empowered to attest that a named human, service principal,
correspondent institution, validator operator, or sovereign partner is
competent to operate against KoreNet in a production posture. Certification
is not an academic convenience: it is a constitutional prerequisite. No
personally identifiable operator, no engineering change, no correspondent
connector, and no sovereign partner may touch the production surface
without a live, LICK-signed, KoreID-bound Academy credential in good
standing.

The Academy covers every module of the Kore Nation — KoreNet.API,
KoreChain, KoreID, KoreVault, KorePulse, Sentinel, GBCC, KoreOrchestrator,
LICK, KoreMesh, KoreBridge, KoreCard, KORS.GoLive, Hummingbird, OmniView,
QU.E.S.T., KoreTreasury, PayLockX, KoreNation, KoreSettlement, and Escrow —
and produces credentials calibrated to five sovereign levels: Associate,
Practitioner, Engineer, Architect, and Sovereign Auditor. Each credential
encodes the scope of competence (modules, rails, corridors,
jurisdictions), the mode of authority (observe, operate, change, approve,
attest), and the cryptographic lineage (issuing LICK key, KoreID persona,
examination envelope, board signature quorum).

This programme exists because the doctrinal posture of the Kore Nation is
*fail-closed by default*: every instruction, every policy change, every
ledger anchor, every vault extraction, every sovereign release is required
to originate from an entitled party. Entitlement at runtime is
evaluated by the EntitlementResolver inside KoreNet.API; entitlement at
the human layer is evaluated by the Kore Academy credential graph. The
two are co-signed: a KoreID persona cannot carry a production entitlement
without a matching Academy credential, and an Academy credential cannot
be issued without a KoreID persona and a LICK-signed attestation from the
Academy board.

The Academy is not a marketing vehicle and it is not a training catalogue
assembled for commercial optics. Every syllabus item, every examination
question, every laboratory artefact, and every board decision is drawn
from the production code tree, the Sentinel enforcement matrix, the GBCC
corridor catalogue, the KoreChain validator charter, and the sovereign
operating doctrine of the Kore Nation. It is evidence-driven,
policy-gated, audit-anchored, and LICK-signed — identical in posture to
the platform it certifies.

---

> *A credential from the Kore Academy is not a certificate of attendance. It is a sovereign attestation that the holder is fit to act inside the Kore Nation, co-signed by the platform they are attesting against.*

---

## 2. Sovereign Pillars

Kore Academy carries the weight of the programme along the following
doctrinal pillars. Each pillar is a standing commitment — never an
aspiration — with enforcement attested across KoreID, Sentinel, KoreChain
and LICK.

| Pillar | Doctrine |
|---|---|
| Evidence-Driven Curriculum | Syllabi drawn verbatim from production code and runbooks |
| Fail-Closed Examination | No pass without end-to-end evidence in the lab corridor |
| LICK-Signed Credentials | Every credential signed by an Academy LICK key |
| KoreID-Bound Identity | Credentials are inseparable from the holder's KoreID persona |
| Sovereign Board Quorum | Issuance requires a multi-party Board of Examiners signature |
| Continuous Re-Attestation | Credentials are short-lived and re-attested on a fixed cadence |

## 3. Scope & Positioning

**Kore Academy is** the canonical implementation of the certification
role inside the Kore Nation ecosystem. It is operated by the sovereign
operator quorum of the Kore Society Sovereign DAO Cooperative under the
constitutional mandate of the Kore Nation. The table below names what
this programme explicitly owns, and what it explicitly defers to other
sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Curricula, Examinations, Labs, Board quorum, Credential issuance, Revocation, Re-attestation |
| Primary flow | Enrol → Instruct → Examine → Board-Attest → Issue → Re-attest |
| Upstream dependencies (authoritative sources) | KoreID, LICK, Sentinel, KoreNation, KoreChain |
| Downstream consumers (authoritative sinks) | KoreNet.API EntitlementResolver, GBCC onboarding, KORS.GoLive arming, Sentinel enforcement |
| Regulatory classification | ISO 17024 (Personnel Certification Bodies), ANSI/ISO 17024 alignment, SWIFT CSP training attestation, PCI-DSS training attestation, ISO/IEC 27001 A.7.2.2 alignment |

**Kore Academy is not** any of the following:

- It is not a replacement for the Board of Examiners. Every credential it
  issues must ultimately be traceable to a board signature quorum.
- It is not a marketing surface. It does not author its own public
  posture; that is the sovereign prerogative of the Kore Nation.
- It is not a commodity learning-management system. Its examinations are
  anchored to production artefacts, and failure modes are evaluated in
  the live laboratory corridor, not on a quiz engine.
- It is not a shortcut to entitlement. An Academy credential is a
  necessary but not sufficient condition for production entitlement; it
  must be paired with a policy-gated EntitlementDecision at runtime.

## 4. Credential Levels

The Academy issues five sovereign credential levels. Levels are stacked —
higher levels presuppose and inherit the competencies of lower levels —
and each level carries a distinct mode of authority expressed in the
production EntitlementResolver.

### 4.1 Associate (KN-A)

**Authority mode.** `observe`.

The Associate is the entry credential for any person or service principal
who must read production data, watch OmniView panels, receive KorePulse
streams, or consume attested evidence, but who has no authority to
change state. Associates can open Sentinel case-files for review but
cannot transition them. They can read KoreVault balances but not
encumber or release them. They can subscribe to the `/hubs/stream`
SignalR channel but cannot instruct the gateway.

### 4.2 Practitioner (KN-P)

**Authority mode.** `operate`.

The Practitioner may execute routine, policy-gated operations within a
fixed scope: book a SWIFT MT103 on a pre-approved corridor, advance a
KoreVault APO state from Visible to Accepted under quorum, arm a
non-sovereign escrow, trigger a Hummingbird sniff-trace, or open a
Sentinel playbook. Every Practitioner action is policy-bound and
evidence-anchored; no Practitioner may cross a corridor they are not
bound to, transact above their value band, or touch a module outside
their certified track.

### 4.3 Engineer (KN-E)

**Authority mode.** `change`.

The Engineer may propose and execute code, configuration, or policy
changes against the module they are certified in. Every Engineer change
passes through the GOVERNANCE_PIPELINE (proposal → dual-review → Sentinel
simulation → canary → production) and every production deployment is
signed by the Engineer's LICK-bound KoreID persona. Engineers own the
Helm values, the Fabric.Data migration queue, the service contracts, and
the operational runbooks for their module; they are the accountable
individuals for Mean-Time-To-Recovery on any module incident.

### 4.4 Architect (KN-X)

**Authority mode.** `approve`.

The Architect holds cross-module authority. They chair the dual-review
board for their domain, approve cross-module contracts, sign policy
changes that span corridors or rails, and are the second signer on any
change that crosses a jurisdictional boundary. Architects are the
individuals who arm KORS.GoLive sections in production and who sign the
quarterly Sovereign Readiness Attestation for their domain.

### 4.5 Sovereign Auditor (KN-SA)

**Authority mode.** `attest`.

The Sovereign Auditor is the highest Academy credential. Auditors hold
read-everything, change-nothing authority over the platform, with the
distinguishing power to issue sovereign attestations: Board of Examiners
signatures, KORS.GoLive ignition attestations, GBCC correspondent
attestations, and the quarterly Sovereign State of the Nation report.
Auditors do not operate the platform; they attest to its posture, and
their attestations are themselves anchored on KoreChain and mirrored
into the Sentinel Regulatory Pack.

## 5. Certification Tracks

The Academy maintains seven production tracks. Every track has an
Associate, Practitioner, Engineer, Architect, and Sovereign Auditor path.
A single person may hold credentials across multiple tracks; the
EntitlementResolver composes them at runtime.

### 5.1 Core Platform Track (CP)

**Modules.** KoreNet.API, KoreOrchestrator, QU.E.S.T.

The Core Platform track certifies operators, engineers, and architects who
work on the canonical ingress seam and orchestration surface of the
Kore Nation. Syllabus items include LickSignatureMiddleware,
InvisibleForceValidator, EntitlementResolver, CorridorRouter, saga
coordination, the QU.E.S.T. campaign model, and the SignalR operator
telemetry plane.

### 5.2 Identity, Signing & Access Track (IAS)

**Modules.** KoreID, LICK, Hummingbird.

The IAS track certifies operators who issue, revoke, or bind sovereign
credentials, operators who manage the LICK signing floor, and analysts
who interpret Hummingbird behavioural scores. Syllabus items include
X.509 PKI, KorePassport issuance, OCSP & CRL operations, HSM partition
management, HMAC-SHA256 canonicalisation, RSA-4096 operations under Azure
HSM, and Hummingbird sniff-trace patterns.

### 5.3 Custody & Treasury Track (CT)

**Modules.** KoreVault, KoreTreasury, PayLockX, Escrow.

The CT track certifies operators who touch institutional custody,
treasury planning, ultra-high-value payments, and sovereign escrow
arrangements. Syllabus items include the APO pipeline (Visible →
Accepted → Posted → Spendable), encumbrance states (legal hold, margin
lock, escrow), PayLockX threading-aware locks, quorum-gated releases,
treasury liquidity ladders, and the escrow condition engine.

### 5.4 Ledger, Chain & Bridge Track (LCB)

**Modules.** KoreChain, KoreBridge, KoreMesh.

The LCB track certifies operators who run validator nodes, maintain the
double-anchored ledger, operate the cross-chain bridge, or run a KoreMesh
satellite node. This track is the constitutional gateway to the full
KoreNet Distributed Ledger Technology Certification programme defined in
KN-WP-023, which subsumes and extends the LCB syllabus for holders who
wish to certify as sovereign validator operators, bridge custodians, or
satellite mesh operators.

### 5.5 Compliance, Enforcement & Sovereignty Track (CES)

**Modules.** Sentinel, GBCC, KoreNation.

The CES track certifies compliance officers, sanctions analysts, GBCC
onboarding officers, and sovereign policy operators. Syllabus items
include the Sentinel state machine, KRPT tripwire authoring, SAR/CTR
filings, the GBCC correspondent onboarding pipeline, per-jurisdiction
rail matrices, sanctions list ingest, tax & reporting schemas, and
sovereign release playbooks.

### 5.6 Observability & Operations Track (OPS)

**Modules.** KorePulse, OmniView, Hummingbird (operational).

The OPS track certifies the operations engineers who own the live
observability plane: KorePulse topics, OmniView drift score
reconciliation, the OpenTelemetry exporter, Grafana & Prometheus
dashboards, paging routes, and the Sentinel Ops Playbook. Operators
with this credential are the first responders to any Kore Nation
incident.

### 5.7 Settlement, Card & Rails Track (SCR)

**Modules.** KoreSettlement, KoreCard, GBCC (rail surface).

The SCR track certifies operators who book and finalise SWIFT and ISO
20022 settlements, operate the card authorisation surface, and operate
corridor dispatchers. Syllabus items include MT ↔ pacs.008/009 end-to-end,
S2S IBAN, cutoff management, nostro/vostro reconciliation, PCI-DSS card
scheme operations, and corridor-specific rail playbooks.

## 6. Curriculum Canon

The Academy's curriculum canon is drawn verbatim from production
artefacts. No item on the syllabus is hypothetical; each is a direct
reference to code, configuration, or doctrine that an operator will
encounter on the production surface.

| Canon Domain | Source of Truth |
|---|---|
| Protocol canon | KoreNet.Messaging.Models, ISO 20022 schemas, SWIFT CBPR+ pack |
| Signing canon | LICK kernel (HMAC-SHA256, Azure HSM RSA-4096), X-Kore-* headers |
| Ledger canon | KoreChain validator charter, double-anchoring contract |
| Custody canon | KoreVault APO pipeline, PayLockX thread-lock contract |
| Compliance canon | Sentinel state machine, GOVERNANCE_PIPELINE, SentinelOpsPlaybook |
| Sovereignty canon | KoreNation jurisdiction matrix, KORS.GoLive 19-section pipeline |
| Observability canon | KorePulse topic catalogue, OmniView drift contract, OTLP schema |
| Evidence canon | Evidence envelope (UETR, PID, KoreID, LICK-sig, chain-anchor) |

Every canonical item is versioned. When a production artefact changes
(e.g., a new KorePulse topic, a new Sentinel state, a new corridor),
the Academy's curriculum is incrementally republished and every
active credential is re-attested against the delta within 30 days.

## 7. Examination Architecture

Examinations are constructed from three layers, each producing
independent, cryptographically signed evidence:

### 7.1 Written Examination

A policy-gated written examination rendered by the Academy's examination
service. Every paper is drawn from the versioned question bank against
the candidate's declared track and level. Papers are delivered under
KoreID-signed session tokens; candidates authenticate with their
KorePassport and sit the paper under an evidence-recording session. The
written paper is pass/fail; the full answer script is sealed and
LICK-signed into the candidate's examination envelope.

### 7.2 Laboratory Corridor

A live, isolated corridor inside the `akskoreneet-lab` cluster carrying a
mirror of the production module catalogue — KoreNet.API, KoreChain,
KoreID, Sentinel, KoreVault, KoreOrchestrator, LICK, and the full
observability plane. Candidates are issued a time-limited KoreID
persona, a scoped LICK signing key, and a clean corpus of test accounts.
They must complete a set of scenarios pitched at their level: an
Associate reads and reconciles evidence, a Practitioner executes a
routine payment, an Engineer deploys a policy change, an Architect
approves a cross-corridor release, an Auditor signs an attestation.
Every scenario outcome is anchored to KoreChain-lab and added to the
examination envelope.

### 7.3 Viva & Case Defence

A viva voce defence before a subset of the Board of Examiners. Candidates
defend (a) a real production incident from the past 12 months, (b) a
doctrinal question drawn from the sovereign operating charter, and (c)
a forensic reconstruction of a failing scenario from the laboratory
corridor. The viva is recorded, transcribed, and sealed into the
examination envelope; Auditor-level candidates additionally sit a
written case-defence paper that is published (redacted) to the
Sovereign Auditor corpus.

A credential is issued only when all three layers produce a pass grade
and the Board of Examiners quorum signs the composite examination
envelope.

## 8. Board of Examiners

The Board of Examiners is the sovereign authority of Kore Academy. It is
composed of a fixed quorum of holders of the Sovereign Auditor credential,
drawn from across the seven tracks, rotated on a staggered schedule.
The Board operates under the same governance posture as every other
sovereign authority in the Kore Nation:

- **Quorum.** Every credential issuance requires a quorum signature
  (default: ⌈2N/3⌉+1 of the seated Board). Sovereign Auditor credentials
  require unanimous Board signature.
- **Dual-review.** Every credential has a primary and secondary Board
  signer; no Board member may sign both slots on the same envelope.
- **Conflict-of-interest register.** Every Board member maintains a
  live register; members recuse themselves from candidate envelopes
  where they have operated the candidate's track in the preceding 24
  months.
- **LICK-signed minutes.** Every Board decision produces a LICK-signed
  minute, anchored to KoreChain.
- **Public roster.** The Board roster is published to the Sovereign
  Auditor corpus with each member's credentials, recusals, and
  attestations in the current year.

## 9. Issuance, Binding & Revocation

Credentials are issued and maintained as short-lived, evidence-bound
attestations. The issuance pipeline is:

```
 candidate            examination          board
 envelope  ──────▶    envelope   ──────▶   envelope
                       (sealed)              (signed quorum)
                                                │
                                                ▼
                                     LICK-sign → KoreID attach →
                                     KoreChain anchor → Sentinel
                                     enrolment → KoreNet.API
                                     EntitlementResolver cache
```

**Credential envelope contents.**

- Candidate KoreID persona reference.
- Track & level (e.g., `CT/Practitioner`, `LCB/Architect`).
- Scope (modules, corridors, rails, jurisdictions, value band).
- Issuance timestamp, validity window, re-attestation cadence.
- LICK signature over the envelope body (HMAC-SHA256 or RSA-4096).
- KoreChain anchor transaction ID with Merkle-inclusion proof.
- Board quorum signature bundle.

**Validity window.**

| Level | Validity | Re-attestation cadence |
|---|---|---|
| Associate | 24 months | 12 months |
| Practitioner | 18 months | 9 months |
| Engineer | 12 months | 6 months |
| Architect | 12 months | 6 months |
| Sovereign Auditor | 12 months | 3 months |

**Revocation.**

Credentials may be revoked immediately by the Board on any of the
following triggers: Sentinel observed-enforcement escalation, OmniView
drift score breach attributable to the holder, KoreNation sanctions-list
match, KoreID behavioural-binding failure, or on written request of the
candidate's sponsoring institution. Revocation writes a
`credential.revoked` KorePulse signal, anchors the revocation record
on KoreChain, and flushes the EntitlementResolver cache entry inside
KoreNet.API so subsequent ingress from the holder is fail-closed.

## 10. Institutional & Sovereign Extensions

The Academy issues three categories of non-personal credential, on the
same sovereign posture as personal credentials:

### 10.1 Institutional Accreditation

Correspondent banks, custodians, validator operators, and sovereign
partners are accredited by the Academy on the institutional frame. The
accreditation envelope encodes the institution's GBCC record, its
connector certification state (see `docs/playbooks/connector-certification.md`
and `tests/KoreNet.Connectors.Certification.Tests/`), the set of Kore
Academy personal credentials held by its named operators, and the
institution's Sentinel enforcement register. Accreditation is the
constitutional precondition for any institutional integration with
KoreNet.

### 10.2 Service Principal Attestation

Non-human service principals (automated bots, deployment pipelines,
reconciliation agents) receive a machine credential co-signed by the
Academy and LICK. Machine credentials follow the same level model but
with compressed scope (no `approve` or `attest` modes for machines; a
machine can at most operate in `change` mode, and only under the
sponsoring Engineer's active credential).

### 10.3 Sovereign Partner Treaty Credential

Sovereign partners (central banks, treasuries, multilateral institutions)
are issued a Treaty Credential co-signed by the Academy, the KoreNation
module, and the partner's sovereign identity authority. Treaty
Credentials carry the mutual-recognition posture that allows the
partner's operators to act inside their declared corridor without being
required to re-certify against the full Academy programme. The Treaty
is a constitutional instrument, not a convenience; every treaty is
published to the Sovereign Auditor corpus and ratified at the quarterly
Sovereign Readiness Attestation.

## 11. Integration with KoreNet Runtime

Kore Academy is not an external system. Its state is first-class inside
the Kore Nation runtime.

### 11.1 Entitlement Composition

Inside KoreNet.API, the EntitlementResolver composes five inputs to
reach a live EntitlementDecision: the KoreID persona, the KoreNation
jurisdiction matrix, Sentinel's current enforcement state, Hummingbird's
behavioural score, and — decisively — the active set of Kore Academy
credentials attached to the persona. A request presenting a valid LICK
signature and a valid KoreID persona but lacking an Academy credential
of the requisite track and level is rejected at the edge with
`policy.denied.no_credential`, identical in posture to a missing
entitlement.

### 11.2 Sentinel Enforcement

Sentinel maintains the `sentinel.academy` enforcement surface. Every
credential event (issued, re-attested, revoked) lands on this surface;
every operator action carries the credential reference as an evidence
attribute. Sentinel case-files for holder-attributable incidents are
cross-linked to the credential envelope and, on confirmed root-cause,
produce an automatic revocation recommendation to the Board.

### 11.3 KORS.GoLive Arming

The 19-section KORS.GoLive genesis pipeline uses Academy credentials as
arming tokens. No section may be armed in production without a
signed Architect-level credential in the corresponding track and no
sovereign ignition may be completed without at least one Sovereign
Auditor attestation appended to the ignition envelope. This is a
constitutional guarantee that every production arming is signed by a
board-attested, Academy-credentialed Architect.

### 11.4 GBCC Onboarding

The GBCC onboarding pipeline for new correspondent connectors requires
(a) an institutional accreditation envelope, (b) a named Engineer
credential on the Settlement, Card & Rails (SCR) track at the
corresponding connector tier, and (c) a Sovereign Auditor sign-off on
the connector certification test run. The connector may not enter the
production `korenet-api` dispatcher pool until all three are in place.

## 12. Evidence Envelope & KoreChain Anchoring

Every credential, every examination, every Board minute, and every
re-attestation produces an evidence envelope of the following canonical
shape:

```
{
  "credential_id": "kn-acad-cred-2026-000137",
  "holder_kore_id": "kid_2E3F7A9B1C4D8E5F",
  "track": "CT",
  "level": "Practitioner",
  "scope": {
    "modules": ["KoreVault", "PayLockX"],
    "corridors": ["KN-ZAR-ZA", "KN-USD-US"],
    "jurisdictions": ["ZA", "US"],
    "value_band": "≤ USD 10M"
  },
  "issued_at": "2026-04-19T13:14:00Z",
  "valid_until": "2027-10-19T13:14:00Z",
  "reattest_at": "2027-01-19T13:14:00Z",
  "exam_envelope_hash": "sha256:a3f7b2c8e1d4f9a6b5c2e8d1f4a7b9c3e6d5f8a1b4c7e2d9f3a6b8c1e4f7d5a2",
  "board_quorum": {
    "signatures": [
      "kid_SA1:MEQCIG8fP3nL2vQ7tYx9jK4mR1sWeDhB5cZy0uA3pN6qH8bC",
      "kid_SA2:MEUCIQDj7kR2mX9vP8wT1nB4cY5sAe0hF3zK6pL9qR2uW5dN",
      "kid_SA3:MEUCIE1pK9oX4mQ3nB7vP2wR8sT5uC6yH0zA9jL4kN1eF7gD"
    ],
    "minute_ref": "kn-acad-min-2026-000044"
  },
  "lick_signature": "lick-hs256:k3nNetAcad2026_a7f3c8e2b1d9f4a6c5e8b2d7f1a9c4e6b8d3f5a2c9e7b1d4",
  "kore_chain_anchor": {
    "tx_id": "0x7f2a1c8b4e6d9f0a3c5b7e2d4f6a8b1c5e9d0f7a2b4c6e8d1f3a5b7c9e0d2f4",
    "merkle_proof": "c4e8b2d7f1a9c4e6b8d3f5a2c9e7b1d4a7f3c8e2b1d9f4a6c5e8b2d7f1a9c4e6",
    "block_height": 7_432_118
  }
}
```

The envelope is immutable once signed. Re-attestation produces a *new*
envelope that references (by hash) the prior envelope, forming the
forward-chained credential history of the holder. Revocation produces
a terminal revocation envelope that closes the chain.

## 13. Continuous Re-Attestation

Kore Academy does not issue and forget. Every credential carries a
scheduled re-attestation obligation (§ 9). Re-attestation is not a
courtesy renewal — it is a targeted re-examination drawn from:

- The delta of production changes to the holder's track since the prior
  envelope.
- Any Sentinel incident attributable to the holder's cohort.
- Any OmniView drift score pattern attributable to the holder's track.
- Any KoreNation jurisdiction change (sanction, licence, treaty) that
  touches the holder's scope.
- A random sample from the versioned question bank to preserve coverage.

Re-attestation that fails produces a graceful downgrade (e.g., from
Engineer to Practitioner) or, on repeated failure, a revocation. The
holder retains a right of appeal; appeals are adjudicated by a recusal-
cleansed subset of the Board and every appeal outcome is anchored to
KoreChain.

## 14. Audit & Regulatory Posture

Kore Academy maintains a posture compatible with the sovereign regulators
and the institutional framework under which the Kore Nation operates.
The Academy has been engineered against the following reference
frameworks:

- **ISO/IEC 17024** — Personnel certification bodies (structural
  alignment).
- **ISO/IEC 27001 A.7.2.2** — Information security awareness, education
  & training.
- **SWIFT Customer Security Programme (CSP)** — Training attestation
  for SWIFT-touching operators.
- **PCI-DSS v4** — Training attestation for card-scheme-touching
  operators.
- **NIST SP 800-181 (NICE Framework)** — Alignment of track taxonomy
  to recognised cybersecurity work roles where applicable.
- **Basel Committee on Banking Supervision, Principles for Operational
  Resilience** — Certification of named Engineers and Architects for
  resilience-bearing change.

Every audit produces a Sovereign Academy Attestation that is published
(in redacted form) to the Sovereign Auditor corpus and anchored on
KoreChain.

## 15. Governance & Sovereign Accountability

The Kore Academy reports up into the Kore Society Sovereign DAO
Cooperative through the GOVERNANCE_PIPELINE documented at
`docs/GOVERNANCE_PIPELINE.md`. It has no independent authority to
issue credentials outside the quorum-signed Board pathway.

Governance touchpoints:

- **Quarterly Sovereign Readiness Attestation.** The Academy contributes
  a named report to each quarterly SRA: current credential inventory,
  revocations, Board recusals, curriculum deltas, examination pass
  rates, and any structural changes to the programme.
- **Sentinel Regulatory Pack.** Every Sentinel regulatory pack cycle
  includes the Academy's credential inventory snapshot, anchored and
  cross-signed.
- **Bond of Honour.** Every credential holder at Engineer level and
  above signs a Bond of Honour: a written commitment to the sovereign
  operating doctrine, to the Sentinel enforcement posture, and to the
  Board's authority. The Bond is LICK-signed, KoreID-bound, and
  anchored on KoreChain. Breach of the Bond is grounds for immediate
  revocation and referral to the Sovereign Adjudication Panel.

## 16. Rollout & Operating Cadence

Kore Academy is live. The table below names the current production
cadence:

| Cycle | Cadence | Output |
|---|---|---|
| Cohort intake | Monthly | Candidate enrolments onto each track |
| Written papers | Weekly | Sealed examination envelopes |
| Laboratory corridor runs | Continuous | Per-candidate `akskoreneet-lab` runs |
| Board sittings | Fortnightly | Credential issuance minutes |
| Re-attestation | Rolling | Per-credential delta papers |
| Curriculum republication | Triggered on production delta | Versioned canon publication |
| Sovereign Readiness Attestation | Quarterly | Academy contribution to SRA |

## 17. Closing Statement

The Kore Nation does not accept operators, services, or institutions on
faith. It accepts them on evidence. Kore Academy is the instrument by
which that evidence is produced, signed, and maintained over time. A
credential from the Academy is therefore more than a professional
qualification — it is a constitutional precondition of sovereignty
inside KoreNet and a cryptographic artefact that can be verified,
audited, and if necessary revoked, under the same doctrine that governs
every other act of state inside the Kore Nation.

Where this paper and the running platform diverge, the platform is the
authority. The Academy is a mirror of the platform it attests against,
and its highest duty is to remain faithful to that mirror.

---

*End of paper.*
