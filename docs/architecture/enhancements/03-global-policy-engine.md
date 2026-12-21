# Rank 02 · #1 — Global Policy Engine

**TITLE:** Global Policy Administration & Distribution Plane
**PRIORITY:** P0 (rides on the Policy-as-Code Engine, rank 01).
**TIER:** T0 · **Composite:** 4.70

## A. Business Value
Central authoring/versioning/approval with distributed enforcement; tenant-scoped policy
overlays for the multi-tenant Option-3 baseline; a regulator-facing policy catalog.

## B. Technical Purpose
Manage the full policy lifecycle (author → review → sign → distribute → revoke) and layer
global + tenant + service policies deterministically into an effective policy set.

## C. Architecture Design
- **Control plane:** new PAP service + policy catalog DB.
- **Data plane:** none — distribution is out-of-band signed bundle pull.
- **Governance/Security/Compliance:** dominant.
- **Observability:** bundle propagation-lag metric per region.

```mermaid
C4Component
  title Global Policy Engine
  Container(pap,"PAP Service",".NET","Author/approve/sign")
  ContainerDb(cat,"Policy Catalog","Postgres","Versions, overlays, approvals")
  Container(dist,"Distribution","ACR OCI + CDN","Signed bundles")
  Container(pdp,"OPA PDPs","sidecars","Pull + enforce")
  Rel(pap,cat,"CRUD")
  Rel(pap,dist,"publish signed")
  Rel(pdp,dist,"pull")
```

## D. Components
PAP API, policy catalog, overlay resolver (global → tenant → service merge with explicit
precedence), approval workflow (uses Approval Matrix #25), distribution to ACR/CDN.

## E. APIs
```
POST /api/v1/policy                          # create draft (gated by approval matrix)
POST /api/v1/policy/{id}/publish             # requires 2 approvals + SoD
GET  /api/v1/policy/effective?tenant=..&service=..   # resolved overlay
POST /api/v1/policy/{id}/revoke              # gated (runbook)
```

## F. Event Contracts
`korenet.policy.published.v1`, `korenet.policy.revoked.v1` (canonical envelope, substrate §3).

## G. Data Models
```sql
CREATE TABLE governance.policy (
  policy_id UUID PRIMARY KEY, name TEXT, scope TEXT CHECK (scope IN ('global','tenant','service')),
  tenant_id TEXT, service TEXT, rego_ref TEXT, version INT, state TEXT, created_by TEXT);
CREATE TABLE governance.policy_approval (
  policy_id UUID, approver_sub TEXT, decision TEXT, at TIMESTAMPTZ,
  PRIMARY KEY(policy_id,approver_sub));
```

## H. Security Controls
Publish requires two distinct approvers (SoD #28); signing key in KV HSM; overlay resolution
deterministic and logged.

## I. Governance Controls
No breaking policy change without a new version; conflict in overlay merge = **deny + alert**,
never a silent default.

## J. Audit Controls
Every publish/revoke LICK-anchored; `effective` diff (before/after) attached to the publish PR.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** catalog schema + PAP CRUD; global scope only.
**Phase 2 — Production:** overlay resolver + precedence tests; approval workflow (#25); tenant overlays.
**Phase 3 — Scale:** publish → cosign → ACR (reuse #21 distribution); service overlays + CDN; propagation-lag metric.
**Phase 4 — Enterprise:** multi-region active-active mirrors; simulation env (#30).

## L. Test Strategy
Overlay precedence unit tests; publish-without-approval → 403; revoke propagation within SLA.

## M. Rollout Strategy
Global → tenant → service overlays, each behind shadow mode for one release.

## N. Risk Analysis
Overlay merge ambiguity → wrong effective policy — **HIGH**.

## O. Safer Alternative
Deterministic precedence with explicit conflict = deny + alert; mandatory dry-run
`effective` diff in every publish PR before merge.
