# Rank 01 · #21 — Policy-as-Code Engine

**TITLE:** KoreNet Policy-as-Code Engine (OPA/Rego bundle plane)
**PRIORITY:** P0 — foundational. Nearly every other enhancement calls it.
**TIER:** T0 · **Composite:** 4.75

## A. Business Value
- Cuts policy change lead time from code-deploy (days) to signed bundle-push (minutes) with full audit.
- Provable, reproducible authorization decisions for regulators (Basel III, MiFID II, PCI-DSS 4.0).
- Uniform enforcement across all 43+ fleet agents + services → eliminates per-agent policy drift.

## B. Technical Purpose
Externalize authorization/governance logic into declarative Rego policies, served as
signed OCI bundles, evaluated by OPA sidecars co-located with each service, with every
decision logged and LICK-anchored.

## C. Architecture Design
- **Control plane impact:** adds a Policy Decision Point (PDP) tier; control plane becomes the Policy Administration Point (PAP).
- **Data plane impact:** +1–3 ms per request (in-memory sidecar); Redis caches identical decisions by input hash.
- **Governance impact:** highest — becomes the enforcement primitive for the whole platform.
- **Security impact:** bundles cosign-signed; OPA runs non-root, read-only rootfs, no egress.
- **Compliance impact:** every decision logged with input hash + policy bundle digest.
- **Observability impact:** OTel span per decision; `policy.decision.latency` + `policy.deny.count` metrics.

```mermaid
sequenceDiagram
  participant Svc as KoreOrchestrator
  participant OPA as OPA sidecar (PDP)
  participant Bnd as Bundle Server (PAP)
  participant Redis
  participant SB as Service Bus
  Svc->>OPA: POST /v1/data/korenet/authz {input, correlationId}
  OPA->>Redis: get(hash(input+bundleDigest))
  alt cache miss
    OPA-->>OPA: eval Rego
    OPA->>Redis: set decision (TTL 60s)
  end
  OPA-->>Svc: {allow, obligations, reason}
  OPA-)SB: publish korenet.policy.decision.v1 (async, LICK-signed)
  Bnd-->>OPA: periodic signed bundle pull (cosign verified)
```

## D. Components
1. `svc-policy-bundle` — bundle build/sign/serve (OCI artifact in ACR).
2. OPA sidecar injected via mutating admission webhook.
3. `policy/` Rego repo with `opa test` / `conftest` unit tests.
4. Decision-log sink → `korenet-compliance-errors` mirror + `governance.policy_decision` table.

## E. APIs
```
POST /v1/data/korenet/authz/allow      # OPA data API (per-svc localhost:8181)
GET  /health/policy                      # bundle digest + last pull ts
POST /admin/policy/simulate              # PAP: dry-run input vs candidate bundle (gated)
```

## F. Event Contracts
`korenet.policy.decision.v1`:
```json
{ "decisionId":"uuid","correlationId":"uuid","policyPath":"korenet/authz/allow",
  "bundleDigest":"sha256","allow":true,"obligations":["require_dual_approval"],
  "inputHash":"sha256","latencyMs":2,"actorSub":"...","occurredAt":"ISO8601" }
```

## G. Data Models
```sql
CREATE TABLE governance.policy_bundle (
  bundle_digest TEXT PRIMARY KEY, version TEXT NOT NULL, signed_by TEXT NOT NULL,
  git_sha TEXT NOT NULL, published_at TIMESTAMPTZ NOT NULL, active BOOLEAN NOT NULL);
CREATE TABLE governance.policy_decision (
  decision_id UUID PRIMARY KEY, correlation_id UUID NOT NULL, bundle_digest TEXT NOT NULL,
  policy_path TEXT NOT NULL, allow BOOLEAN NOT NULL, input_hash TEXT NOT NULL,
  obligations JSONB, occurred_at TIMESTAMPTZ NOT NULL);
```

## H. Security Controls
Cosign-signed bundles (key in Key Vault HSM); OPA sidecar mTLS to bundle server; no
external egress from OPA; input carries references, never secrets.

## I. Governance Controls
Policy changes require PR + `opa test` + 2-reviewer rule (SoD, see #28); default is
**deny** (fail-closed) — a missing/unmatched policy denies.

## J. Audit Controls
Every decision → `policy_decision` table + LICK anchor of `(inputHash, bundleDigest, allow)`.
Regulators can replay any historical decision deterministically from bundle digest + input hash.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** `policy/korenet/authz.rego` + tests; wire `conftest` into the shared gate; single policy (agent-tier authz) on KoreOrchestrator in **shadow mode** (log-only).
**Phase 2 — Production:** build bundle → ACR OCI → cosign; deploy bundle server (Bicep + Helm); OPA mutating webhook; enforce on KoreOrchestrator + runbook-executor.
**Phase 3 — Scale:** sidecar on all fleet services; Redis decision cache; decision-log → Service Bus + Postgres.
**Phase 4 — Enterprise:** multi-region bundle mirrors; policy simulation env (#30); tenant overlays via #1.

**Rego skeleton:**
```rego
package korenet.authz
import future.keywords.if
default allow := false
allow if {
  input.actor.tier == "quantum-sovereign"
  input.action.name in data.allowed_actions[input.actor.role]
  not requires_dual_approval
}
requires_dual_approval if input.action.money_movement == true
obligations contains "require_dual_approval" if requires_dual_approval
```

**Bicep (bundle server, excerpt):**
```bicep
@description('OPA bundle server image digest (immutable)')
param opaBundleImage string
@description('AKS namespace for the policy plane')
param namespace string = 'governance'
// deployment: runAsNonRoot, readOnlyRootFilesystem, CPU/mem limits set; omitted for brevity
```

## L. Test Strategy
`opa test policy/` (100% branch coverage on `allow`); golden input→decision contract
fixtures; chaos test: bundle server down → OPA serves last-good bundle, but money paths
deny if bundle staleness exceeds threshold.

## M. Rollout Strategy
Shadow → canary bundle (1% agents) → fleet. Enforce money paths only after 1 clean release
in shadow mode.

## N. Risk Analysis
- Central PDP outage blocks traffic — **HIGH**.
- Bad bundle denies everything — **HIGH**.

## O. Safer Alternative
Sidecar (not central) topology → no shared network hop; last-good-bundle caching;
canary bundle rollout; **fail-closed on money paths, degrade-open with alert on
read-only observability paths** (per substrate §8).
