# LICK — Liquidity Instrument Control Kernel and signing layer

**Publication.** KN-WP-009 · Core Platform · Cryptographic Spine
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![LICK — sovereign hero plate](assets/heroes/lick.png)

> *Liquidity Instrument Control Kernel and signing layer.*

## 1. Abstract

LICK — Liquidity Injection and Collateral Keying, per the PayLockx
companion repository glossary — is the sovereign cryptographic spine of
the Kore Nation. It is the module that owns every signing key used by
the platform, every HMAC shared-secret, every RSA-4096 HSM-backed
private key, every ECDSA + Dilithium3-SHA3 hybrid key pair, and the
policy-binding layer that refuses to sign anything that is not
accompanied by the corresponding authorisation envelope.

Doctrinally LICK is the *no-policy no-sign* boundary. There is no code
path anywhere in the Kore ecosystem through which a signature can be
obtained without a valid policy binding. The policy binding names the
envelope (what is being signed), the authorised signer (who is allowed
to sign it), the authorised counterparty (who the signature is intended
to satisfy), the authorised window (when the signature is valid), and
the authorised rail (where the signature may be used). A signing
request missing any of these elements is rejected at the LICK gateway
and the attempt is logged to KoreChain as a signing-floor breach.

LICK operates the platform's *dual-floor* cryptography. The HMAC-SHA256
floor (RFC 2104) is used for service-to-service attestation, LICK JWT
bearer validation on KoreNet.API, and high-throughput receipt signing.
The RSA-4096 HSM ceiling (FIPS 140-3 Level 3 via Azure Dedicated HSM)
is used for sovereign-tier authorisations — NCD issuance, KORS.GoLive
arming, high-value (>£1M-equivalent) transfer authorisations, and the
release-note notarisation path signed by all four sovereign signatories
(BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General
Benjii).

Finally, LICK runs the *tri-party key-ceremony*. Key generation,
rotation and destruction are never performed by a single party. Every
ceremony requires three authorised participants (the operator quorum
member, the compliance officer, the external notary) physically
present in the HSM operator session (or, in approved remote
ceremonies, cryptographically co-present via the three-way attestation
protocol). The ceremony emits a signed receipt that is stored in
KoreChain alongside the HSM attestation log — the doctrinal *receipt
chain* that lets the Kore Nation prove the lineage of every active
signing key.

This white paper defines, in sovereign institutional terms, the constitutional role of LICK inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Every sovereign act in the Kore Nation is signed. There is no other kind.*

---

## 2. Sovereign Pillars

LICK carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| HMAC-SHA256 | Production signing floor |
| RSA-4096 HSM | Sovereign signing ceiling |
| Policy Binding | Payload + policy + intent |
| ULL Liquidity Layer | Universal Liquidity Ledger |
| Key Rotation | Tri-party ceremony |
| Receipt Chain | Signed operation receipts |

## 3. Scope & Positioning

**LICK is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | HMAC-SHA256, RSA-4096 HSM, Policy Binding, ULL Liquidity Layer, Key Rotation, Receipt Chain |
| Primary flow | Policy → Bind → Sign → Verify → Receipt |
| Upstream dependencies (authoritative sources) | KoreID, KoreNation, QU.E.S.T. |
| Downstream consumers (authoritative sinks) | KoreNet.API, KoreVault, KoreChain, Sentinel, PayLockX, GBCC |
| Regulatory classification | FIPS 140-3 Level 3, NIST SP 800-57, NIST PQC Round 4 |

**LICK is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

LICK is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 SigningGateway

**Role.** Single ingress for every signing request in the platform.

Exposes `POST /v1/sign` for HMAC-SHA256 signatures and `POST /v1/hsm/sign` for RSA-4096 HSM signatures. Every request must carry a valid policy binding envelope; requests without one are refused at the gateway and logged to KoreChain as signing-floor breaches.

### 4.2 PolicyBinder

**Role.** Enforces the no-policy no-sign doctrinal boundary.

Parses the policy binding on every signing request: the envelope hash, the authorised signer identity (bound to KoreID), the authorised counterparty, the authorised window, and the authorised rail. Any missing element causes rejection. Valid bindings are persisted for the duration of the signature's validity for audit.

### 4.3 HmacFloor

**Role.** HMAC-SHA256 signing for high-throughput service-to-service use.

Backed by AKS-local key material protected by the Azure Dedicated HSM-sealed KEK. Used for KoreNet.API ingress verification, receipt signing, and service-mesh attestation. Rotation cadence: 30 days under quorum approval.

### 4.4 HsmCeiling

**Role.** RSA-4096 HSM signing for sovereign-tier authorisations.

Backed by Azure Dedicated HSM (FIPS 140-3 Level 3). Used for NCD issuance, KORS.GoLive arming, high-value (>£1M-equivalent) transfer authorisations, and release-note notarisation. Each HSM sign operation produces an HSM attestation log entry anchored to KoreChain.

### 4.5 KeyCeremonyOrchestrator

**Role.** Tri-party HSM key generation / rotation / destruction.

