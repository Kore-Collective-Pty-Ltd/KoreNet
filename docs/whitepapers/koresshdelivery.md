# KoreSshDelivery — Sovereign SFTP / SSH delivery channel for regulator, correspondent and participant file packs

**Publication.** KN-WP-077 · Core Platform · Delivery Rail
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreSshDelivery is the sovereign SFTP / SSH delivery rail of
the Kore Nation. It is the authoritative channel through which
regulator file packs, correspondent statements, participant
daily digests, clearing outputs and evidence envelopes are
delivered over an OpenSSH-grade mutually authenticated
transport. Every delivery carries a composed envelope, a
KoreVault-custodied key pair, a recipient KoreID binding, a
retention class and a LICK-sealed receipt. No delivery leaves
the module without those five gates.

A KoreSshDelivery envelope is a durable artefact. The composer
stages the file pack, computes its canonical hash, binds it to
the recipient KoreID and to the retention class (regulator-
7-year, correspondent-3-year, participant-1-year), and seals
the envelope with a LICK HMAC-SHA256 record keyed on the
recipient. Dispatch is carried over SSH with the host and
client keys rotated on a fixed 90-day cadence. Every
acknowledgement is mapped back to the original envelope hash
and anchored on KoreChain so that a regulator asking whether
a specific file pack was delivered receives a reproducible,
anchor-backed answer.

KoreSshDelivery is paired with KoreVault (key custody),
KoreID (recipient identity), Sentinel (delivery-incident
escalation), RegulatoryGateway (regulator disclosure lens),
KoreAudit (evidence retention), KoreOrch (delivery-saga
coupling), KorePulse (signal bus) and LICK (envelope sealing).
It operates under the Kore Society Sovereign DAO Cooperative's
delivery mandate, with the Sovereign Operator accountable for
transport integrity, retention discipline and acknowledgement
attestation.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreSshDelivery inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreSshDelivery operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreSshDelivery carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Secure Transport | OpenSSH-grade mutual-authenticated transport on every leg |
| Key Custody | Host and client keys custodied in KoreVault under LICK seal |
| Delivery Attestation | Every delivery receipt KoreID-bound and anchored |
| Retention Class | Per-recipient retention under the regulator / audit class |
| SLA Discipline | Per-recipient delivery SLO enforced and breach-disclosed |
| Regulator Visibility | Regulator disclosure lens on every delivery envelope |

## 3. Scope & Positioning

**KoreSshDelivery is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Secure Transport, Key Custody, Delivery Attestation, Retention Class, SLA Discipline, Regulator Visibility |
| Primary flow | Compose → Seal → Dispatch → Acknowledge → Attest |
| Upstream dependencies (authoritative sources) | KoreID, KoreVault, LICK, Sentinel, CorridorManagement |
| Downstream consumers (authoritative sinks) | KoreAudit, RegulatoryGateway, KoreOrch, OmniView, KoreChain, KorePulse |
| Regulatory classification | ISO 27001 Annex A.13 / A.14, NIST SP 800-53 SC-8, SOC 2 Type II |

**KoreSshDelivery is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreSshDelivery is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SshDeliveryService

**Role.** Delivery admission and dispatch surface.

Admits a delivery request, resolves the recipient KoreID, composes the envelope, seals it under LICK and dispatches over SFTP. Lives in `KoreSshDelivery.Module/Services/SshDeliveryService.cs`.

### 4.2 SshDeliveryGrpcService

**Role.** gRPC-surfaced delivery endpoint.

Exposes the delivery surface under mutual-TLS 1.3 with KoreID-bound caller identity. Lives in `KoreSshDelivery.Module/Services/SshDeliveryGrpcService.cs`.

### 4.3 EnvelopeComposer

**Role.** Canonical delivery-envelope composer.

Stages the file pack, computes the canonical SHA-256 hash, binds it to the recipient KoreID and to the retention class, and prepares the envelope for LICK seal.

### 4.4 LickSealer

