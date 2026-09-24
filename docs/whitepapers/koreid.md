# KoreID — Sovereign identity, passport and entitlement fabric

**Publication.** KN-WP-003 · Core Platform · Identity Plane
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreID — sovereign hero plate](assets/heroes/koreid.png)

> *Sovereign identity, passport and entitlement fabric.*

## 1. Abstract

KoreID is the sovereign identity and entitlement fabric of the Kore Nation.
It issues, binds, verifies, and revokes every credential used to act
within the platform — human operator certificates, service-mesh
certificates, rail-connector certificates, sovereign attestations, signer
certificates for multi-signature transactions, and the KorePassport
verifiable credential used for correspondent identification. Every request
passing through KoreNet.API carries a KoreID-issued certificate; every
KoreChain commit carries a KoreID-bound signer identity; every KoreVault
extraction carries a KoreID quorum attestation.

The doctrinal role of KoreID is to make *every act traceable to an
authorised identity*. The platform permits no unauthenticated action,
no anonymous commit, no service-to-service call without mTLS — and the
mTLS is founded on an HSM-backed X.509 PKI whose root lives in Azure Key
Vault (`koreconfigsa`) under the control of a tri-party ceremony. KoreID
issues short-lived certificates (default 15 minutes for signer certs,
24 hours for service certs, 90 days for persona certs), enforcing the
principle that no credential outlives its authorisation window.

KoreID also operates the *Entitlement Graph*: the per-identity, per-rail,
per-corridor, per-jurisdiction matrix that decides whether a given identity
may act on a given instruction. The graph is continuously evaluated
against KoreNation's sovereign jurisdiction policy (what the jurisdiction
allows), GBCC's correspondent playbooks (what the rails permit), Sentinel's
risk state (what the enforcement spine has not frozen), and the operator's
behavioural baseline (what Hummingbird deems consistent with their
profile). An entitlement evaluation returns a signed decision token that
KoreNet.API stamps onto the request envelope and that downstream services
are required to verify before executing.

Finally, KoreID is the home of *Behavioural Binding*. Certificates alone
are insufficient in the sovereign threat model — a stolen certificate must
not be enough to authorise a £2.5M GBP transfer. KoreID therefore binds
each active session to device fingerprint, geographic posture, velocity
band, and Hummingbird behavioural score. A mismatch between the certificate
and the bound behavioural envelope causes live revocation with an OCSP
cache refresh window of under five seconds.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreID inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *Identity in the Kore Nation is not a username. It is a signed, revocable, entitled, attested persona — renewed on every sovereign act.*

---

## 2. Sovereign Pillars

KoreID carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| KorePassport | Verifiable sovereign credential |
| X.509 PKI | Institutional mTLS · HSM-backed |
| Entitlement Graph | Role · scope · rail · corridor |
| Behavioural Binding | Device · geography · velocity |
| Revocation | CRL · OCSP · live attestation |
| Zero-Trust Issuance | Multi-party approval |

## 3. Scope & Positioning

**KoreID is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | KorePassport, X.509 PKI, Entitlement Graph, Behavioural Binding, Revocation, Zero-Trust Issuance |
| Primary flow | Enrol → Verify → Issue → Bind → Attest |
| Upstream dependencies (authoritative sources) | LICK, KoreNation, Sentinel, Hummingbird |
| Downstream consumers (authoritative sinks) | KoreNet.API, KoreVault, KoreCard, PayLockX, OmniView |
| Regulatory classification | eIDAS (EU), FIDO2/WebAuthn, W3C DID + VC |

**KoreID is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreID is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 PKIAuthority (Root + Intermediates)

**Role.** HSM-backed X.509 PKI with root held in Azure Dedicated HSM.

Root CA generated in a tri-party ceremony (operator, compliance, external notary), held offline in Azure Dedicated HSM under the `koreconfigsa` key vault lineage. Intermediate CAs for service mesh, signer certificates, persona certificates, and rail-connector certificates issued from the root on a signed governance schedule.

### 4.2 CertificateIssuer

