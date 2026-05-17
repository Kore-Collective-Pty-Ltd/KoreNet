# DeadManSwitch — Sovereign safety termination — unattended quiescence and forced freeze

**Publication.** KN-WP-033 · Core Platform · Safety Control
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

DeadManSwitch is the sovereign safety-termination plane of the Kore
Nation. It exists to enforce the principle that *nothing material in the
platform survives unattended*: critical operator-owned surfaces (a
KORS.GoLive arming seat, a Sovereign Operator Kore Society Sovereign DAO
Cooperative quorum session, an active PayLockX forced-credit ceremony,
an inflight Genesis activation, a regulator handover session) must
receive periodic operator attestations within a registered heartbeat
window, and on breach the module must tier the affected surface through
Warn → Throttle → Freeze → Seize postures without human intervention.
The module is implemented in
`DeadManSwitch.Module/Services/DeadManSwitchService.cs` and driven by
`DeadManSwitchMonitorWorker`.

Doctrinally the module defaults to the freeze state on signal loss,
hardware failure, clock skew beyond tolerance, or any missing heartbeat
that cannot be attributed to a known quiescence event. Re-arming a
surface that has been tiered requires a two-of-three sovereign operator
quorum signing a fresh arming envelope with a time-bound authorisation,
Sentinel clearance, and a LICK-signed state-change envelope. The module
never auto-recovers a frozen surface from its own authority; it is
strictly a termination authority, not a reinstatement authority.

DeadManSwitch is paired with KoreVault (to block extractions from
frozen surfaces), Sentinel (to raise `CRIT-1` posture on Seize
transitions), KoreChain (to anchor every tier transition for audit
replay), and Quest (to fire rehearsal drills against every registered
surface on a rolling cadence). Its availability requirement is near-
absolute: the module itself runs active-active across AKS nodes, with a
cross-region DR sibling that takes over within the heartbeat envelope
if the primary is itself observed to be silent.

This white paper defines, in sovereign institutional terms, the constitutional role of DeadManSwitch inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *DeadManSwitch operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

DeadManSwitch carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Heartbeat Window | Operator-defined quiescence threshold |
| Tiered Quiescence | Warn · Throttle · Freeze · Seize |
| Quorum Override | Two-key quorum required to re-arm |
| Evidence Trail | Every tick and trigger anchored |
| Withdrawal Guard | Blocks extraction during Freeze |
| Fail-Dark Posture | Defaults to Freeze on signal loss |

## 3. Scope & Positioning

**DeadManSwitch is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Heartbeat Window, Tiered Quiescence, Quorum Override, Evidence Trail, Withdrawal Guard, Fail-Dark Posture |
| Primary flow | Register → Heartbeat → Tier → Trigger → Anchor |
| Upstream dependencies (authoritative sources) | KoreID, LICK, Sentinel, KoreNet.API, QU.E.S.T. |
| Downstream consumers (authoritative sinks) | KoreVault, Sentinel, KoreChain, KoreAudit, OmniView |
| Regulatory classification | ISO 22301, NIST SP 800-34, SOC 2 Type II |

**DeadManSwitch is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

## 4. Architectural Foundations

DeadManSwitch is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 DeadManSwitchService

**Role.** Surface registration and heartbeat acceptance.

Registers critical operator-owned surfaces with their heartbeat envelope, tier thresholds and re-arm quorum. Accepts and validates every heartbeat tick; a tick that fails validation is treated as a missed heartbeat.

### 4.2 DeadManSwitchMonitorWorker

**Role.** Quiescence tier driver.

Background worker that evaluates every registered surface against its heartbeat envelope and advances the tier — Warn → Throttle → Freeze → Seize — according to policy. Every transition emits a `deadman.transition` KorePulse signal.

### 4.3 DeadManSwitchWithdrawalService

**Role.** Extraction guard during Freeze / Seize.

Blocks any KoreVault withdrawal originating from a frozen or seized surface, regardless of operator entitlement. Integrates with KoreVault's InvisibleForceValidator; the bypass path does not exist.

