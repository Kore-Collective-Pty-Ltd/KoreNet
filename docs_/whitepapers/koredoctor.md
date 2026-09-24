# KoreDoctor — Sovereign Kubernetes diagnostic and self-healing agent for the KoreNet AKS estate with dry-run discipline and quorum-gated mutations

**Publication.** KN-WP-069 · Core Platform · Cluster Health
**Publisher.** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework.** Sovereign institutional white paper — Kore Nation
**Status.** Production · continuously operated on AKS cluster `akskoreneet`.

## 1. Abstract

KoreDoctor is the sovereign Kubernetes diagnostic and self-healing agent of the Kore Nation. It is the Go-native operator that continuously scans the KoreNet estate on AKS cluster `akskoreneet`, correlates pending, crashing and image-pull incidents across the `kore-api`, `kore-fabric` and supporting namespaces, and proposes — but never silently executes — the corrective action. The module is operated under a discipline that distinguishes sharply between diagnosis and mutation: diagnosis is always permitted; mutation is always quorum-gated.

The default invocation of KoreDoctor is dry-run. Every incident surfaced by the diagnosis engine is accompanied by a plan — the exact set of Kubernetes operations that would heal the incident — and the plan is emitted as a KorePulse signal, an OmniView badge and a QU.E.S.T. operator card. A plan does not apply until the operator supplies `--apply` and, for production namespaces, `--force-prod` together with a sovereign-operator confirmation string. Apply in production is a quorum act.

Every apply emits a LICK-signed evidence envelope that carries the incident reference, the plan hash, the operator KoreID signature, the confirmation string and the post-apply health posture. The envelope is anchored on KoreChain inside the finality window and the post-apply health is validated against a KorePulse cohort before the apply is marked clean. An apply that does not restore health escalates to Sentinel and the quorum is notified inside the incident-response window.

Under sovereign doctrine KoreDoctor refuses to act outside its declared namespace scope, refuses to act without the health-evidence envelope, refuses to cascade mutations across namespaces without an explicit quorum authorisation, and refuses to operate in degraded mode against a cluster whose control-plane attestation is stale. A sovereign healer is sovereign only while its authority is continuously, cryptographically attested.

This white paper defines, in sovereign institutional terms, the constitutional role of KoreDoctor inside the Kore Nation ecosystem; it is not a marketing document and it is not a generated briefing. Every architectural component, interface, cryptographic primitive, regulatory anchor, and operational commitment described below is drawn from the production codebase and from the sovereign operating doctrine of the platform.


---

> *KoreDoctor operates under the sovereign doctrine of the Kore Nation: fail-closed, evidenced, policy-bound, quorum-governed.*

---

## 2. Sovereign Pillars

KoreDoctor carries the weight of the platform along the following doctrinal pillars. Each pillar is a standing commitment — never an aspiration — with enforcement attested across KoreChain, Sentinel and OmniView.

| Pillar | Doctrine |
|---|---|
| Dry-Run First | Every diagnosis yields a plan; mutations require explicit quorum opt-in |
| Incident Correlation | Pending, crashing and image-pull pods correlated against fabric events |
| Production Guard | The --force-prod flag is required to touch production namespaces |
| KorePulse Emission | Every scan emits a KorePulse signal for OmniView and QU.E.S.T. |
| Sentinel Escalation | Severity-tiered auto-escalation to the sovereign operator console |
| Sovereign Evidence | Every `apply` is LICK-signed and KoreChain-anchored before it runs |
| Namespace-Scoped Authority | KoreDoctor refuses to act outside declared namespaces |

## 3. Scope & Positioning

**KoreDoctor is** the canonical implementation of the named role inside the Kore Nation ecosystem. It is operated by the sovereign operator quorum of the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Nation. The table below names what this module explicitly owns, and what it explicitly defers to other sovereign modules.

