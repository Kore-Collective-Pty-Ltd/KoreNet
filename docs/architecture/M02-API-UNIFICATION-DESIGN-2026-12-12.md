# M02 — Canonical KoreNet API unification design

Date: 2026-12-12
Status: **design for owner approval — not implemented**
Evidence input: `docs/evidence/m01-api-split-brain-verification-2026-12-12.md`

## Decision requested

Approve implementation of a single canonical API assembly and control path:

```text
public clients
  -> gateway.korenet.cloud (APIM custom domain)
  -> APIM policy/version layer
  -> api-origin.korenet.cloud (origin-only AKS ingress)
  -> one canonical KoreNet.API (.NET + YARP) release train
  -> explicitly versioned internal FastAPI intelligence upstream only for routes not yet ported
```

The design retires API split-brain by making the **same immutable .NET image digest** serve every .NET API route family. The nginx fanout is reduced to a thin origin pass-through or removed after cutover. FastAPI is not hidden or fake-deleted: it becomes a versioned internal upstream behind the canonical .NET gateway until each route is ported or formally retained as a separate API.

## Current state established by M01

- `api.korenet.cloud` currently renders 353 nginx locations.
- 163 locations route to `default/korenet-korenet-api` on `.NET image 20261210-oraclefix2` (`sha256:35a9f947...c8ee`).
- 15 locations route to `default/korenet-api` on the same digest.
- 22 locations route through `default/korenet-api-sovgw`, whose selector resolves to the same `default/korenet-api` pods.
- 52 sensitive locations route to `korenet/korenet-akskoreneet-korenet-api` on older `.NET image 20261205-de60d1b42d-full` (`sha256:a4a0186c...ffad6`). These include treasury, ACH, payment-mirror, oracle, vault, SWIFT, ULL and universal-ledger families.
- 87 locations bypass .NET entirely and go straight to `korenet-infrastructure-fastapi`.
- Static Teams tabs, bank-core-gateway, sentinel-krpt-api and connector paths are also interleaved in the same public host.
- `gateway.korenet.cloud` currently routes to `korenet-regulatory-gateway`, not to a canonical APIM-backed API.
- The existing APIM IaC in `Infrastructure/apim/korenet-api-gateway` is explicitly marked implemented but **not deployed**. Its README already warns that live deployment, DNS, certificate and ingress changes are state-changing production operations requiring governed execution.

## Target architecture

### 1. Canonical .NET API release train

One Helm-managed .NET API release is authoritative:

- canonical workload: `korenet/korenet-api` or a replacement explicitly named `korenet/korenet-api-canonical`
- canonical service: `korenet-api-canonical` or the existing `korenet-api` service after cleanup
- image: immutable tag plus digest pin in GitOps values
- replica count: production minimum 2
- deployment ownership: one ArgoCD application / Helm release only

The following duplicate or shadow API control planes are converged or explicitly retired:

- `default/korenet-api`
- `default/korenet-korenet-api`
- `korenet/korenet-akskoreneet-korenet-api`
- `korenet/korenet-umbrella-korenet-api` if still present as a separate release path
- `default/korenet-api-sovgw` as a separate selector-based API copy; sovereign-gateway functions become either controllers in the canonical build or separate named services with non-overlapping routes

No financial route is migrated by changing a service selector alone. Route migration requires the rendered nginx/APIM evidence to show the canonical digest serving the route.

### 2. APIM public edge

APIM owns:

- public host `gateway.korenet.cloud`
- public API versioning
- JWT validation for issuer `https://auth.korenet.cloud` and audience `korenet-fleet`
- unauthenticated health exceptions only for `/health`, `/healthz`, `/readyz`
- throttling/quotas
- correlation propagation
- API metadata and emitted runtime headers
- gateway failure diagnostics

APIM does **not** own:

- settlement authority
- money movement approval
- ledger or vault mutation authority
- agent governance changes

Those remain behind existing application authorization, runbook, PNR, maker/checker, owner and kill-switch controls.

### 3. Origin-only AKS ingress

`api-origin.korenet.cloud` becomes the only nginx host APIM calls for the canonical .NET API.

Required properties:

- origin-only DNS record and TLS certificate exist before APIM deployment
- no public wildcard fanout on the origin host
- optional mTLS remains enforced/pass-through as today where required
- ingress renders a small number of pass-through paths, ideally `/` to the canonical service
- no route-family splitting by build

`api.korenet.cloud` remains untouched until APIM and the canonical origin pass smoke tests. DNS cutover is a later governed step, not part of design approval.

### 4. FastAPI disposition

FastAPI is treated honestly as a separate runtime and API surface:

1. **Transitional internal upstream:** `korenet-infrastructure-fastapi` remains reachable only through the canonical .NET YARP catch-all or explicit .NET proxy controllers.
2. **Versioned API contract:** FastAPI routes that remain long-term are listed in a versioned contract inventory with owner, route family, auth contract, observability contract and sunset/porting state.
3. **No public direct fanout:** new nginx paths directly to FastAPI are prohibited once cutover starts.
4. **Porting waves:** route families are ported to .NET only when parity tests exist. No fake pass is created by hiding FastAPI behind .NET without testing behavior.

