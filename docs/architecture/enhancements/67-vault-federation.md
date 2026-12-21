# Rank 66 · #65 — Vault Federation

**TITLE:** Vault Federation
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.55

## A. Business Value
Unifies secret management across multiple Key Vaults / regions / tenants with consistent policy,
rotation (#64), and access — enabling multi-region resilience (#96) and tenant isolation without
fragmenting secret governance.

## B. Technical Purpose
A federation layer over multiple Key Vaults providing a single access abstraction, policy
consistency, cross-region replication of non-regional secrets, and per-tenant vault isolation.

## C. Architecture Design
- **Control plane:** federation broker + policy.
- **Data plane:** routed KV access via Workload Identity.
- **Security:** dominant.
- **Compliance:** residency-aware secret placement (#50).

```mermaid
C4Component
  title Vault Federation
  Container(fed,"Federation Broker","","route + policy")
  Container(kv1,"KV region A","","")
  Container(kv2,"KV region B","","")
  Container(kvt,"KV tenant","","")
  Rel(fed,kv1,"WI access")
  Rel(fed,kv2,"WI access")
  Rel(fed,kvt,"WI access")
```

## D. Components
Federation broker, vault registry, access router (tenant/region aware), policy consistency
checker, replication manager (non-regional secrets), residency guard (#50).

## E. APIs
```
GET  /api/v1/vault/secret/{ref}       # federated resolve (WI, ABAC)
GET  /api/v1/vault/vaults             # registered vaults + health
```

## F. Event Contracts
`korenet.vault.federated.access.v1` (access audit), `korenet.vault.replication.v1`,
failures → `korenet-vault-errors`.

## G. Data Models
```sql
CREATE TABLE vault.federated_vault (
  vault_id TEXT PRIMARY KEY, region TEXT, tenant TEXT, uri TEXT, policy_profile TEXT, health TEXT);
```

## H. Security Controls
All access via Workload Identity (no static creds); tenant secrets isolated (no cross-tenant
resolve); residency-pinned secrets never replicated across borders (#50).

## I. Governance Controls
Uniform rotation policy (#64) across vaults; policy-consistency drift alerts; access ABAC-gated.

## J. Audit Controls
Federated access + replication anchored; per-vault access reconciled.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** broker over two regional vaults with WI routing.
**Phase 2 — Production:** policy consistency checker; access audit; health.
**Phase 3 — Scale:** replication of non-regional secrets; tenant vault isolation.
**Phase 4 — Enterprise:** Managed HSM federation; multi-region failover (#96).

## L. Test Strategy
Cross-tenant resolve denied; residency secret not replicated across border; WI-only access;
policy drift detected.

## M. Rollout Strategy
Two-vault broker → policy consistency → replication/isolation.

## N. Risk Analysis
Cross-tenant/residency leakage via federation — **HIGH**.

## O. Safer Alternative
Hard tenant + residency partitioning in the broker (deny cross-boundary by default); replication
allowlist only for explicitly non-regional secrets; WI-scoped access per vault.