**Role.** LICK HMAC-SHA256 sealer.

Applies the LICK HMAC-SHA256 seal keyed on the recipient; the seal is the authoritative binding between the envelope and the recipient.

### 4.5 KeyCustodian

**Role.** Host and client key custodian.

Custodies host and client keys inside KoreVault with a 90-day rotation cadence; key material is never exposed to the module process.

### 4.6 SftpDispatcher

**Role.** OpenSSH-grade dispatch engine.

Transports the sealed envelope to the recipient SFTP endpoint with mutual-authenticated transport; dispatch records capture connection and channel identifiers.

### 4.7 AcknowledgementReconciler

**Role.** Delivery-ack reconciler.

Reconciles recipient acknowledgements to the originating envelope hash; unacknowledged envelopes breach the SLA envelope and open a Sentinel incident.

### 4.8 RetentionClassifier

**Role.** Per-recipient retention binder.

Binds each envelope to a retention class (regulator-7-year, correspondent-3-year, participant-1-year); early-delete attempts are refused.

### 4.9 DeliveryAnchor

**Role.** Triple-chain delivery anchor.

Anchors every attested delivery on KoreChain, BTC and ETH; the anchor triple is retained on the delivery record.

### 4.10 EvidenceVault

**Role.** Per-delivery evidence envelope.

Retains the envelope hash, the LICK seal, the recipient acknowledgement and the anchor triple under the retention class.

### 4.99 Operational Flow

The canonical operational flow of KoreSshDelivery is:

**Compose → Seal → Dispatch → Acknowledge → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreSshDelivery exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Dispatch a sealed delivery (gRPC)

```proto
rpc DispatchDelivery(DeliveryRequest) returns (DeliveryReceipt);

message DeliveryRequest {
  string uetr = 1;
  string recipient_kid = 2;
  string recipient_sftp_endpoint = 3;
  bytes payload = 4;                     // canonical file pack
  string payload_hash = 5;               // sha256 hex
  RetentionClass retention = 6;          // REGULATORY_7Y | CORRESPONDENT_3Y | PARTICIPANT_1Y
  string sender_kid = 7;
}

message DeliveryReceipt {
  string uetr = 1;
  string delivery_id = 2;
  string envelope_hash = 3;
  string lick_seal = 4;                  // HMAC-SHA256 hex
  repeated string anchor_triple = 5;
  DeliveryState state = 6;               // COMPOSED | SEALED | DISPATCHED | ACKNOWLEDGED | ATTESTED
  google.protobuf.Timestamp dispatched_at = 7;
}
```

### 5.2 Rotate host and client keys (JSON)

```json
POST /v1/koresshdelivery/keys/rotate
Authorization: Bearer <governance-key-rotation-token>

{
  "scope": "ALL_HOSTS",
  "cadence_days": 90,
  "previous_host_fingerprint": "sha256:1a2b3c4d5e6f7089a0b1c2d3e4f506172839405a6b7c8d9e0f1a2b3c4d5e6f70",
  "new_host_fingerprint": "sha256:2b3c4d5e6f7089a0b1c2d3e4f506172839405a6b7c8d9e0f1a2b3c4d5e6f7081",
  "quorum_signatures": [
    {"signer_kid": "kid:vault_a", "sig": "bls:0x5a6b7c8d9e0f1a2b3c4d5e6f7a8b9c0d1e2f3a4b"},
    {"signer_kid": "kid:vault_b", "sig": "bls:0xa0b1c2d3e4f5061728394a5b6c7d8e9f0a1b2c3d"},
    {"signer_kid": "kid:sovops_a", "sig": "bls:0xe1f2a3b4c5d6e7f8a9b0c1d2e3f405061728394a"}
  ]
}
```

### 5.3 Delivery replay (CLI)

```bash
koresshdelivery replay \
    --delivery ksd_2026_04_19_008214 \
    --envelope-hash sha256:4d5e6f7089a0b1c2d3e4f506172839405a6b7c8d9e0f1a2b3c4d5e6f7089a0b1 \
    --verify-lick \
    --expect-anchor-triple \
    --report /var/evidence/koresshdelivery/replay.json
```