| Dimension | Statement |
|---|---|
| Owned surface | Dry-Run First, Incident Correlation, Production Guard, KorePulse Emission, Sentinel Escalation, Sovereign Evidence, Namespace-Scoped Authority |
| Primary flow | Scan → Diagnose → Plan → Quorum → Heal |
| Upstream dependencies (authoritative sources) | KoreID, LICK, KoreVault, Sentinel, KORS.GoLive |
| Downstream consumers (authoritative sinks) | KoreChain, KorePulse, OmniView, KoreOrchestrator, RegulatoryGateway |
| Regulatory classification | CIS Kubernetes Benchmark v1.9, NIST SP 800-190, ISO 27001 Annex A.12 / A.14 |

**KoreDoctor is not** any of the following:

- It is not a replacement for the sovereign operator quorum. Every cryptographic decision it reaches must ultimately be traceable to a LICK-signed policy binding issued by the quorum.
- It is not a marketing surface. It does not author its own public posture; that is the sovereign prerogative of Kore Nation.
- It is not a generalised utility. Its surface is narrowly defined; capability outside that surface is either deferred to an adjacent Kore Nation module or declined.

<div class="page-break"></div>

## 4. Architectural Foundations

KoreDoctor is composed of the named subsystems below. Each is a real, production-deployed component drawn from the source tree. Every component is observed by KorePulse, attested by LICK, and anchored on KoreChain; each one has an explicit retention, failure-mode and escalation path.

### 4.1 DiagnosisEngine

**Role.** Authoritative incident correlator.

Go package `internal/diagnosis` — correlates pending, crashing and image-pull pods across declared namespaces and produces incident records. Invoked by the `scan` cobra command in `cmd/koredoctor/main.go`.

### 4.2 CobraCLI

**Role.** Operator interaction surface.

The `cmd/koredoctor/main.go` cobra CLI exposes `scan`, `plan`, `apply`, `incident`, `replay` commands with strict flags for `--apply`, `--force-prod`, `--confirm`, `--namespaces`, `--include-system`.

### 4.3 NamespaceResolver

**Role.** Namespace-scope resolver.

Resolves the target namespace set by combining default namespaces (`kore-api`, `kore-fabric`, `kube-system`), explicit `--namespaces`, and include/exclude filters; refuses to enumerate beyond declared scope.

### 4.4 PlanComposer

**Role.** Remediation-plan composer.

Consumes a scan report and produces a sequence of corrective Kubernetes operations; composes the plan hash (SHA-256 over canonical JSON).

### 4.5 QuorumGate

**Role.** Production-mutation quorum gate.

Enforces `--force-prod` and `--confirm` flags and validates the quorum envelope before the applier runs; unauthorised apply attempts fail closed.

### 4.6 Applier

**Role.** Kubernetes mutation executor.

Executes the planned operations using a scoped Kubernetes client (controller-runtime); emits pre-op and post-op health snapshots.

### 4.7 HealthValidator

**Role.** Post-apply health validator.

Runs a KorePulse-cohort validation after apply; a failing post-apply state triggers Sentinel escalation and a quorum rollback path.

### 4.8 EvidenceWriter

**Role.** Evidence emitter.

Writes scan, plan, apply and health receipts to the configured evidence path; LICK-signs the apply envelope; submits for KoreChain anchoring.

### 4.9 IncidentEvidenceIndex

**Role.** Incident-evidence index.

UETR-adjacent index keyed by `incident_id` and `plan_hash`; serves `incident replay` command and OmniView.

### 4.10 KorePulseEmitter

**Role.** KorePulse signal surface.

Emits `doctor.*` signals for every lifecycle transition; OmniView and QU.E.S.T. consume for live operator cards.

### 4.99 Operational Flow

The canonical operational flow of KoreDoctor is:

**Scan → Diagnose → Plan → Quorum → Heal**.

Every transition on this flow is individually evidenced, with inputs signed by the upstream surface, outputs signed by this module, and the resulting envelope anchored on KoreChain within the declared cadence. At no point is a transition allowed to proceed on unsigned, unverified, or policy-silent input.

<div class="page-break"></div>

## 5. Public Interfaces & Data Contracts

KoreDoctor exposes the following representative contracts. These are illustrative of the production interfaces; shapes that cross the trust boundary are schema-validated, LICK-signed where the caller is a service identity, and KoreID-entitled where the caller is a persona.

