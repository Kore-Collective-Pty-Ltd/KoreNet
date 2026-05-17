# KoreNet.API — Sovereign gateway for institutional transfer orchestration

**Publication.** KN-WP-001 · Core Platform · Edge Gateway
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

![KoreNet.API — sovereign hero plate](assets/heroes/korenet-api.png)

> *Sovereign gateway for institutional transfer orchestration.*

## 1. Abstract

KoreNet.API is the sovereign front door of the Kore Nation. It is the only
authorised ingress plane through which any regulated instruction — fiat
transfer, crypto swap, escrow arming, vault extraction, genesis activation —
may lawfully enter the platform. Every request crossing this surface is
treated as a sovereign act and is required to carry a LICK-signed envelope,
a KoreID signer certificate, and a corridor-valid entitlement token. Without
all three the gateway is required by policy to halt the request at the edge,
emit a `policy.denied` KorePulse signal, and record the rejection on the
KoreChain audit stream.

The module sits at the canonical ingress seam between the external world
(correspondent banks, trading venues, partner sovereigns, operator
consoles, partner APIs) and the internal KoreNet command surface
(KoreOrchestrator, Sentinel, KoreVault, PayLockX, GBCC, KoreSettlement).
It does not execute business logic itself — it authenticates, authorises,
normalises, routes, and *attests*. Every successful ingress produces an
immutable evidence receipt keyed by UETR, PID and KoreID, anchored on
KoreChain within the quorum-finality window, and surfaced through the
Omnivision (UV) drift plane for reconciliation across the five ledger
layers.

The doctrinal posture of KoreNet.API is *fail-closed by default*. A missing
signature, a stale certificate, a mismatched policy binding, a rate-limit
overrun, a sanctions-list hit or an unresolved KRPT tripwire must cause the
request to fail at the gateway rather than downstream. This is enforced
both at the ASP.NET Core middleware layer (LICK HMAC verifier, entitlement
validator, InvisibleForceValidator hooks) and by contract with every
downstream worker — no internal service is permitted to accept a request
that did not enter through KoreNet.API's signed channel.

In operational terms, KoreNet.API carries the active-active identity of
the platform. The production deployment runs on the `akskoreneet` AKS
cluster in the `korenetprod` resource group, with ingresses for
`api.korenet.cloud`, `hooks.korenet.cloud`, and the internal-mesh
`api.internal.korenet.cloud` hostname. The API is the first module to arm
during a KORS.GoLive ignition and the last to quiesce during a staged
deactivation — its availability is the availability of the Kore Nation.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreNet.API inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *No instruction enters the Kore Nation without a LICK signature, a KoreID persona, and a corridor-valid entitlement. This is not a convention; it is the definition of sovereignty.*

---

## 2. Sovereign Pillars

KoreNet.API carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Rail Orchestration | SWIFT · RTGS · CBDC · Bitcoin–Fiat relay |
| LICK-Signed Ingress | HMAC-SHA256 · Azure HSM RSA-4096 |
| Policy Gateway | Entitlement · jurisdiction · sanctions |
| Observability Plane | SignalR · OpenTelemetry · Prometheus |
| Evidence Broker | ISO 20022 · MT · blockchain receipts |
| Fail-Closed Core | Halts on any validation gap |

## 3. Scope & Positioning

**KoreNet.API is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Rail Orchestration, LICK-Signed Ingress, Policy Gateway, Observability Plane, Evidence Broker, Fail-Closed Core |
| Primary flow | Ingress → Authorise → Orchestrate → Dispatch → Anchor |
| Upstream dependencies (authoritative sources) | LICK, KoreID, Hummingbird, Sentinel |
| Downstream consumers (authoritative sinks) | KoreOrchestrator, KoreChain, KorePulse, KoreVault |
| Regulatory classification | ISO 20022 (CBPR+), SWIFT Customer Security Programme, NIST SP 800-52 Rev. 2 |

**KoreNet.API is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

KoreNet.API is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 KoreApiGateway (ASP.NET Core host)