## 6. Security & Compliance

Security in KoreSshDelivery is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated caller identity on the SFTP delivery surface | Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreSshDelivery admission gate and logged with the attempted identity. |
| Tampering | Altered delivery envelope payload in flight | Every delivery envelope carries a canonical SHA-256 hash; the KoreSshDelivery gate refuses payloads whose hash does not match the signed envelope. |
| Repudiation | Counterparty denies a completed delivery envelope | Every delivery envelope is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist. |
| Information Disclosure | Leak of delivery envelope evidence | KoreSshDelivery envelopes are sealed by LICK HMAC-SHA256 and scoped to the corridor's retention lens; KoreVault enforces scope and every access is logged. |
| Denial of Service | Flood against the SFTP delivery surface | The KoreSshDelivery admission gate is KEDA-scaled on queue depth; per-corridor and per-caller rate envelopes hold requests past ceiling and escalate to Sentinel on sustained surge. |
| Elevation of Privilege | Attempt to act outside the authorised regulator and correspondent delivery lane scope | Corridor, runbook and envelope scope is quorum-provisioned through CorridorManagement and RegulatoryGateway; out-of-scope requests fail pre-flight at the KoreSshDelivery gate. |

### 6.2 Cryptographic Primitives

- LICK HMAC-SHA256 seal on every delivery envelope envelope
- KoreID-bound mutual-TLS 1.3 between the module and every caller, callee and rail endpoint
- SHA-256 canonical hash on every payload, anchored on KoreChain + BTC + ETH
- Ed25519 signer identities across the quorum signer set (RFC 8032)
- BLS threshold signatures on quorum-released envelopes (IETF RFC 9380)

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 27001 Annex A.13 / A.14 | Communications security and secure development |
| NIST SP 800-53 SC-8 | Transmission confidentiality and integrity |
| SOC 2 Type II | Delivery-rail integrity |
| POPIA / GDPR Art. 32 | Security of processing |
| FATF R.16 | Wire transfer transparency for delivered beneficiary data |

### 6.4 Fail-Closed Posture

KoreSshDelivery is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreSshDelivery is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Dispatch latency p95 | ≤ 2 s | compose-ready → SFTP ingress |
| Delivery attestation rate | 100% | every leg attested post-ack |
| Retention adherence | 100% | no early-delete against retention class |
| Key rotation cadence | ≤ 90 d | host and client keys rotated on schedule |
| KoreSshDelivery evidence-seal rate | 100% | every terminal state LICK-sealed before close |
| KoreSshDelivery anchor-before-release | 100% | no value released without the triple-chain anchor |

### 7.2 Runbook Triggers

- **KoreSshDelivery SFTP hop stall.** A SFTP hop fails to advance within its SLO; the KoreSshDelivery gate holds the delivery envelope, emits a `delivery.stall` KorePulse signal and pages the responding operator; the stall is classified and either retried, compensated or escalated.
- **KoreSshDelivery sovereign-incident hold.** Sentinel raises a posture incident on the corridor or participant; the KoreSshDelivery gate holds admission, the delivery envelope is frozen with evidence intact, and governance clears the posture before resumption.
- **KoreSshDelivery triple-chain anchor lag.** The KoreChain + BTC + ETH anchor backlog exceeds its SLO; the KoreSshDelivery anchor gate blocks release, the anchor pipeline is replayed from the fill journal, and Sentinel opens a ticket if the backlog persists beyond two windows.
- **KoreSshDelivery evidence-seal failure.** The LICK sealer fails to seal a delivery envelope at close; the delivery envelope is held open, the LICK secret rotation is checked, and the seal is replayed under a governance-signed override if the root cause is a transient transport fault.

### 7.3 Observability Surface