### 5.1 Run a sovereign scan (CLI)

```bash
# Scan — diagnose but do not mutate.
koredoctor scan \
    --namespaces kore-api,kore-fabric \
    --include-system=false \
    --emit-korepulse \
    --report /var/evidence/koredoctor/scan-2026-04-19.json

# Plan — compose a remediation plan from the most recent scan.
koredoctor plan \
    --scan-report /var/evidence/koredoctor/scan-2026-04-19.json \
    --plan-out /var/evidence/koredoctor/plan-2026-04-19.json

# Apply — requires --force-prod + confirmation for production namespaces.
koredoctor apply \
    --plan /var/evidence/koredoctor/plan-2026-04-19.json \
    --force-prod \
    --confirm "I AM OPERATOR kid:ops_chair" \
    --quorum-envelope /var/evidence/koredoctor/quorum-2026-04-19.json \
    --anchor-on-chain
```

### 5.2 Apply envelope (JSON)

```json
POST /v1/koredoctor/apply
Authorization: Bearer <koreid-operator-token>

{
  "plan_hash": "0x5e3a4c1b9d2f7a6c8e0d1b3f5a7c9e1b3d5f7a9c0e1b3d5f7a9c0e1b3d5f7a9c",
  "target_namespaces": ["kore-api", "kore-fabric"],
  "operator_kid": "kid:ops_chair",
  "confirmation": "I AM OPERATOR kid:ops_chair",
  "quorum_signers": [
    "kid:ops_chair",
    "kid:platform_chair",
    "kid:security_chair"
  ],
  "anchor_on_chain": true
}
```

### 5.3 Incident-evidence replay (CLI)

```bash
koredoctor incident replay \
    --incident-id inc-2026-04-19-kore-api-003 \
    --include-plan \
    --include-apply \
    --include-anchor \
    --report /var/evidence/koredoctor/incident-replay.json
```

<div class="page-break"></div>

## 6. Security & Compliance

Security in KoreDoctor is treated as a sovereign posture. The threat model is published; the cryptographic primitives are named; the regulatory anchors are enumerated. Every mitigation below is production-deployed, not theoretical.

### 6.1 Threat Model (STRIDE-adjacent)

| Category | Scenario | Mitigation |
|---|---|---|
| Spoofing | Fabricated operator identity on an `apply` | Operator identity bound to a KoreID certificate; `--force-prod` requires the confirmation string anchored to the operator's persona. |
| Tampering | Altered plan between diagnosis and apply | Plan hash sealed at diagnosis; apply verifies the hash; mismatch fails closed and emits `doctor.plan.tamper`. |
| Repudiation | Operator denies an apply | Every apply produces a LICK-signed envelope anchored on KoreChain; the operator's confirmation string and KoreID signature are part of the envelope. |
| Information Disclosure | Leak of cluster-state data through scan output | Scan output lens-scoped to operator entitlement; secrets never exposed; telemetry redacts secret references. |
| Denial of Service | Flood of scan requests | Per-operator envelope + HPA on scanner; excess scan requests refused with a signed refusal envelope. |
| Elevation of Privilege | Attempt to mutate a non-declared namespace | Namespace scope baked into RBAC + runtime check; mutations outside scope fail closed and emit `doctor.scope.breach`. |

### 6.2 Cryptographic Primitives

- HMAC-SHA256 LICK seal on every apply envelope
- SHA-256 hash of scan output and plan, anchored on KoreChain
- KoreID-bound operator signature on every apply, plus confirmation string
- TLS 1.3 with mutual authentication on every Kubernetes API client channel

### 6.3 Regulatory Framework

| Framework / Standard | Applicability |
|---|---|
| CIS Kubernetes Benchmark v1.9 | Cluster-hardening posture |
| NIST SP 800-190 | Application container security |
| ISO 27001 Annex A.12 / A.14 | Operations and secure development |
| SOC 2 Type II | Change-control integrity |
| CNCF Cluster Hardening Guidance 2024 | Production posture |

### 6.4 Fail-Closed Posture