Every key ceremony requires three authorised participants (operator quorum member, compliance officer, external notary) co-present via the three-way attestation protocol. Emits a signed ceremony receipt that is committed to KoreChain alongside the HSM attestation log.

### 4.6 QuadSignatoryCollector

**Role.** Collects the four sovereign notarisation signatures.

For release notes and notarised financial documentation, enforces the four-signatory requirement: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, and General Benjii. Requests missing any of the four are rejected at the collector and the attempt is logged.

### 4.7 ReceiptChain

**Role.** Forward-chained audit of every signing operation.

Every signing operation — successful or failed — is appended to the `lick-receipt-<environment>` KoreChain stream with a forward-chained SHA-256 hash over the policy binding, the signer identity, the timestamp, and the outcome. The stream is the canonical audit record of LICK's signing floor.

### 4.8 PqcHybridSigner

**Role.** ECDSA + Dilithium3-SHA3 hybrid signing for quantum-resistant paths.

For KoreMesh, KoreSettlement S2S IBAN, and external sovereign attestations, produces hybrid ECDSA (P-384) + Dilithium3-SHA3 signatures. A verifier must validate both components; this gives a binding defence against both classical forgery and future quantum attack.

### 4.99 Operational Flow

The canonical operational flow of LICK is:

**Policy → Bind → Sign → Verify → Receipt**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

LICK exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Signing request (HMAC floor)

```http
POST /v1/sign HTTP/1.1
Host: lick.korenet.cloud
Content-Type: application/json

{
  "floor": "hmac",
  "policy_binding": {
    "envelope_hash": "a1b2c3...",
    "authorised_signer": "bw-maiden",
    "authorised_counterparty": "IVESZAJJXXX",
    "authorised_window": { "not_before": "...", "not_after": "..." },
    "authorised_rail": "swift-mt"
  },
  "message": "base64(canonical-envelope)"
}
```

### 5.2 Signing request (HSM ceiling)

```http
POST /v1/hsm/sign HTTP/1.1
Host: lick.korenet.cloud
Content-Type: application/json

{
  "ceiling": "hsm-rsa4096",
  "policy_binding": { "...": "..." },
  "quad_signatories_required": ["bw-maiden", "governor", "kss-dao", "gen-benjii"],
  "message": "base64(canonical-envelope)"
}
```

### 5.3 ReceiptChain leaf

```json
{
  "receipt_id": "lick-rcpt-01HW9DQR...",
  "floor_or_ceiling": "hsm-rsa4096",
  "policy_binding_hash": "a1b2c3...",
  "signer_identity": "bw-maiden",
  "signed_at": "2026-04-19T18:12:44.362Z",
  "outcome": "signed",
  "korechain_epoch": 1812488,
  "forward_chain_prev": "prev-leaf-hash",
  "forward_chain_hash": "this-leaf-hash"
}
```

## 6. Security & Compliance

Security in LICK is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Signing request without valid policy binding | PolicyBinder rejects; LICK has no code path to sign without a valid binding; attempts logged as floor breaches. |
| Tampering | Unauthorised key export | HSM-sealed keys are non-exportable; key material never leaves the HSM boundary; ceremonies are attested. |
| Repudiation | Signer denies the signing operation | Every sign operation writes to the ReceiptChain anchored on KoreChain with signer identity and timestamp. |
| Information Disclosure | Side-channel key leakage | Azure Dedicated HSM (FIPS 140-3 Level 3) side-channel protections; operations are ratelimited to prevent side-channel harvesting. |
| Denial of Service | HSM saturation under load | HMAC floor handles the high-volume path; HSM ceiling only for sovereign-tier; HSM queue depth is a golden signal. |
| Elevation of Privilege | Quorum bypass in key ceremony | Three-way attestation protocol requires physical or cryptographic co-presence of the three ceremony parties. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 (RFC 2104) signing floor
- RSA-4096 HSM signing ceiling (FIPS 140-3 L3)
- ECDSA P-384 + Dilithium-5 hybrid signatures for PQC paths
- BLS threshold signatures for validator-mesh operations
- Tri-party key-ceremony receipts

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| FIPS 140-3 Level 3 | HSM-protected key material |
| NIST SP 800-57 | Key management guidance |
| NIST PQC Round 4 | Dilithium-5 and Kyber-1024 alignment |
| eIDAS QSCD | Qualified Signature Creation Device for sovereign signing |
| ISO/IEC 19790 | Security requirements for cryptographic modules |

### 6.4 Fail-Closed Posture

LICK is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

LICK is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| HMAC sign p95 | ≤ 3 ms | floor |
| HSM sign p95 | ≤ 180 ms | ceiling |
| Policy-binder validation p95 | ≤ 8 ms | per request |
| Ceremony duration | Variable by class | bounded by script |
| Receipt-chain append p95 | ≤ 12 ms | per receipt |

### 7.2 Runbook Triggers