- KorePulse signals: `delivery.admitted`, `delivery.advanced`, `delivery.held`, `delivery.released`, `delivery.anchored`, `delivery.closed`.
- Metrics: `delivery_admit_latency_ms`, `delivery_advance_latency_ms`, `delivery_anchor_latency_ms`, `delivery_hold_count`, `delivery_close_count`.
- Traces: admit → classify → advance → anchor → close, with the delivery envelope UETR as the span key.
- Dashboards: KoreSshDelivery Funnel, KoreSshDelivery Corridor Posture, KoreSshDelivery Anchor Health, KoreSshDelivery Evidence Integrity.
- Per-delivery envelope UETR in structured logs across admission, advance, anchor and close.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-delivery envelope envelope hash | Canonical SHA-256 retained on close |
| Per-delivery envelope LICK seal | HMAC-SHA256 seal keyed on the corridor |
| Per-delivery envelope anchor triple | KoreChain + BTC + ETH block heights |
| Per-delivery envelope Sentinel concurrence | Posture snapshot at terminal state |

## 8. Deployment Footprint

The production footprint of KoreSshDelivery is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koresshdelivery namespace |
| Namespace | koresshdelivery-prod |
| Runtime | .NET 10 (`KoreSshDelivery.Module.csproj`) + gRPC |
| Container image | kmsacr.azurecr.io/koresshdelivery:v1.0.0-gc17959199b1b |
| Replica topology | 4 composer / 4 sealer / 6 dispatcher / 2 ack-reconciler / 2 uetr-search |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM-backed sidecar for host-key custody |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreSshDelivery holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Recipient + sender identity |
| KoreVault | Host and client key custody |
| LICK | Envelope sealing |
| Sentinel | Delivery-incident posture |
| CorridorManagement | Recipient corridor scope |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreAudit | Delivery-evidence retention |
| RegulatoryGateway | Regulator-delivery disclosure lens |
| KoreOrch | Delivery-saga coupling |
| OmniView | Delivery dashboards |
| KoreChain | Delivery anchor (KoreChain leg) |
| KorePulse | Delivery signal bus |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreSshDelivery. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Secure Transport | A standing sovereign commitment of KoreSshDelivery — openssh-grade mutual-authenticated transport on every leg. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Key Custody | A standing sovereign commitment of KoreSshDelivery — host and client keys custodied in korevault under lick seal. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Delivery Attestation | A standing sovereign commitment of KoreSshDelivery — every delivery receipt koreid-bound and anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Retention Class | A standing sovereign commitment of KoreSshDelivery — per-recipient retention under the regulator / audit class. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| SLA Discipline | A standing sovereign commitment of KoreSshDelivery — per-recipient delivery slo enforced and breach-disclosed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Regulator Visibility | A standing sovereign commitment of KoreSshDelivery — regulator disclosure lens on every delivery envelope. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Compose | A declared step in the canonical operational flow of KoreSshDelivery. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Seal | A declared step in the canonical operational flow of KoreSshDelivery. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreSshDelivery. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Acknowledge | A declared step in the canonical operational flow of KoreSshDelivery. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreSshDelivery. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreSshDelivery. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to koreid | A versioned, signed, policy-bound interface with koreid. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to regulatorygateway | A versioned, signed, policy-bound interface with regulatorygateway. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreSshDelivery falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreSshDelivery is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreSshDelivery is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

## 9d. Jurisdictional Reach

KoreSshDelivery operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreSshDelivery produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koresshdelivery' — originating module identifier |
| `transition` | Named flow stage (see §4.99) |
| `actor.korekoid` | KoreID signer certificate thumbprint |
| `actor.persona` | Persona class (institutional, sovereign, etc.) |
| `actor.entitlement` | Entitlement token reference |
| `payload.hash` | SHA-256 over canonical payload |
| `policy.binding` | Policy binding reference (LICK-signed) |
| `corridor` | Corridor slug (e.g. `swift.mt103`) |
| `timestamp.utc` | RFC 3339 UTC timestamp (±50ms of network) |
| `signature.lick` | HMAC-SHA256 over canonical envelope |
| `anchor.korechain.tx` | KoreChain transaction ID |
| `anchor.external` | Bitcoin / Ethereum / TRON anchor refs |