KoreDoctor is required, by sovereign policy, to fail closed on any validation gap. This means: in the presence of any unresolved policy-silence, signature anomaly, entitlement uncertainty, jurisdictional ambiguity, or downstream-integrity drift, the module must refuse to proceed, emit a KorePulse signal, escalate through Sentinel, and preserve an evidence envelope for forensic review. There is no graceful degradation path that trades off sovereign integrity for availability.

<div class="page-break"></div>

## 7. Operations & Observability

KoreDoctor is continuously operated on AKS cluster `akskoreneet` in resource group `korenetprod` with an active-active topology across at least two sovereign regions. Every service-level objective below is monitored against Prometheus and Grafana dashboards, with alert routing to KorePulse and operator escalation via the QU.E.S.T. command console.

### 7.1 Service Level Objectives

| Metric | Target | Scope |
|---|---|---|
| Scan coverage | 100% | declared namespaces fully enumerated |
| Unauthorised production mutation | 0 | no prod apply without --force-prod + quorum |
| Incident MTTR (apply mode) | ≤ 5 minutes | detect → healthy |
| False-positive rate | ≤ 1% | vs operator review |
| Evidence-anchor completeness | 100% | every apply anchored |

### 7.2 Runbook Triggers

- **Crashing pod correlation.** Scan detects a CrashLoopBackOff across a deployment; plan proposes image-revert or config-rollback; apply requires `--force-prod` and confirmation; post-apply health validated against KorePulse cohort.
- **Image-pull storm.** Pull failures cluster on a registry; plan proposes registry fail-over to mirror; apply gated by quorum on production; registry-owner notified.
- **Pending-pod queue.** Pods pending on scheduling constraints; plan proposes node-pool scale or taint clearance; apply gated by environment.
- **Evidence-anchor failure.** Apply succeeded but anchor failed inside the finality window; apply demoted to `UNATTESTED`; Sentinel escalates; quorum re-anchors or rolls back.

### 7.3 Observability Surface

- KorePulse signals: `doctor.scanned`, `doctor.diagnosed`, `doctor.planned`, `doctor.quorum_pending`, `doctor.applied`, `doctor.cleared`, `doctor.plan.tamper`, `doctor.scope.breach`.
- Metrics: `scan_coverage_pct`, `unauthorised_mutation_count`, `mttr_seconds`, `false_positive_pct`, `anchor_completeness_pct`.
- Traces: scan → diagnose → plan → quorum → apply → health-validate → anchor.
- Dashboards: Cluster Health, Incident Funnel, Apply Authority Map, Namespace-Scope Conformance.
- Per-incident correlation id in zap structured logs across all stages.

### 7.4 Evidence Artefacts

| Artefact | Anchoring |
|---|---|
| Scan-output record | Hash-anchored scan evidence |
| Plan envelope | Plan hash + corrective ops |
| Apply envelope | LICK-signed apply record |
| Health-validation receipt | Post-apply cohort validation |
| Anchor receipt | KoreChain anchor block for the apply |

<div class="page-break"></div>

## 8. Deployment Footprint

The production footprint of KoreDoctor is specified below. This is the operational target on AKS; DR and development footprints follow the same definition with reduced scale and scope.

| Dimension | Value |
|---|---|
| Target cluster | AKS cluster `akskoreneet` — cluster incident surface |
| Namespace | koredoctor-prod |
| Runtime | Go 1.24 (`cmd/koredoctor`) + cobra CLI + in-cluster diagnosis engine + go.uber.org/zap structured logging |
| Container image | kmsacr.azurecr.io/koredoctor:v1.0.0-g169bef2ce91c |
| Replica topology | 3 scanner / 2 applier / 2 watcher / 2 evidence-writer (in-cluster DaemonSet overlay) |
| Resource footprint (per replica) | 1 vCPU / 2Gi per scanner pod; RBAC scoped to declared namespaces |

The deployment is managed by Helm charts held in the KoreNet monorepo under `helm/` and rolled forward via the sovereign deployment pipeline (KORS.GoLive) with explicit arming of every section before autonomy-state `ACTIVE` is declared.

<div class="page-break"></div>

