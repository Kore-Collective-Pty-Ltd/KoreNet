# Namespace Standardization Proposal — KoreNet AKS (`akskoreneet`)

**Status:** Proposal (for review)
**Date:** 2026-07-15
**Scope:** Namespace topology of the production AKS cluster `akskoreneet` (RG `korenetprod`)

---

## 1. Question this answers

> "Can we converge everything into a single `default` namespace — or is that risky?"

**Recommendation: No — do not converge onto one namespace.** For a sovereign,
money-path, multi-tenant settlement platform it increases risk and would worsen the
current stray-release problem. Instead, adopt a **small, intentional, documented set
of namespaces by domain** and fix the deploy pipeline that is polluting `korenet`.

---

## 2. Current state (observed 2026-07-15)

Workloads are spread across many namespaces (pod counts, approximate):

| Namespace | Pods | Role |
|---|---:|---|
| `kube-system` | ~3686 | Platform/system (managed) |
| `korenet` | ~941 | Primary app plane (Layer 3/4 services, umbrella) |
| `default` | ~623 | Mixed app plane (core API, control-plane, portals) |
| `korenetprod` | ~182 | Prod-scoped services |
| `korenet-bridges` | ~34 | Cross-chain bridges |
| `korenet-copilot` | ~34 | MCP / tooling fleet |
| `korenet-validators` | ~30 | Validator set |
| `korenet-life` | ~24 | LIFE orchestrator |
| `bitcoin-core` / `satellite-network` / `kip-system` / `koreid-deals` / `argocd` / … | ≤16 each | Domain/system planes |

Deploy control planes in play:
- **ArgoCD** (`argocd` ns) owns the GitOps apps, incl. `korenet-akskoreneet` →
  `Infrastructure/helm/korenet-umbrella` → ns `korenet` (the **real, healthy**
  `korenet-akskoreneet-*` services).
- **GitHub Actions** `korenet-release-5.yml` and `build-and-push.yml` **also** deploy
  into `korenet` on every push to `main` (see §5) — a conflicting second path.

---

## 3. Why single-namespace convergence is risky (for KoreNet specifically)

1. **Name collisions get worse, not better.** Deployment/Service names are unique
   *per namespace*. The current stray-duplicate problem (a standalone `<svc>` release
   colliding conceptually with the umbrella `korenet-akskoreneet-<svc>`) becomes a hard
   failure in one namespace — you cannot have two `fabric-data` Services in one ns.
   Namespaces are exactly what allow umbrella + duplicate/blue-green/tenant copies to
   coexist.
2. **Blast radius.** Namespace is the primary isolation boundary. One bad RBAC binding,
   one resource-exhaustion event, or one misapplied manifest would then affect
   settlement, ingress, vault-adjacent, and tooling workloads simultaneously.
3. **RBAC / least privilege.** Zero-trust + Workload Identity are scoped per namespace.
   One namespace = one giant permission surface; you lose the ability to contain a
   compromised or misbehaving identity to a subset of workloads.
4. **Secret scope / compliance.** Secrets are namespace-scoped. LICK / vault / signing
   material lives behind namespace + RBAC boundaries. Converging enlarges the secret
   blast radius — poor posture for PCI-DSS / GDPR.
5. **NetworkPolicy, ResourceQuota, LimitRange** are all per-namespace. Convergence
   removes per-domain network segmentation and per-domain resource caps.
6. **Architecture fit.** The multi-tenant platform baseline uses namespaces as the
   tenancy/isolation axis; convergence works against it.
7. **The migration itself is a downtime event.** Moving a workload = recreating its
   Deployment/Service/Secret/Ingress/PVC in a new ns, which breaks in-cluster DNS
   (`<svc>.<ns>.svc`), cert-manager bindings, ingress hosts, and Workload Identity
   federation. High-risk, hard-to-reverse cutover on a live money platform.

---

## 4. Proposed target namespace model

A **small, intentional** set — not one, not thirty. Suggested canonical planes:

| Namespace | Purpose | Owner |
|---|---|---|
| `korenet` | Primary Layer 3/4 app plane (umbrella-managed) | Platform |
| `korenetprod` | Prod-scoped services distinct from the umbrella | Platform |
| `korenet-copilot` | MCP / agent tooling fleet | Tooling |
| `korenet-bridges` | Cross-chain bridges | Bridges |
| `korenet-validators` | Validator set | Consensus |
| `bitcoin-core` | Bitcoin node(s) | Nodes |
| `ingress-nginx` | Ingress controllers (system) | Platform |
| `argocd` | GitOps control plane | Platform |
| `kip-system` | KIP platform apps | KIP |

Consolidation targets (review before acting): fold ad-hoc/experimental namespaces into
the nearest canonical plane over time; keep `default` for genuinely cross-cutting
core services only (do not let it become a dumping ground).

### Conventions
- **Single deploy path per namespace.** A namespace is owned by **one** control plane
  (ArgoCD *or* a specific pipeline) — never both (see §5).
- **Labels:** every workload carries `app.kubernetes.io/{name,instance,managed-by,part-of}`
  and an owner label so provenance is always clear.
- **NetworkPolicy default-deny** per app namespace, with explicit allows.
- **ResourceQuota + LimitRange** per app namespace.

---

## 5. The real problem to fix first: conflicting deploy paths polluting `korenet`

Root cause of the recurring stray `:7.7.7` `CrashLoopBackOff` fleet (~120 standalone
`<svc>` releases in `korenet`):

- `.github/workflows/korenet-release-5.yml` and `.github/workflows/build-and-push.yml`
  trigger **`on: push: branches: [main]`** and run a **full-catalog
  `helm upgrade --install` per service into `ns korenet`** on a placeholder tag
  (`77777.7.7` / `7.7.7`).
- Every merge to `main` re-sprays the catalog; failed/absent builds land on the
  health-only `:7.7.7` stub → crashloops. It also **double-manages** the umbrella that
  ArgoCD (`korenet-akskoreneet`) already owns.

**Remediation (in progress):**
1. Gate both workflows to `workflow_dispatch`-only (remove the `push` trigger) — PR
   `ci: gate full-catalog deploy workflows to manual dispatch`.
2. `helm uninstall` the ~120 stray standalone `<svc>` releases in `korenet` (bulk,
   owner-gated) — they are not the real services (those are `korenet-akskoreneet-*`).
3. Establish the **ArgoCD umbrella as the single deploy path** for `korenet`; stop
   defaulting deploy workflows to placeholder tags (require an explicit real tag).

---

## 6. Phased plan (non-destructive)

1. **Stop the bleeding** — land the CI gating PR; bulk-uninstall stray releases.
2. **Document ownership** — label every namespace + workload with its control plane
   and owner; publish this table.
3. **Enforce boundaries** — add default-deny NetworkPolicy + ResourceQuota to each app
   namespace incrementally.
4. **Consolidate opportunistically** — retire ad-hoc namespaces into canonical planes
   only when a workload is already being redeployed (never a big-bang migration).
5. **No single-namespace convergence.** Keep the domain boundaries.

---

## 7. Explicitly out of scope / not recommended

- Big-bang migration of all workloads into `default` (or any single namespace).
- Any live namespace move that would break `<svc>.<ns>.svc` DNS, cert-manager, ingress
  hosts, or Workload Identity federation without a planned maintenance window.