**Role.** Short-lived certificate mint for every identity class.

Signer certificates: 15 minutes (matches the InvisibleForceValidator window). Service mesh certificates: 24 hours (mTLS rotation cadence). Persona certificates: 90 days. Rail-connector certificates: 30 days. All issued via the PKIAuthority and distributed through the EntitlementGraph attestation channel.

### 4.3 EntitlementGraph

**Role.** Persona × corridor × jurisdiction policy engine.

Backed by a graph database (cosmos-gremlin) with nodes for identities, corridors, rails, jurisdictions, asset classes, and operations; edges carry entitlement assertions signed by the appropriate authority (KoreNation for jurisdictional assertions, Sentinel for risk assertions, KoreTreasury for exposure assertions).

### 4.4 BehaviouralBinder

**Role.** Binds certificate to device, geography, velocity and Hummingbird score.

At authentication time, the presenting certificate is bound to the session's device fingerprint (TLS stack signature, user-agent, WebAuthn attestation if present), geographic posture (IP-geo with sovereign jurisdiction cross-check), velocity band (requests/second), and Hummingbird behavioural score. A drift from the binding triggers live revocation.

### 4.5 OCSPResponder

**Role.** Live certificate revocation with ≤5s cache refresh.

Every certificate carries an OCSP URL pointing to the KoreID responder. A revoked certificate is reflected in the OCSP response within 5 seconds of the revocation decision. Responders are geographically distributed across three AKS regions for availability.

### 4.6 KorePassport

**Role.** Verifiable credential for correspondent identification.

W3C Verifiable Credential issued by KoreID, bound to a sovereign DID (`did:kore:<nation>:<identity>`), signed with the Kore Nation's institutional credential key. Used for correspondent-bank introduction, regulatory onboarding, and bilateral sovereign attestations.

### 4.7 RevocationCoordinator

**Role.** Dispatches revocation events across the platform.

On a revocation decision (from compliance, from Sentinel, from the operator quorum, from the BehaviouralBinder), the coordinator publishes revocation events to KorePulse, invalidates active sessions via KoreNet.API, freezes KoreVault entitlements, and writes the revocation attestation to KoreChain.

### 4.8 EntitlementDecisionCache

**Role.** Short-TTL cache of signed entitlement decisions for hot paths.

Signed EntitlementDecision tokens are cached by (identity, corridor, rail, amount-band) tuple with a TTL that does not exceed the shortest lifetime of any input (typically the 15-minute signer cert). Cache hits are served from memory; cache misses re-evaluate against the EntitlementGraph.

### 4.99 Operational Flow

The canonical operational flow of KoreID is:

**Enrol → Verify → Issue → Bind → Attest**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreID exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Short-lived signer certificate issuance

```http
POST /v1/certificates/issue HTTP/1.1
Host: id.korenet.cloud
Authorization: LICK HMAC-SHA256
Content-Type: application/json

{
  "subject_persona": "bw-maiden",
  "class": "signer",
  "validity_minutes": 15,
  "corridor_scope": ["gbcc-swift-eu", "koresettlement-mx"],
  "device_binding": { "fingerprint": "abc123...", "webauthn_assertion": "..." },
  "geo_binding": { "country": "ZA", "city_zone": "SAND" }
}
```

### 5.2 Signed entitlement decision

```json
{
  "persona": "bw-maiden",
  "corridor": "gbcc-swift-eu",
  "rail": "swift-mt",
  "amount_band": { "max_value": "1000000.00", "currency": "EUR" },
  "allowed": true,
  "expires_at": "2026-04-19T18:27:44Z",
  "bindings": {
    "device":    "abc123...",
    "geo":       "ZA.SAND",
    "velocity_band": "tier-2",
    "behavioural_score": 0.14
  },
  "signature": "MEUCIQC...=="
}
```

### 5.3 OCSP response excerpt

```text
thisUpdate:       2026-04-19T18:12:39.000Z
nextUpdate:       2026-04-19T18:12:44.000Z
responderID:      CN=KoreID OCSP Responder 02
certStatus:       good | revoked(reason=keyCompromise) | unknown
```