### 4.4 DeadManSwitchController

**Role.** Operator console surface.

Exposes heartbeat, arming, re-arming and status endpoints over KoreNet.API behind KoreID entitlements. Every administrative call is LICK-signed and anchored; there is no silent administrative path.

### 4.5 HeartbeatValidator

**Role.** Envelope-bound tick validation.

Validates a heartbeat against the registered envelope: operator identity, signer certificate, clock skew, sequence and LICK signature. Ticks outside envelope are rejected and counted as missed.

### 4.6 TierTransitionLog

**Role.** KoreChain-anchored transition evidence.

Persists every tier transition — with cause (missed heartbeat, operator signal loss, policy escalation, explicit trigger), before/after tier, evidence hash — and batches the log for KoreChain anchoring inside the sovereign finality window.

### 4.7 QuorumReArmService

**Role.** Two-of-three operator re-arm surface.

The sole lawful path to move a surface out of Freeze or Seize. Requires a fresh, time-bound, Sentinel-cleared, LICK-quorum-signed envelope. No auto-recovery exists.

### 4.8 DrIdentityMirror

**Role.** Cross-region fail-dark sibling.

A DR peer of the module runs in the secondary region; on heartbeat loss from the primary it takes over tier evaluation so that a DeadManSwitch outage cannot silently release a frozen surface.

### 4.9 SentinelEscalator

**Role.** Sentinel posture integration.

Raises Sentinel postures in step with tier transitions — Warn → `TIER_1_TECH_NUDGE`, Throttle → `TIER_2_OPERATIONAL_REVIEW`, Freeze → `CRIT-1` freeze, Seize → `CRIT-2` lock-down. Every posture is anchored.

### 4.99 Operational Flow

The canonical operational flow of DeadManSwitch is:

**Register → Heartbeat → Tier → Trigger → Anchor**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

## 5. Public Interfaces & Data Contracts

DeadManSwitch exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Heartbeat tick (JSON)

```json
POST /v1/deadman/heartbeat
Authorization: Bearer <koreid-token>
x-lick-signature: <hmac-sha256>

{
  "surface_id": "kors_golive_primary_seat",
  "operator_koreid": "kid:op_za_1",
  "sequence": 48123,
  "emitted_at": "2026-04-19T09:12:00.412Z",
  "signer_certificate_thumbprint": "0x4a19...c2"
}
```

### 5.2 Tier transition (KorePulse)

```yaml
event: deadman.transition
emitted_at: 2026-04-19T09:14:30Z
surface_id: kors_golive_primary_seat
from_tier: WARN
to_tier: THROTTLE
cause: missed_heartbeats_consecutive
missed_count: 2
sentinel_posture: TIER_2_OPERATIONAL_REVIEW
anchor_id: kcn_0xb9a1...8f
```

### 5.3 Re-arm (quorum envelope)

```json
POST /v1/deadman/rearm
Authorization: Bearer <koreid-governance-token>

{
  "surface_id": "kors_golive_primary_seat",
  "target_tier": "ARMED",
  "quorum_signers": ["kid:op_za_1", "kid:op_za_2", "kid:gov_primary"],
  "sentinel_clearance_id": "sen_01HQY7D5...",
  "time_bound_expires_at": "2026-04-19T10:14:30Z"
}
```

## 6. Security & Compliance