**Role.** Edge listener, TLS 1.3 terminator, HSTS enforcer.

Built on ASP.NET Core 10 with Kestrel behind the AKS ingress-nginx controller. Terminates TLS 1.3 at the AKS ingress and re-opens mTLS against the service mesh inside the cluster. Strict HSTS, HTTP/3 where negotiable, max request body of 32MiB for signed evidence envelopes, connection quiescence at deployment rollover.

### 4.2 LickSignatureMiddleware

**Role.** Verifies LICK HMAC-SHA256 signature on every inbound request.

Reads `X-Kore-Signature`, `X-Kore-Timestamp`, `X-Kore-Key-Id` headers; pulls the bound key material from LICK's production signing floor; validates the canonical request string (method + path + query + body-hash + timestamp) against the HMAC. A stale timestamp window (default ±120s) fails fast; replay-cache rejects repeats.

### 4.3 InvisibleForceValidator

**Role.** Strict JSON-schema + short-lived certificate enforcement.

Validates every payload against the per-endpoint JSON schema registered in Fabric.Data; refuses payloads with unknown fields. Parses the attached 15-minute X.509 signer certificate, walks the chain to the KoreID intermediate CA, and checks OCSP freshness (≤5s). Emits a `validator.rejected` signal on any failure.

### 4.4 EntitlementResolver

**Role.** Live evaluation of persona × corridor × jurisdiction entitlement.

Queries KoreID's Entitlement Graph for the presenting identity, combines with KoreNation's per-country policy matrix, Sentinel's current enforcement state, and Hummingbird's behavioural score. Returns a signed EntitlementDecision that is stamped onto the request envelope and propagated to downstream workers.

### 4.5 RateLimitKrptGate

**Role.** Token-bucket rate limits composed with KRPT tripwires.

Enforces per-identity, per-endpoint, per-corridor and global token buckets. Each bucket is linked to a KRPT tripwire — breaching the bucket fires a Sentinel observe/enforce event and causes the request to be held until the bucket refills or the tripwire is manually cleared by the supervisor quorum.

### 4.6 CorridorRouter

**Role.** Selects the downstream worker pool based on corridor + rail.

Maps the validated instruction onto one of the named corridor pools: the `gbcc-swift` dispatcher, the `koresettlement-mx` dispatcher, the `korebridge-swap` dispatcher, the `korecard-auth` dispatcher, the `koreorchestrator-saga` dispatcher, or the `quest-command` dispatcher for operator-initiated campaigns.

### 4.7 EvidenceBroker

**Role.** Writes the ingress attestation to KorePulse and KoreChain.

Synthesises the ingress evidence record (request hash, signer identity, entitlement decision, timestamp, corridor, UETR) and publishes to KorePulse under the `korenet.api.ingress.accepted` topic and to KoreChain as part of the next Merkle batch. Evidence is written before the downstream dispatch returns.

### 4.8 SignalRHub (`/hubs/stream`)

**Role.** Server-push telemetry to authorised operator consoles.

ASP.NET Core SignalR hub carrying per-corridor live streams (transaction progress, Sentinel state transitions, KoreVault APO advancement, OmniView drift score). Clients authenticate with a short-lived JWT issued by KoreID; subscription scope is governed by the EntitlementResolver's signed decision.

### 4.9 OpenTelemetryExporter

**Role.** OTLP exporter to the central observability stack.

Every request produces an OTLP span with attributes (method, path, signer-id, corridor, rail, UETR, entitlement-decision, outcome). Spans flow to the Azure Monitor OTLP endpoint and are federated into Grafana for the operator dashboards.

### 4.10 IngressEvidenceStore (Fabric.Data)

**Role.** Durable write-ahead log of every ingress attempt.

Every request — accepted or rejected — is written to the `korenet_api_ingress_log` table in Fabric.Data with its full envelope, headers, entitlement decision, and outcome. Retention is governed by the sovereign audit schedule (minimum 10 years for ULTRA_CRITICAL corridors).