## 6. Security & Compliance

Security in KoreID is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Impersonation using a stolen certificate | Certificates are short-lived (15 minutes for signer certs) and bound to device, geography, velocity, and Hummingbird behavioural score. A drift beyond the binding revokes the certificate live. |
| Tampering | Rogue CA issuance outside the governance path | Root CA held in Azure Dedicated HSM; issuance requires a tri-party ceremony; every issuance is logged to KoreChain. |
| Repudiation | Signer denies having signed a presented assertion | Every certificate issuance and every signing operation writes to the LICK ReceiptChain anchored on KoreChain. |
| Information Disclosure | OCSP leak of private certificate metadata | OCSP responses expose revocation status only; no PII, no envelope content; responders are geographically isolated. |
| Denial of Service | OCSP responder saturation | Three geographically-distributed responders; stapled OCSP at the edge; mandatory ≤5s cache refresh is a soft target, hard cap 30s. |
| Elevation of Privilege | Entitlement decision cache poisoning | Cache is in-process with short TTL; every decision is signed by the EntitlementResolver; cache lookups validate signature. |

### 6.2 Cryptographic Primitives

- X.509 PKI rooted in Azure Dedicated HSM (FIPS 140-3 Level 3)
- RSA-4096 for root; ECDSA P-384 for intermediates and signer certs
- Dilithium-5 signatures on sovereign attestations (PQC path)
- W3C Verifiable Credentials for the KorePassport
- SPIFFE/SPIRE-compatible identity model for service mesh

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| eIDAS (EU) | Qualified certificate path for operator identities |
| FIDO2/WebAuthn | Device binding for operator persona certs |
| W3C DID + VC | KorePassport interchange with allied sovereigns |
| ISO/IEC 27001 | Identity governance controls |
| NIST SP 800-63-3 | AAL3 for sovereign-tier persona authentication |

### 6.4 Fail-Closed Posture

KoreID is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreID is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Certificate issuance p95 | ≤ 600 ms | signer cert path |
| OCSP response p95 | ≤ 120 ms | global |
| Revocation propagation | ≤ 5 s | edge-to-reject |
| Entitlement decision p95 | ≤ 40 ms | cache hit |
| PKI availability | 99.99% per quarter | per region |

### 7.2 Runbook Triggers

- **Responder latency breach.** Scale responder replicas, refresh stapled OCSP caches, escalate to PKI supervisor, open KorePulse P2.
- **Revocation gap.** Force global cache invalidation, verify RevocationCoordinator health, engage LICK for re-attestation.
- **PKI ceremony required.** Convene tri-party ceremony (operator, compliance, external notary), follow signed ceremony script, commit receipts to KoreChain.
- **Entitlement-graph inconsistency.** Halt entitlement-sensitive operations, engage graph-store supervisor, reconcile from KoreChain anchor.

### 7.3 Observability Surface

- Prometheus scrape on `/metrics` (issue_latency, ocsp_latency, entitlement_eval_latency, cache_hit_rate).
- OTLP spans on every issuance, revocation and entitlement eval.
- Grafana dashboard `koreid/pki` + `koreid/entitlement`.
- Alertmanager routes by severity → KorePulse / QU.E.S.T. console.
- External monitoring of OCSP responder endpoints.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Certificate issuance | LICK ReceiptChain + KoreChain anchor |
| Revocation event | KoreID revocation ledger + KoreChain |
| Entitlement decision | Signed decision with persona + corridor binding |
| Ceremony receipt | Tri-party signed pack committed to KoreChain |
| Daily PKI attestation | Signed daily summary |

## 8. Deployment Footprint