Security in DeadManSwitch is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Denial of Service | Heartbeat channel flooding to mask a genuine miss | Channel is per-identity rate-limited and signature-validated; unsigned or out-of-envelope ticks count as misses. |
| Spoofing | Forged heartbeat from a compromised identity | HeartbeatValidator requires LICK envelope with fresh signer certificate + sequence; replayed ticks are discarded. |
| Tampering | Registered envelope mutation without governance | Envelope changes require the same quorum that arms the surface; the register is KoreChain-anchored. |
| Elevation of Privilege | Re-arm without fresh quorum | QuorumReArmService requires a fresh, time-bound, Sentinel-cleared LICK-quorum envelope; no cached authorisation accepted. |
| Denial of Service | Monitor outage to delay tier transitions | Active-active + DR sibling with independent heartbeat envelope + KorePulse self-monitor; monitor silence itself triggers tier posture. |
| Information Disclosure | Surface-state leakage through status endpoint | Status is entitlement-gated; counterparties outside the governance quorum see only coarse-grained posture. |
| Elevation of Privilege | Withdrawal path bypassing withdrawal guard | Architectural — DeadManSwitchWithdrawalService is invoked by InvisibleForceValidator on every KoreVault extract; no alternate path exists. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK envelopes on every heartbeat, tier transition and re-arm
- X.509 signer certificates from KoreID PKI with short validity
- SHA-256 hash chain on the tier-transition log
- BLS threshold signatures on re-arm envelopes

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| ISO 22301 | Business continuity management |
| NIST SP 800-34 | Contingency planning |
| SOC 2 Type II | Availability and security controls |
| ISO 27001 | Information security management system |

### 6.4 Fail-Closed Posture

DeadManSwitch is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

## 7. Operations & Observability

DeadManSwitch is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Heartbeat acceptance p99 | ≤ 50 ms | per tick |
| Tier transition | ≤ 5 s | post-threshold breach |
| Re-arm path | ≤ 60 s | quorum-to-arm confirm |
| DR failover | ≤ one heartbeat envelope | primary silence |
| Availability | ≥ 99.99% | rolling 30-day |

### 7.2 Runbook Triggers

- **Missed heartbeat.** Advance to next tier per registered envelope; emit `deadman.transition`; alert operator and Sentinel.
- **Extraction attempt from frozen surface.** WithdrawalService blocks; log as audit-material; escalate Sentinel CRIT-1.
- **Primary monitor silence.** DR sibling takes over evaluation within envelope; governance-quorum investigation pack composed.
- **Re-arm request.** Validate quorum + Sentinel clearance + time-bound envelope; refuse without; anchor refusal.
- **Clock-skew alarm.** Sync against sovereign time source; ticks outside envelope counted as misses; escalate if sustained.

### 7.3 Observability Surface

- KorePulse signals: `deadman.tick.received`, `deadman.tick.missed`, `deadman.transition`, `deadman.rearm.completed`.
- Metrics: `heartbeat_latency_ms`, `tier_transition_count`, `rearm_latency_seconds`, `dr_failover_events`.
- Per-tick LICK envelope summary; per-transition cause and evidence in structured logs.
- Traces: tick → validate → tier-evaluate → emit.
- Dashboards: Surface Posture, Tier Transitions, Re-arm Trail.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Per-tick LICK envelope | Persisted with sequence and cert thumbprint |
| Per-transition signed record | KoreChain anchored |
| Per-re-arm quorum envelope | Sentinel clearance id + time-bound expiry |
| DR-failover operational log | Cross-region replication attested |

## 8. Deployment Footprint

The production footprint of DeadManSwitch is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — deadmanswitch namespace (+ DR in secondary region) |
| Namespace | deadmanswitch-prod |
| Runtime | .NET 10 (`DeadManSwitch.Module.csproj`) + background worker |
| Container image | kmsacr.azurecr.io/deadmanswitch:v1.0.0-g05a5e6865123 |
| Replica topology | 4 primary + 4 DR + 2 tier-monitor + 2 console |
| Resource footprint (per replica) | 2 vCPU / 4Gi per replica; cross-region active-active |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

## 9. Integration Points