### 4.99 Operational Flow

The canonical operational flow of KoreNet.API is:

**Ingress → Authorise → Orchestrate → Dispatch → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

KoreNet.API exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Ingress envelope headers (all accepted requests)

```http
POST /v1/transfers/initiate HTTP/1.1
Host: api.korenet.cloud
Authorization: LICK HMAC-SHA256
X-Kore-Signature: 5b1f2c9d...
X-Kore-Timestamp: 2026-04-19T18:12:44Z
X-Kore-Key-Id: lick-signer-01:kv-koreconfigsa:2026-03
X-Kore-Signer-Cert: -----BEGIN CERTIFICATE-----\n...\n-----END CERTIFICATE-----
X-Kore-UETR: 4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93
X-Kore-Corridor: gbcc-swift-eu
X-Kore-Request-Id: 01HW9DQR7C1B7R5SYWFKD3V7RT
Content-Type: application/json
```

### 5.2 Canonical transfer initiation payload

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "debit": {
    "vault_pool": "KORE-KCSA-EUR500B",
    "amount": { "value": "250000.00", "currency": "EUR" }
  },
  "credit": {
    "beneficiary": {
      "name": "Allied Sovereign Treasury",
      "bic":  "ALLTGB2LXXX",
      "iban": "GB29NWBK60161331926819"
    },
    "amount": { "value": "250000.00", "currency": "EUR" }
  },
  "value_date": "2026-04-19",
  "remittance_info": "SETTLEMENT REF KESF-20260419-...",
  "regulatory_annex": { "lei": "213800ABC...", "purpose_code": "TREA" },
  "corridor": "gbcc-swift-eu",
  "priority": "HIGH_VALUE"
}
```

### 5.3 Accepted response (edge-signed)

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "status": "ACCEPTED_AT_EDGE",
  "sentinel_state": "SUBMITTED",
  "entitlement_decision": {
    "persona": "bw-maiden",
    "corridor": "gbcc-swift-eu",
    "allowed": true,
    "signed_at": "2026-04-19T18:12:44.117Z",
    "signature": "MEUCIQC...=="
  },
  "evidence_ref": {
    "korechain_epoch": 1812488,
    "korechain_leaf_hash": "a1b2c3..."
  }
}
```

### 5.4 Rejection response (fail-closed)

```json
{
  "uetr": "4dd0a0a4-5c2b-4f88-bfee-fd09be1e5b93",
  "status": "REJECTED_AT_EDGE",
  "reason_code": "SIGNATURE_INVALID",
  "reason_detail": "LICK HMAC does not match canonical request string.",
  "sentinel_signal": "korenet.api.ingress.rejected",
  "evidence_ref": { "korepulse_event": "kp-ev-01HW9DQR..." }
}
```

## 6. Security & Compliance

Security in KoreNet.API is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Forged ingress request without valid LICK signature | LickSignatureMiddleware refuses unsigned or invalidly-signed requests at the edge; replay cache on HMAC + timestamp + UETR. |
| Tampering | In-flight payload modification between client and gateway | TLS 1.3 termination + body-hash canonicalisation inside the HMAC signed string; any modification invalidates the HMAC. |
| Repudiation | Signer denies having issued an accepted instruction | Every accepted request produces a forward-chained audit record in KoreChain, binding the LICK signature to the canonical envelope hash. |
| Information Disclosure | Sensitive payload logged in clear | Structured logging redacts PII, PANs, signer keys and amounts above the sovereign threshold; debug-level logs disabled in production. |
| Denial of Service | Ingress saturation from a misbehaving caller | Token-bucket rate limits per identity and per corridor; KRPT tripwire opens on sustained breach; automatic back-pressure to the ingress-nginx controller. |
| Elevation of Privilege | Entitlement bypass via stale token | Short-lived (15-minute) signer certificates; OCSP refresh ≤5s; entitlement decision re-evaluated on every request, not cached beyond the shortest input TTL. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 (RFC 2104) for ingress signatures
- TLS 1.3 with ECDHE-ECDSA-AES128-GCM-SHA256 preferred cipher
- X.509 signer certificates issued by KoreID PKI, 15-minute validity
- OCSP stapling with ≤5s cache refresh
- Forward-chained SHA-256 audit stream to KoreChain

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 20022 (CBPR+) | pacs.008 / pacs.009 / pacs.002 ingress format |
| SWIFT Customer Security Programme | CSP controls at the ingress |
| NIST SP 800-52 Rev. 2 | TLS configuration guidance |
| FIPS 140-3 Level 3 | LICK HSM-backed key material |
| GDPR / POPIA | PII redaction and residency controls at ingress |

