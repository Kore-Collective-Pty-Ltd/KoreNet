# ADR 0006 — Deploy V777 comms components outside the ArgoCD umbrella

**Status:** Accepted · 2026-07-21

## Context

`korenet-umbrella` is managed by ArgoCD Application `argocd/korenet-akskoreneet` with a
**pinned commit SHA** targetRevision and `selfHeal + prune + Force`. Imperative edits to
umbrella workloads are auto-reverted, and branch commits are not picked up until the
pinned revision is advanced (high blast radius across the whole umbrella).

## Decision

V777-specific comms components (the Teams↔topic bridge and the eventing redundancy IaC)
are deployed as **discrete releases** — `infra/v777/comms-fabric.bicep` for Azure eventing
and a standalone bridge deployment — **not** folded into the umbrella chart. Deployment is
driven by `Scripts/v777/deploy-fabric.ps1` (gated), not by ArgoCD.

## Consequences

- V777 mapping/eventing changes ship without advancing the pinned umbrella revision.
- No risk of ArgoCD auto-reverting V777 changes or of a high-blast-radius umbrella sync.
- Workloads that *are* umbrella-managed (e.g. KoreMesh) are referenced, not modified, by
  V777; changing those still requires advancing the pinned revision (never autonomous).