### 5. Non-API workloads removed from the API host

Static Teams tabs and independent products do not belong in the canonical API fanout. They are migrated to their own hostnames or explicitly documented exceptions:

- Teams static tabs: static host or existing Teams app domain
- bank-core-gateway: existing `bank-gateway.korenet.cloud` or a documented API subdomain
- sentinel-krpt-api: own service host or canonical .NET controller proxy
- connector services: explicit subdomain or canonical .NET controller proxy

## Migration phases

### Phase 0 — freeze and inventory (pre-implementation)

- Freeze new `api.korenet.cloud` fanout additions except emergency fixes.
- Use the M01 rendered nginx location map as baseline.
- Produce a route ownership inventory with four classes: `.NET canonical`, `.NET port-required`, `FastAPI retained`, `non-API relocate`.
- Confirm whether `7ef11c8d` refers to a build artifact outside current ACR/git evidence; otherwise treat it as stale and use a new immutable canonical build.

### Phase 1 — canonical build and deployment equivalence

- Build one immutable .NET API image from the selected commit.
- Deploy it to the canonical namespace/service without changing public traffic.
- Prove readiness, health, liveness, heartbeat and EventBus wiring.
- Run route parity smoke tests against the candidate service in-cluster.

### Phase 2 — origin pass-through

- Create/repair `api-origin.korenet.cloud` DNS and certificate.
- Reduce the canonical origin ingress to pass-through `/` to the canonical service.
- Do not alter `api.korenet.cloud` yet.
- Verify no loop: APIM must never point at its own custom hostname.

### Phase 3 — APIM deployment and shadow validation

- Deploy APIM IaC against `https://api-origin.korenet.cloud`.
- Complete the blocked managed-identity error relay before production exposure.
- Validate OpenID metadata reachability from APIM.
- Run smoke tests for one .NET controller route and one FastAPI fallback route.
- Compare behavior for the M01 sensitive-path matrix.

### Phase 4 — traffic migration

- Point `gateway.korenet.cloud` to APIM first.
- Migrate consumers in measured cohorts.
- Only after parity is proven, evaluate moving or aliasing `api.korenet.cloud` to APIM under a separate governed runbook.
- Keep the old nginx fanout available as a time-boxed rollback artifact, but not as a second active truth.

### Phase 5 — fanout retirement

- Remove direct path-family fanout entries after replacement routes prove parity.
- Remove duplicate deployments/services only after no rendered nginx or APIM backend references them.
- Update GitOps so the retired state is durable; no manual cluster-only cleanup.

## Verification requirements

A migration step is complete only when evidence includes:

- immutable image tag and digest
- deployment namespace/name and ready replica count
- live pod image IDs
- rendered nginx or APIM backend resolution
- route parity results by path family
- correlation IDs for smoke tests
- rollback artifact/image digest
- honest exceptions; no silent waiver

Mandatory sensitive route families:

- `/api/v1/treasury`
- `/api/v1/ach`
- `/api/v1/payment-mirror`
- `/api/v1/oracle`
- `/api/v1/vault` and `/api/v1/vaults`
- `/api/swift` and `/api/v1/swift`
- `/api/ull` and `/api/v1/ull`
- `/api/v1/universal-ledger`
- `/api/v1/settlement`

## Rollback design

- Rollback image digest is recorded before any candidate rollout.
- Rollback ingress/APIM backend state is captured before mutation.
- Any health-gated rollout uses the governed runbook executor; agents do not use direct `kubectl set image` or manual rollout commands for production mutation.
- If parity fails, traffic remains on or returns to the previous working edge while the candidate is marked failed with evidence.

## Open owner decisions

1. Canonical workload location: keep `korenet/korenet-api` as the canonical release or create a clean `korenet-api-canonical` release to avoid inherited Helm/Argo ownership conflicts.
2. Public migration order: expose `gateway.korenet.cloud` first and keep `api.korenet.cloud` legacy for a transition, or approve a later hard cutover of `api.korenet.cloud` after parity.
3. FastAPI long-term posture: permanently versioned internal API versus time-boxed porting program into .NET.
4. Non-API exceptions: whether Teams static tabs and independent connectors move to existing product hostnames or remain documented exceptions.
5. Canonical build source: select current `20261210-oraclefix2`, rebuild from `origin/main`, or supply the missing parallel-session artifact if `7ef11c8d` is intentional.

## Explicit non-approval

This document does **not** authorize:

- APIM deployment
- DNS changes
- ingress mutation
- image rollout
- retirement or deletion of existing API deployments
- financial, settlement, ledger or vault execution

Implementation begins only after owner approval of this design and the applicable governed production runbooks.