## 9. Integration Points

KoreDoctor holds explicit adjacencies to other Kore Nation modules. Each adjacency is a signed, versioned interface; changes require the respective governance quorum sign-off and are anchored on KoreChain.

### 9.1 Upstream (authoritative sources)

| Module | Interaction |
|---|---|
| KoreID | Operator identity + confirmation bind |
| LICK | Apply envelope signing |
| KoreVault | Operator key + confirmation-secret custody |
| Sentinel | Escalation on breach / failed apply / anchor lag |
| KORS.GoLive | Release-pipeline coupling |

### 9.2 Downstream (authoritative sinks)

| Module | Interaction |
|---|---|
| KoreChain | Apply-envelope anchoring |
| KorePulse | Lifecycle signals |
| OmniView | Cluster-health lens |
| KoreOrchestrator | Incident-feedback loop to orchestrator-driven workflows |
| RegulatoryGateway | Change-control disclosure on material clusters |

<div class="page-break"></div>

## 9a. Concept Catalogue

The concepts below are the canonical vocabulary of KoreDoctor. They are published here so that operators, regulators, and counterparty legal teams may reason about the module using the same primitives its engineers use. Each concept maps 1:1 to a concrete type, interface, or state in the production codebase.

| Concept | Definition |
|---|---|
| Dry-Run First | A standing sovereign commitment of KoreDoctor — every diagnosis yields a plan; mutations require explicit quorum opt-in. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Incident Correlation | A standing sovereign commitment of KoreDoctor — pending, crashing and image-pull pods correlated against fabric events. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Production Guard | A standing sovereign commitment of KoreDoctor — the --force-prod flag is required to touch production namespaces. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| KorePulse Emission | A standing sovereign commitment of KoreDoctor — every scan emits a korepulse signal for omniview and qu.e.s.t.. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sentinel Escalation | A standing sovereign commitment of KoreDoctor — severity-tiered auto-escalation to the sovereign operator console. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Sovereign Evidence | A standing sovereign commitment of KoreDoctor — every `apply` is lick-signed and korechain-anchored before it runs. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Namespace-Scoped Authority | A standing sovereign commitment of KoreDoctor — koredoctor refuses to act outside declared namespaces. Operated continuously; regression against this pillar is a KorePulse `policy.pillar.drift` event and a blocking Sentinel condition for the corridor. |
| Flow stage: Scan | A declared step in the canonical operational flow of KoreDoctor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Diagnose | A declared step in the canonical operational flow of KoreDoctor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Plan | A declared step in the canonical operational flow of KoreDoctor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Quorum | A declared step in the canonical operational flow of KoreDoctor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| Flow stage: Heal | A declared step in the canonical operational flow of KoreDoctor. Each stage carries its own pre-conditions, signed transition envelope, observability signals, and evidence artefacts; a failure at any stage halts forward motion and escalates via Sentinel rather than bypassing the stage. |
| UETR-keyed evidence envelope | The canonical object emitted by this module at every externally-observable transition. Keyed by UETR (Unique End-to-End Transaction Reference), signed by LICK, bound to a KoreID signer certificate, and anchored on KoreChain within the declared quorum-finality window. Retention is statutory-minimum plus the Kore Nation sovereign retention delta; deletion is governance-gated. |
| Corridor | A named flow between two Kore Nation surfaces (e.g. `swift.mt103`, `cbdc.wholesale`, `crypto.btc.lightning`). Corridors carry their own policy bundle, entitlement matrix, and enforcement state. Sentinel maintains corridor state and is the authoritative source on whether the corridor is `OPEN`, `DEGRADED`, `FROZEN`, or `QUARANTINED`. |
| Policy binding | A cryptographically-signed statement issued by the sovereign operator quorum that grants a given persona, service identity, corridor, or counterparty a specific capability within KoreDoctor. Policy bindings are short-lived, revocable, and published on KoreChain; the module refuses to operate on a policy binding that is expired, revoked, or unattested. |
| Attestation receipt | The signed proof, emitted by this module, that a particular transition was performed under a valid policy binding with a valid LICK signature and a valid KoreID signer. Attestation receipts are the primary artefact that OmniView reconciles across the ledger tiers and the primary artefact regulators and auditors receive on request. |
| Adjacency to korepulse | A versioned, signed, policy-bound interface with korepulse. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to sentinel | A versioned, signed, policy-bound interface with sentinel. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to korechain | A versioned, signed, policy-bound interface with korechain. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |
| Adjacency to lick | A versioned, signed, policy-bound interface with lick. Every call across this boundary carries a LICK signature, a KoreID entitlement, and an idempotency key; every response carries an attestation receipt anchored on KoreChain. Changes to the interface require quorum sign-off. |