DeadManSwitch holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Operator identity on every heartbeat |
| LICK | LICK envelope on ticks and re-arm |
| Sentinel | Clearance on every re-arm |
| KoreNet.API | Operator console surface |
| QU.E.S.T. | Rehearsal drill dispatch |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreVault | Extraction guard under Freeze / Seize |
| Sentinel | Tier-to-posture escalation |
| KoreChain | Transition-log anchor |
| KoreAudit | Per-transition evidence |
| OmniView | Surface-posture publication |

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of DeadManSwitch. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Heartbeat Window | A standing sovereign commitment of DeadManSwitch — operator-defined quiescence threshold. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Tiered Quiescence | A standing sovereign commitment of DeadManSwitch — warn · throttle · freeze · seize. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Quorum Override | A standing sovereign commitment of DeadManSwitch — two-key quorum required to re-arm. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Evidence Trail | A standing sovereign commitment of DeadManSwitch — every tick and trigger anchored. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Withdrawal Guard | A standing sovereign commitment of DeadManSwitch — blocks extraction during freeze. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Fail-Dark Posture | A standing sovereign commitment of DeadManSwitch — defaults to freeze on signal loss. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Register | A declared step in the canonical operational flow of DeadManSwitch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Heartbeat | A declared step in the canonical operational flow of DeadManSwitch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Tier | A declared step in the canonical operational flow of DeadManSwitch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Trigger | A declared step in the canonical operational flow of DeadManSwitch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Anchor | A declared step in the canonical operational flow of DeadManSwitch. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within DeadManSwitch. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korenet-api | A versioned, signed, policy-bound interface with korenet-api. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korevault | A versioned, signed, policy-bound interface with korevault. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

## 9b. Data & Persistence

Data held by DeadManSwitch falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in DeadManSwitch is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

## 9c. Governance & Change Control

DeadManSwitch is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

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

DeadManSwitch operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by DeadManSwitch produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'deadmanswitch' — originating module identifier |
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

The following scenarios walk through concrete adversarial conditions faced by DeadManSwitch in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Denial of Service: Heartbeat channel flooding to mask a genuine miss

**Adversary intent.** An actor attempts the following against DeadManSwitch: heartbeat channel flooding to mask a genuine miss. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Channel is per-identity rate-limited and signature-validated; unsigned or out-of-envelope ticks count as misses.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.deadmanswitch.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Spoofing: Forged heartbeat from a compromised identity

**Adversary intent.** An actor attempts the following against DeadManSwitch: forged heartbeat from a compromised identity. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** HeartbeatValidator requires LICK envelope with fresh signer certificate + sequence; replayed ticks are discarded.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.deadmanswitch.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Tampering: Registered envelope mutation without governance

**Adversary intent.** An actor attempts the following against DeadManSwitch: registered envelope mutation without governance. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Envelope changes require the same quorum that arms the surface; the register is KoreChain-anchored.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.deadmanswitch.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing DeadManSwitch from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in DeadManSwitch. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to DeadManSwitch over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Register.**

DeadManSwitch performs the `register` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Heartbeat.**

DeadManSwitch performs the `heartbeat` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Tier.**

DeadManSwitch performs the `tier` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Trigger.**

DeadManSwitch performs the `trigger` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Anchor.**

DeadManSwitch performs the `anchor` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

## 10. Risk Register

Inherent and residual risk ratings for DeadManSwitch are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-DMS-01 | Silent re-arm without quorum | Catastrophic | QuorumReArmService required; residual Low. |
| RR-DMS-02 | Extraction from frozen surface | Catastrophic | WithdrawalService architectural guard; residual Low. |
| RR-DMS-03 | Primary-monitor silence | High | DR sibling + self-monitor + heartbeat escalation; residual Low. |
| RR-DMS-04 | Spoofed heartbeat acceptance | High | HeartbeatValidator envelope + sequence + LICK; residual Low. |
| RR-DMS-05 | Clock-skew manipulation | Medium | Sovereign time source + skew envelope; residual Low. |

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Heartbeat cadence | ≤ 60 s | default operator tick |
| Tier transition | ≤ 5 s | from threshold breach |
| Re-arm quorum | ≥ 2 of 3 | sovereign operators |

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- ISO 22301 — Business continuity management
- NIST SP 800-34 — Contingency planning
- SOC 2 Type II — Availability controls
- ISO 27001 — Information security management
- IETF RFC 2104 — HMAC
- KoreNet internal: `DeadManSwitch.Module/Services/DeadManSwitchService.cs`, `DeadManSwitchWithdrawalService.cs`, `Workers/DeadManSwitchMonitorWorker.cs`, `Controllers/DeadManSwitchController.cs`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-033.*