### 6.4 Fail-Closed Posture

KoreNet.API is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

KoreNet.API is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Edge availability | 99.99% per quarter | per AKS region |
| p95 ingress latency (accepted) | ≤ 180ms | cold-path, edge-to-accept |
| p99 ingress latency (accepted) | ≤ 450ms | cold-path, edge-to-accept |
| Accepted throughput | ≥ 18,000 req/s sustained | per region |
| Signature verification error rate | ≤ 0.1% | rolling 5-min |
| Time to revocation propagation | ≤ 5s | edge-to-reject |

### 7.2 Runbook Triggers

- **p95 latency breach.** Drain to second region via Traffic Manager, scale out Kestrel pool, capture OTLP span sample, open KorePulse incident P2, engage KoreDoctor remediation playbook `api-latency-drain`.
- **Signature verification error rate breach.** Halt affected corridor, run LICK key-material attestation check, review OCSP responder health, engage LICK floor supervisor, open Sentinel CRIT-2.
- **Revocation gap.** Force OCSP cache refresh, verify EntitlementResolver live path, revoke affected cert class, escalate KoreID supervisor.
- **Ingress saturation (KRPT).** Tighten per-identity rate buckets, drain malicious source IP ranges, open KorePulse P2, assemble OmniView evidence for sanctions review.

### 7.3 Observability Surface

- Prometheus scrape on `/metrics` every 15s (req_rate, lick_verify_ms, ocsp_refresh_ms, entitlement_eval_ms).
- OTLP spans exported to Azure Monitor, federated in Grafana.
- SignalR stream `korenet.api.ingress.*` for live operator view.
- Synthetic probes every 30s from 5 geographic points.
- Alertmanager routes by severity → KorePulse / QU.E.S.T. console.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Ingress attestation | KoreChain stream `korenet-api.ingress-log` |
| Rejection record | KorePulse signal + Sentinel evidence pack |
| Revocation propagation | KoreID revocation ledger + KoreChain |
| SLO breach incident | Signed incident pack to KoreChain |
| Daily operational attestation | Signed daily ingress summary |

## 8. Deployment Footprint

