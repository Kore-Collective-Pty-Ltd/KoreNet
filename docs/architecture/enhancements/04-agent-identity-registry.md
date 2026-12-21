# Rank 03 · #7 — Agent Identity Registry

**TITLE:** Fleet Agent Identity Registry & Attestation
**PRIORITY:** P0.
**TIER:** T0 · **Composite:** 4.55

## A. Business Value
Authoritative registry of all 43+ agents' identities, capabilities, tiers, cert
thumbprints and tool grants — the subject database for ABAC (#61) and Policy-as-Code (#21).
Eliminates agent impersonation; single place to grant/revoke tool access.

## B. Technical Purpose
Bind each agent to a Workload Identity, per-agent LICK key reference, JWT claims, mTLS cert
thumbprint, and declared tool grants; expose runtime attestation.

## C. Architecture Design
- **Control plane:** registry service + DB (subject-of-truth for authz).
- **Data plane:** authz resolves subject attributes here (Redis-cached, signed snapshot).
- **Governance/Security:** revocation propagates to all PDPs (fail-closed).
- **Compliance:** tool-grant changes audited + anchored.
- **Observability:** attestation-failure metric → `sentinel-events`.

```mermaid
C4Component
  title Agent Identity Registry
  Container(reg,"Registry API",".NET","Identity + capabilities + grants")
  ContainerDb(db,"Identity DB","Postgres","agent, agent_tool_grant")
  Container(crl,"CRL Publisher","","Revocation to PDPs + mesh")
  Container(sync,"YAML Sync","","service-inventory.option3.yaml")
  Rel(sync,db,"reconcile / drift alert")
  Rel(reg,db,"CRUD")
  Rel(reg,crl,"revoke -> CRL")
```

## D. Components
Registry API, attestation verifier (JWT + cert + LICK), CRL publisher, sync/drift detector
from `config/fleet/quantum-sovereign-mesh-topology.option3.yaml`.

## E. APIs
```
GET  /api/v1/agents/{id}                     # identity + capabilities + tier
POST /api/v1/agents/{id}/attest              # verify cert + LICK + JWT
POST /api/v1/agents/{id}/revoke              # gated (runbook) -> pushes to CRL
GET  /api/v1/agents?capability=eventbus.receive
```

## F. Event Contracts
`korenet.agent.registered.v1`, `korenet.agent.revoked.v1`,
`korenet.agent.attestation.failed.v1` → `sentinel-events` + `korenet-vault-errors` on failure.

## G. Data Models
```sql
CREATE SCHEMA IF NOT EXISTS identity;
CREATE TABLE identity.agent (
  agent_id TEXT PRIMARY KEY, display_name TEXT, tier TEXT NOT NULL,
  jwt_sub TEXT NOT NULL, cert_thumbprint TEXT NOT NULL, lick_key_ref TEXT NOT NULL,
  authority TEXT, state TEXT CHECK (state IN ('active','suspended','revoked')));
CREATE TABLE identity.agent_tool_grant (
  agent_id TEXT, tool TEXT, access TEXT CHECK (access IN ('READ','WRITE')),
  gated BOOLEAN, granted_by TEXT, granted_at TIMESTAMPTZ, PRIMARY KEY(agent_id,tool));
```

## H. Security Controls
Cert thumbprints pinned; revocation fail-closed (unknown/revoked agent → deny everywhere).

## I. Governance Controls
Tool-grant changes require approval (#25) + audit anchor; must reconcile with YAML
source-of-truth and alert on drift.

## J. Audit Controls
Every register/revoke/grant LICK-anchored; attestation failures logged with correlationId.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** schema + read-only registry mirroring the fleet YAML.
**Phase 2 — Production:** importer + attestation endpoint enforced (JWT+cert+LICK).
**Phase 3 — Scale:** CRL publisher → PDP + mesh; dynamic tool grants; drift detector.
**Phase 4 — Enterprise:** multi-tenant agent scoping; per-tenant grant overlays.

## L. Test Strategy
Attestation with wrong thumbprint → fail; revoked agent → all authz deny; YAML/DB drift
detection unit tests.

## M. Rollout Strategy
Read-only mirror → attestation enforced (shadow → block) → dynamic grants.

## N. Risk Analysis
Registry outage → agents can't attest → fleet halt — **HIGH**.

## O. Safer Alternative
Read-replica + Redis signed-snapshot cache; attestation uses cached CRL with max-staleness;
money paths fail-closed, observability paths degrade-open with alert.