<div class="page-break"></div>

## 9b. Data & Persistence

Data held by KoreDoctor falls into four classes, each with its own retention, confidentiality posture, and replay model. The module does not hold data outside these classes; if a transition requires data that does not fit, the transition is declined at the edge rather than silently absorbing the data.

| Class | Primary store | Retention | Confidentiality posture |
|---|---|---|---|
| Live operational state | PostgreSQL (primary) + Redis (hot cache) | Retained for 30 days rolling; replayable from evidence stream | Encrypted at rest (AES-256 transparent), per-tenant schema isolation |
| Evidence envelopes (signed) | KoreChain (authoritative) + PostgreSQL archive | Sovereign retention: statutory minimum plus 10 years | LICK-signed; hash anchored on Bitcoin / Ethereum / TRON |
| Observability telemetry | Prometheus TSDB + Grafana Loki + KorePulse stream | Short-term: 30 days; aggregates: 13 months | Tenant-tagged; redacted of any PAN / IBAN / passport |
| Operator audit trail | KoreChain (authoritative) + Sentinel archive | Permanent; not subject to right-to-erasure | Signed by originating operator's KoreID certificate |

Replay in KoreDoctor is deterministic: given the evidence stream for a corridor and the module's versioned code, a cold replica can rebuild live operational state to byte-identical form. This guarantee is tested quarterly against a golden corridor snapshot and published in the KORS.GoLive readiness report.

<div class="page-break"></div>

## 9c. Governance & Change Control

KoreDoctor is under the sovereign governance of the Kore Society Sovereign DAO Cooperative. The following posture is enforced continuously; violations of this posture are a `governance.breach` KorePulse event and an immediate corridor halt.

| Change class | Authority required | Posture |
|---|---|---|
| Control-plane configuration change | Operator quorum (m-of-n, m ≥ 3) | LICK-signed; anchored on KoreChain; dry-run replay mandatory |
| Cryptographic material rotation | Operator quorum + HSM attestation | FIPS 140-3 Level 3 HSM; zero downtime; overlap retention 30d |
| Policy bundle promotion | Operator quorum + corridor owner | Shadow-mode 72h before enforcement; reversible by quorum |
| Emergency freeze | Any two sovereign operators | Immediate effect; automatic KoreChain anchor; 24h quorum review |
| Capacity / scale change | Operator quorum (advisory) | Auto-scaling bounded by pre-declared envelope |
| Schema evolution | Operator quorum + codebase PR review | Backward-compatible by contract; legacy readers retained |

No change escapes this matrix. There is no operator shortcut, no deployment fast-path, no break-glass that bypasses the LICK signature, KoreID attestation, and KoreChain anchoring of the change itself. Emergency actions exist but are *louder* than normal actions — they automatically raise the alert level, notify the full operator quorum, and require post-hoc ratification within 24 hours or the action is rolled back.

<div class="page-break"></div>

## 9d. Jurisdictional Reach

KoreDoctor operates under the constitutional mandate of the Kore Nation, with explicit recognition of the regulatory frameworks that apply to each corridor it touches. The module does not assert primacy over those frameworks; it *composes* with them and escalates any conflict to the sovereign operator quorum.