The production footprint of KoreID is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — koreid namespace |
| Namespace | koreid-prod |
| Runtime | ASP.NET Core 10 + Azure Dedicated HSM attach |
| Container image | kmsacr.azurecr.io/koreid-pki:v1.0.0-g40bfb30883c3 |
| Replica topology | 6 responders / 4 issuers / 4 entitlement evaluators |
| Resource footprint (per replica) | 2 vCPU / 2Gi per replica; HSM session affinity |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreID holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| LICK | PKI root ceremony HSM operations |
| KoreNation | Jurisdictional entitlement overlays |
| Sentinel | Revocation on enforcement decisions |
| Hummingbird | Behavioural binding inputs |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreNet.API | Signer certs + entitlement decisions |
| KoreVault | Persona eligibility for encumbrance |
| KoreCard | Cardholder persona certs |
| PayLockX | Signer personas in multi-sig quorum |
| OmniView | Operator console subscription gate |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreID. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| KorePassport | A standing sovereign commitment of KoreID — verifiable sovereign credential. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| X.509 PKI | A standing sovereign commitment of KoreID — institutional mtls · hsm-backed. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Entitlement Graph | A standing sovereign commitment of KoreID — role · scope · rail · corridor. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Behavioural Binding | A standing sovereign commitment of KoreID — device · geography · velocity. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Revocation | A standing sovereign commitment of KoreID — crl · ocsp · live attestation. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Zero-Trust Issuance | A standing sovereign commitment of KoreID — multi-party approval. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Enrol | A declared step in the canonical operational flow of KoreID. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Verify | A declared step in the canonical operational flow of KoreID. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Issue | A declared step in the canonical operational flow of KoreID. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Bind | A declared step in the canonical operational flow of KoreID. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Attest | A declared step in the canonical operational flow of KoreID. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreID. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreNet.API | A versioned, signed, policy-bound interface with KoreNet.API. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to LICK | A versioned, signed, policy-bound interface with LICK. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreID falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreID is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreID is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreID operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreID produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koreid' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreID in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Impersonation using a stolen certificate

**Adversary intent.** An actor attempts the following against KoreID: impersonation using a stolen certificate. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Certificates are short-lived (15 minutes for signer certs) and bound to device, geography, velocity, and Hummingbird behavioural score. A drift beyond the binding revokes the certificate live.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreid.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Rogue CA issuance outside the governance path

**Adversary intent.** An actor attempts the following against KoreID: rogue ca issuance outside the governance path. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Root CA held in Azure Dedicated HSM; issuance requires a tri-party ceremony; every issuance is logged to KoreChain.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreid.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Signer denies having signed a presented assertion

**Adversary intent.** An actor attempts the following against KoreID: signer denies having signed a presented assertion. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every certificate issuance and every signing operation writes to the LICK ReceiptChain anchored on KoreChain.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koreid.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreID from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreID. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreID over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Enrol.**

KoreID performs the `enrol` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Verify.**

KoreID performs the `verify` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Issue.**

KoreID performs the `issue` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Bind.**

KoreID performs the `bind` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Attest.**

KoreID performs the `attest` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreID are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-ID-01 | Root-CA key compromise | Catastrophic | Azure Dedicated HSM + tri-party ceremony + offline; residual Low. |
| RR-ID-02 | Short-lived cert replay after revocation | High | Live OCSP + 5s propagation + session binding; residual Low. |
| RR-ID-03 | Entitlement-graph mutation outside governance | High | Signed envelope + KoreChain anchoring; residual Low. |
| RR-ID-04 | Behavioural-binder false positive revocation | Medium | Operator review path + instant re-issue; residual Low. |
| RR-ID-05 | Responder DoS | Medium | Geographic redundancy + stapled OCSP; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Credential Types | 7+ | human, service, sovereign, rail |
| Revocation | < 5 s | live attestation cache |
| Binding Factors | ≥ 3 | cert + device + behavioural |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- W3C Verifiable Credentials Data Model 1.1
- W3C Decentralized Identifiers (DIDs) v1.0
- RFC 5280 — Internet X.509 Public Key Infrastructure
- NIST SP 800-63-3 — Digital Identity Guidelines (AAL3)
- FIDO2 / WebAuthn Level 3
- KoreNet internal: `KoreID.Module/PKIAuthority/*`, `EntitlementGraph/*`, `BehaviouralBinder/*`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-003.*