Auditors, regulators, and authorised counterparties receive envelopes through the OmniView export plane under entitlement. Exports are themselves LICK-signed, KoreID-bound, anchored on KoreChain, and *replayable* — an auditor cannot receive an envelope and then have its contents silently changed. If any field on an envelope is subsequently disputed, the on-chain anchor is the authoritative reference.

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by KoreSshDelivery in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated caller identity on the SFTP delivery surface

**Adversary intent.** An actor attempts the following against KoreSshDelivery: fabricated caller identity on the sftp delivery surface. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every caller is bound to a KoreID-issued channel credential; unbound calls are refused at the KoreSshDelivery admission gate and logged with the attempted identity.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresshdelivery.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered delivery envelope payload in flight

**Adversary intent.** An actor attempts the following against KoreSshDelivery: altered delivery envelope payload in flight. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every delivery envelope carries a canonical SHA-256 hash; the KoreSshDelivery gate refuses payloads whose hash does not match the signed envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresshdelivery.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Counterparty denies a completed delivery envelope

**Adversary intent.** An actor attempts the following against KoreSshDelivery: counterparty denies a completed delivery envelope. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every delivery envelope is LICK HMAC-SHA256 sealed, anchored on the KoreChain + BTC + ETH triple-chain and retained under the regulatory retention class; repudiation requires producing a divergent anchored record, which does not exist.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koresshdelivery.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreSshDelivery from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreSshDelivery. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreSshDelivery over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Compose.**

KoreSshDelivery performs the `compose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Seal.**

KoreSshDelivery performs the `seal` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Dispatch.**

KoreSshDelivery performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Acknowledge.**

KoreSshDelivery performs the `acknowledge` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KoreSshDelivery performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreSshDelivery are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-SSD-01 | Host key compromise through rotation gap | Catastrophic | KeyCustodian rotates host keys every 90 days under KoreVault custody; emergency rotation path on any compromise signal; residual Low. |
| RR-SSD-02 | Delivery acknowledgement forged | High | AcknowledgementReconciler binds each ack to the envelope hash and to the recipient KoreID; forged acks fail the binding; residual Low. |
| RR-SSD-03 | Envelope delivered outside retention class | High | RetentionClassifier binds the envelope at compose; early-delete and mis-class moves refused; residual Low. |
| RR-SSD-04 | SFTP transport downgrade attempt | High | SftpDispatcher enforces OpenSSH KEX and cipher policy; downgrade attempts refused and logged; residual Low. |
| RR-SSD-05 | LICK seal replay across recipients | Medium | LickSealer keys the HMAC on the recipient KoreID; cross-recipient replay produces a different seal and fails; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Dispatch latency p95 | ≤ 2 s | compose-ready → SFTP ingress |
| Delivery attestation rate | 100% | every leg attested post-ack |
| Retention adherence | 100% | no early-delete against retention class |
| Key rotation cadence | ≤ 90 d | host and client keys rotated on schedule |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 27001 Annex A.13 / A.14 — Communications security and secure development
- NIST SP 800-53 SC-8 — Transmission confidentiality and integrity
- SOC 2 Type II — Delivery-rail integrity
- POPIA / GDPR Article 32 — Security of processing
- FATF Recommendation 16 — Wire transfer transparency
- OpenSSH architecture specification (IETF RFC 4251)
- IETF RFC 9380 — BLS signatures
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `KoreSshDelivery.Module/Services/SshDeliveryService.cs`
- KoreNet internal: `KoreSshDelivery.Module/Services/SshDeliveryGrpcService.cs`
- KoreNet internal: `KoreVault.Module` — host and client key custody
- KoreNet internal: `KoreID.Module` — recipient identity binding
- KoreNet internal: `KoreAudit.Module` — delivery evidence retention

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-077.*
