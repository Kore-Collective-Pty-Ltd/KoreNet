# Rank 59 · #91 — GitOps Governance

**TITLE:** GitOps Governance
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.65

## A. Business Value
All infrastructure + config state is declared in Git and continuously reconciled — the cluster
always matches reviewed, signed Git state. Eliminates config drift and undocumented manual
changes on the sovereign stack.

## B. Technical Purpose
Adopt a GitOps controller (Flux/ArgoCD) with signed manifests, drift detection + auto-revert,
and policy admission (#93), so Git is the single source of truth for deployed state.

## C. Architecture Design
- **Control plane:** GitOps controller + Git repos.
- **Data plane:** continuous reconciliation to cluster.
- **Governance:** every change is a reviewed PR.
- **Security:** signed manifests; drift auto-revert.

```mermaid
C4Component
  title GitOps Governance
  Container(git,"Git Repos","","desired state (signed)")
  Container(ctrl,"GitOps Controller","Flux/Argo","reconcile")
  Container(k8s,"AKS","","live state")
  Rel(git,ctrl,"pull desired")
  Rel(ctrl,k8s,"apply / revert drift")
```

## D. Components
GitOps controller, manifest signing verification, drift detector, auto-revert, environment
overlays (Kustomize/Helm), admission policy (#93) integration.

## E. APIs
```
# Git-driven. Runtime:
GET /api/v1/gitops/drift          # detected drift
GET /api/v1/gitops/sync-status
```

## F. Event Contracts
`korenet.gitops.synced.v1`, `korenet.gitops.drift.detected.v1`,
`korenet.gitops.reverted.v1`.

## G. Data Models
State in Git; runtime index:
```sql
CREATE TABLE ops.gitops_sync (
  app TEXT PRIMARY KEY, git_sha TEXT, synced_at TIMESTAMPTZ, status TEXT, drift JSONB);
```

## H. Security Controls
Manifests signed + verified before apply; controller least-privilege; no manual `kubectl apply`
to prod (drift auto-reverted).

## I. Governance Controls
Every change via reviewed PR; prod repo branch-protected + gated (#25); drift = alert + revert.

## J. Audit Controls
Git history + sync/revert events = full infra change ledger; anchored.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** GitOps controller reconciling one namespace from Git.
**Phase 2 — Production:** signed manifests; drift detection + alert; environment overlays.
**Phase 3 — Scale:** auto-revert; all namespaces; admission policy (#93).
**Phase 4 — Enterprise:** multi-cluster/region GitOps (#96); progressive sync.

## L. Test Strategy
Manual change reverted to Git state; unsigned manifest rejected; PR merge → reconcile;
drift detected quickly.

## M. Rollout Strategy
One namespace observe → drift alert → auto-revert → fleet.

## N. Risk Analysis
Auto-revert fights a legitimate emergency manual fix — **MEDIUM**.

## O. Safer Alternative
Emergency-change process: make the fix in Git (fast-track PR) so reconciliation preserves it;
break-glass suspends reconciliation for a bounded window with alert, never silent.