The production footprint of KoreNet.API is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` (primary) + `akskoreneet-dr` (DR) |
| Namespace | korenet-api-prod |
| Runtime | ASP.NET Core 10 on .NET 10 |
| Container image | kmsacr.azurecr.io/korenet-api:v1.0.0-g9b019ce85629 |
| Replica topology | 16–64 (HPA on CPU + request-rate) |
| Resource footprint (per replica) | 1 vCPU / 1Gi per replica; burst to 4 vCPU / 4Gi |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

KoreNet.API holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| LICK | Signature verification (HMAC floor) on every request |
| KoreID | Entitlement decision + short-lived signer certs + OCSP |
| Hummingbird | Behavioural score on every request |
| Sentinel | Current enforcement state per corridor |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreOrchestrator | Dispatched composed plans |
| KoreChain | Ingress evidence leaves every 250ms |
| KorePulse | Golden signals + SignalR operator stream |
| KoreVault | Capacity reservation requests |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreNet.API. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Rail Orchestration | A standing sovereign commitment of KoreNet.API — swift · rtgs · cbdc · bitcoin–fiat relay. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| LICK-Signed Ingress | A standing sovereign commitment of KoreNet.API — hmac-sha256 · azure hsm rsa-4096. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Policy Gateway | A standing sovereign commitment of KoreNet.API — entitlement · jurisdiction · sanctions. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Observability Plane | A standing sovereign commitment of KoreNet.API — signalr · opentelemetry · prometheus. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Broker | A standing sovereign commitment of KoreNet.API — iso 20022 · mt · blockchain receipts. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Closed Core | A standing sovereign commitment of KoreNet.API — halts on any validation gap. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Ingress | A declared step in the canonical operational flow of KoreNet.API. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Authorise | A declared step in the canonical operational flow of KoreNet.API. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Orchestrate | A declared step in the canonical operational flow of KoreNet.API. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Dispatch | A declared step in the canonical operational flow of KoreNet.API. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of KoreNet.API. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreNet.API. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to KoreID | A versioned, signed, policy-bound interface with KoreID. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreVault | A versioned, signed, policy-bound interface with KoreVault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to KoreOrchestrator | A versioned, signed, policy-bound interface with KoreOrchestrator. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to Sentinel | A versioned, signed, policy-bound interface with Sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by KoreNet.API falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreNet.API is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

KoreNet.API is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

KoreNet.API operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreNet.API produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'korenet-api' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by KoreNet.API in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Forged ingress request without valid LICK signature

**Adversary intent.** An actor attempts the following against KoreNet.API: forged ingress request without valid lick signature. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** LickSignatureMiddleware refuses unsigned or invalidly-signed requests at the edge; replay cache on HMAC + timestamp + UETR.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenet-api.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: In-flight payload modification between client and gateway

**Adversary intent.** An actor attempts the following against KoreNet.API: in-flight payload modification between client and gateway. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** TLS 1.3 termination + body-hash canonicalisation inside the HMAC signed string; any modification invalidates the HMAC.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenet-api.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Signer denies having issued an accepted instruction

**Adversary intent.** An actor attempts the following against KoreNet.API: signer denies having issued an accepted instruction. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every accepted request produces a forward-chained audit record in KoreChain, binding the LICK signature to the canonical envelope hash.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.korenet-api.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreNet.API from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreNet.API. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreNet.API over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Ingress.**

KoreNet.API performs the `ingress` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Authorise.**

KoreNet.API performs the `authorise` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Orchestrate.**

KoreNet.API performs the `orchestrate` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Dispatch.**

KoreNet.API performs the `dispatch` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

KoreNet.API performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for KoreNet.API are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-API-01 | Malicious client replay of a valid signed request | High | Replay cache on HMAC+timestamp+UETR; residual Low. |
| RR-API-02 | OCSP responder outage causing stale revocation | Medium | Three distributed responders + stapled OCSP; residual Low. |
| RR-API-03 | Entitlement-resolver cache poisoning | High | Signed decisions + short TTL + persona binding; residual Low. |
| RR-API-04 | Ingress saturation from misbehaving caller | High | Token-bucket + KRPT + KoreDoctor remediation; residual Low. |
| RR-API-05 | Accidental PII leak to logs | Medium | Redaction pipeline + debug-level disabled in prod; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Throughput | 10⁴ tx/s | sustained edge ingress |
| Finality SLO | < 30 s | wire-grade confirmation |
| Availability | 99.99 % | active-active AKS |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 20022 CBPR+: pacs.008.001.10, pacs.002.001.10
- SWIFT Customer Security Programme (CSP) CSCF 2025
- NIST SP 800-52 Rev. 2 — Guidelines for TLS
- RFC 2104 — HMAC: Keyed-Hashing for Message Authentication
- IETF RFC 6960 — X.509 Online Certificate Status Protocol
- FIPS 140-3 Level 3 — Security Requirements for Cryptographic Modules
- KoreNet internal: `KoreNet.API/Program.cs`, `Middleware/LickSignatureMiddleware.cs`, `Middleware/InvisibleForceValidator.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-001.*