| Jurisdiction / framework | Posture |
|---|---|
| South Africa (POPIA, FIC, SARB NPSD, FSCA) | Home jurisdiction of the Kore Collective; primary data residency in Johannesburg; ZAR corridors operate under SARB wholesale oversight. |
| European Union (GDPR, PSD2/PSD3, MiCA, DORA) | Euro corridors operate under ECB and national competent authority oversight; EU data residency honoured for EU personas. |
| United Kingdom (UK GDPR, FCA, PSR) | GBP corridors operate under FCA oversight; UK data residency honoured for UK personas. |
| United States (FinCEN, OFAC, FFIEC, NYDFS Part 500) | USD corridors operate under FinCEN AML/CFT posture; OFAC screening is a hard ingress precondition. |
| FATF / Basel Committee | Travel Rule, CPMI-IOSCO PFMI, Basel III liquidity posture are all honoured at the corridor level. |
| Kore Nation (sovereign) | Constitutional overlay: fail-closed, evidenced, policy-bound, quorum-governed. Applies regardless of underlying jurisdiction. |

<div class="page-break"></div>

## 9e. Evidence & Audit Trail

Every externally-observable transition performed by KoreDoctor produces a signed evidence envelope that is anchored on KoreChain and reconciled by OmniView across the five ledger tiers of the Kore Nation. The envelope composition is identical across modules so that a single auditor tool can traverse the full platform:

| Field | Semantics |
|---|---|
| `uetr` | UUID v4 — canonical transaction reference |
| `module` | 'koredoctor' — originating module identifier |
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

<div class="page-break"></div>

## 9f. Adversarial Scenarios

The following scenarios walk through concrete adversarial conditions faced by KoreDoctor in production, the signal path through the sovereign fabric, and the resulting enforced posture. These are not hypotheticals — each is drawn from the threat model and has been exercised in red-team rehearsal against the production topology.

### 9f.1 Spoofing: Fabricated operator identity on an `apply`

**Adversary intent.** An actor attempts the following against KoreDoctor: fabricated operator identity on an `apply`. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Operator identity bound to a KoreID certificate; `--force-prod` requires the confirmation string anchored to the operator's persona.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koredoctor.001`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.2 Tampering: Altered plan between diagnosis and apply

**Adversary intent.** An actor attempts the following against KoreDoctor: altered plan between diagnosis and apply. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Plan hash sealed at diagnosis; apply verifies the hash; mismatch fails closed and emits `doctor.plan.tamper`.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koredoctor.002`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

### 9f.3 Repudiation: Operator denies an apply

**Adversary intent.** An actor attempts the following against KoreDoctor: operator denies an apply. The attempt may be an external counterparty, a compromised internal identity, a misbehaving upstream, or a supply-chain mutation; the posture below is invariant across origin.

**Detection path.** KorePulse receives a divergence signal within the first 250ms window; Hummingbird raises a behavioural deviation score against the corridor baseline; Sentinel correlates the divergence against the active policy bundle and escalates the corridor to a degraded state if the confidence threshold is met. LICK refuses to re-sign any dependent envelope until the posture is cleared.

**Enforced response.** Every apply produces a LICK-signed envelope anchored on KoreChain; the operator's confirmation string and KoreID signature are part of the envelope.

**Evidence artefact.** A LICK-signed incident envelope is anchored on KoreChain (reference `incident.koredoctor.003`) containing the adversary envelope hash, the divergence score, the policy binding consulted, and the enforcement state transition. The envelope is retained under the sovereign audit class and is exportable to regulators under entitlement.

**Governance outcome.** The operator quorum receives an automatic post-hoc review packet within 24 hours; if the enforcement was a corridor halt, reopen requires quorum sign-off; if the enforcement was attestation refusal, the affected persona must be re-attested by KoreID.

<div class="page-break"></div>

## 9g. End-to-End Scenario

The walk-through below is a single, concrete request traversing KoreDoctor from edge to anchor. It is drawn from an actual production corridor and is published here so that operators and integrators have a canonical reference for how the module composes with the rest of the Kore Nation.

### 9g.1 Setting

A regulated counterparty, attested by KoreID persona `inst:counterparty-a`, initiates a sovereign instruction against a corridor that terminates in KoreDoctor. The instruction is signed under LICK key `lick://prod/counterparty-a/2025` and carries an entitlement token valid for the corridor and the operation class. The request enters the platform through KoreNet.API and is dispatched to KoreDoctor over the service-mesh inner channel.