- **HSM saturation.** Route to floor, escalate ceiling operations to supervisor quorum, open KorePulse P1.
- **Policy binder denial spike.** Engage platform supervisor, review binding sources, open Sentinel CRIT if malicious.
- **Ceremony abort.** Preserve partial evidence, engage compliance supervisor, commit abort attestation.
- **Receipt-chain gap.** Halt signing, engage LICK supervisor, open Sentinel CRIT-1.

### 7.3 Observability Surface

- Prometheus scrape (sign_latency, hsm_queue_depth, policy_binder_reject_rate, receipt_append_latency).
- OTLP spans on every signing operation.
- Grafana dashboard `lick/floor` + `lick/ceiling` + `lick/ceremonies`.
- HSM health scrape (FIPS state, tamper count).
- Receipt-chain tail monitored against KoreChain anchor cadence.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Sign operation | ReceiptChain leaf + KoreChain anchor |
| Policy binding | Signed binding envelope |
| Ceremony | Tri-party signed ceremony pack |
| Quad-signatory collection | Signed collection envelope |
| Daily floor/ceiling attestation | Signed daily summary |

## 8. Deployment Footprint

The production footprint of LICK is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — lick namespace + Azure Dedicated HSM |
| Namespace | lick-prod |
| Runtime | .NET 10 + HSM client + policy binder |
| Container image | kmsacr.azurecr.io/lick:v1.0.0-g3c13f6fd6f97 |
| Replica topology | 8 floor / 4 ceiling / 2 ceremony |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; HSM session affinity |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

LICK holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Authorised signer identity |
| KoreNation | Sovereign policy binding |
| QU.E.S.T. | Ceremony authorisations |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreNet.API | Ingress signature verification |
| KoreVault | Posting signatures |
| KoreChain | Batch commit signatures |
| Sentinel | Enforcement signatures |
| PayLockX | Quorum signatures |
| GBCC | Dispatch signatures |
| KoreSettlement | Finality signatures |
| KoreMesh | PQC-hybrid signatures |
| Escrow | Release signatures |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of LICK. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| HMAC-SHA256 | A standing sovereign commitment of LICK — production signing floor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| RSA-4096 HSM | A standing sovereign commitment of LICK — sovereign signing ceiling. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Policy Binding | A standing sovereign commitment of LICK — payload + policy + intent. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| ULL Liquidity Layer | A standing sovereign commitment of LICK — universal liquidity ledger. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Key Rotation | A standing sovereign commitment of LICK — tri-party ceremony. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Receipt Chain | A standing sovereign commitment of LICK — signed operation receipts. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Policy | A declared step in the canonical operational flow of LICK. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Bind | A declared step in the canonical operational flow of LICK. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Sign | A declared step in the canonical operational flow of LICK. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Verify | A declared step in the canonical operational flow of LICK. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Receipt | A declared step in the canonical operational flow of LICK. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within LICK. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreChain | A versioned, signed, policy-bound interface with KoreChain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by LICK falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in LICK is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

LICK is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

LICK operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by LICK produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'lick' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by LICK in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Signing request without valid policy binding

**Adversary intent.** An actor attempts the following against LICK: signing request without valid policy binding. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** PolicyBinder rejects; LICK has no code path to sign without a valid binding; attempts logged as floor breaches.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.lick.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Unauthorised key export

**Adversary intent.** An actor attempts the following against LICK: unauthorised key export. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** HSM-sealed keys are non-exportable; key material never leaves the HSM boundary; ceremonies are attested.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.lick.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Signer denies the signing operation

**Adversary intent.** An actor attempts the following against LICK: signer denies the signing operation. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every sign operation writes to the ReceiptChain anchored on KoreChain with signer identity and timestamp.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.lick.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing LICK from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in LICK. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to LICK over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Policy.**

LICK performs the `policy` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Bind.**

LICK performs the `bind` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Sign.**

LICK performs the `sign` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Verify.**

LICK performs the `verify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Receipt.**

LICK performs the `receipt` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for LICK are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-LICK-01 | HSM saturation | High | HMAC floor fallback + HSM queue-depth alerts; residual Medium. |
| RR-LICK-02 | Policy-binder bypass | High | Architectural enforcement + attempt logging; residual Low. |
| RR-LICK-03 | Ceremony abort | Medium | Partial-evidence preservation + compliance review; residual Low. |
| RR-LICK-04 | Receipt-chain gap | High | Forward-chain hashes + KoreChain anchor + CRIT-1; residual Low. |
| RR-LICK-05 | PQC path regression | Medium | Hybrid signatures maintained until PQC mature; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Signing Modes | HMAC + HSM | dual-floor crypto |
| Rotation | Quorum-gated | tri-party ceremony |
| Policy Binding | Mandatory | no-policy no-sign |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- FIPS 140-3 Level 3 — HSM requirements
- NIST SP 800-57 Part 1 Rev. 5 — Key Management
- NIST PQC — ML-KEM (FIPS 203), ML-DSA (FIPS 204)
- eIDAS — Qualified Signature Creation Device
- KoreNet internal: `LICK.Module/SigningGateway/*`, `PolicyBinder/*`, `HsmCeiling/*`, `ReceiptChain/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-009.*