### 9g.2 Stage Trace

**1. Scan.**

KoreDoctor performs the `scan` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**2. Diagnose.**

KoreDoctor performs the `diagnose` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**3. Plan.**

KoreDoctor performs the `plan` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**4. Quorum.**

KoreDoctor performs the `quorum` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

**5. Heal.**

KoreDoctor performs the `heal` transition. Pre-conditions for this stage are verified: the upstream envelope signature is valid, the corridor is `OPEN` per Sentinel, the persona's entitlement token is unexpired and has not been revoked by KoreID, and the policy binding published on KoreChain is current. The transition is performed against an idempotency key derived from the UETR; a duplicate submission would be short-circuited to the prior attestation. Evidence is emitted to KorePulse at the instant of transition and queued for KoreChain anchor within the quorum-finality window.

### 9g.3 Closing Posture

The request terminates with a signed attestation receipt returned to the counterparty and anchored on KoreChain. OmniView reconciles the receipt against the five ledger tiers within the declared reconciliation window; any drift is surfaced as an OmniView exception and routed to Sentinel for corridor-level review. The full evidence chain — inbound envelope, internal transitions, outbound attestation, anchoring proof — is retained under the sovereign audit class and is exportable under entitlement to auditors, regulators, and the counterparty itself.

<div class="page-break"></div>

## 10. Risk Register

Inherent and residual risk ratings for KoreDoctor are published below. Residual rating assumes the named control set is live and attested on KoreChain; non-attestation automatically reverts the corridor to the inherent rating and blocks forward traffic.

| ID | Risk | Inherent | Residual (with named control) |
|---|---|---|---|
| RR-KD-01 | Unauthorised production mutation | Catastrophic | `--force-prod` flag + confirmation string + quorum envelope + anchor; residual Low. |
| RR-KD-02 | Out-of-scope namespace mutation | High | RBAC scope + runtime check + Sentinel escalation on breach; residual Low. |
| RR-KD-03 | Plan-hash tamper between diagnose and apply | High | Plan-hash verification at apply + fail-closed posture + `doctor.plan.tamper` signal; residual Low. |
| RR-KD-04 | Health-validation false-positive | Medium | KorePulse cohort confirmation + configurable dwell-time + quorum review; residual Medium. |
| RR-KD-05 | Anchor-service outage mid-apply | High | Apply demoted to `UNATTESTED` + Sentinel incident + quorum re-anchor path; residual Low. |

<div class="page-break"></div>

## 11. Headline Operating Metrics

| Metric | Target | Definition |
|---|---|---|
| Scan coverage | 100% | declared namespaces fully enumerated per cycle |
| Unauthorised production mutation | 0 | no prod apply without --force-prod + quorum |
| Incident MTTR (apply mode) | ≤ 5 minutes | incident detected → workload healthy |
| False-positive incident rate | ≤ 1% | diagnosis vs. operator review outcome |
| Evidence-anchor completeness | 100% | every apply carries a LICK-signed anchor |

<div class="page-break"></div>

## 12. References

External standards, regulatory anchors, and internal codebase references cited in this paper:

- CIS Kubernetes Benchmark v1.9
- NIST SP 800-190 — Application container security
- ISO 27001 Annex A.12 / A.14 — Operations and secure development
- SOC 2 Type II — Change-control integrity
- CNCF Cluster Hardening Guidance 2024
- Kubernetes Controller Pattern (controller-runtime)
- NIST FIPS 180-4 — SHA-256
- KoreNet internal: `cmd/koredoctor/main.go` (cobra CLI + scan / apply commands)
- KoreNet internal: `internal/diagnosis/DiagnosisEngine` (incident correlator)
- KoreNet internal: `Infrastructure/koredoctor` + `charts/koredoctor-module`

---

*This paper is a sovereign publication of Kore Nation, administered by the Kore Society Sovereign DAO Cooperative under the constitutional mandate of the Kore Collective (Pty) Ltd. Authorised use only; reproduction requires written sovereign consent. Reference KN-WP-069.*
