# Rank 13 · #2 — Central Governance Plane

**TITLE:** Central Governance Plane (unified governance control surface)
**PRIORITY:** P1.
**TIER:** T1 · **Composite:** 4.25

## A. Business Value
A single pane that unifies policy (#1/#21), identity (#7), approvals (#25), SoD (#28),
evidence (#41) and anchoring (#70) into one governed control surface with one API, one
audit stream, and one operator experience. Removes fragmentation across the 43-agent fleet.

## B. Technical Purpose
Aggregate the governance primitives behind a coherent façade (BFF + orchestration), exposing
governance state, control operations (gated), and a consolidated audit view.

## C. Architecture Design
- **Control plane:** dominant — the aggregation/orchestration layer.
- **Data plane:** read-through to underlying governance stores; writes via gated runbooks.
- **Governance/Compliance:** the unifying surface.
- **Observability:** consolidated governance telemetry.

```mermaid
C4Component
  title Central Governance Plane
  Container(bff,"Governance BFF",".NET","façade + orchestration")
  Container(pol,"Policy (#1/#21)","","")
  Container(idn,"Identity (#7)","","")
  Container(apr,"Approvals (#25)","","")
  Container(evd,"Evidence (#41)","","")
  Rel(bff,pol,"read/admin")
  Rel(bff,idn,"read/admin")
  Rel(bff,apr,"read/admin")
  Rel(bff,evd,"read")
```

## D. Components
Governance BFF, aggregation services, consolidated audit view, operator console (portal),
control-operation gateway (routes all writes through runbook-executor).

## E. APIs
```
GET  /api/v1/governance/overview          # posture snapshot across primitives
GET  /api/v1/governance/audit             # unified audit stream query
POST /api/v1/governance/control/{op}      # gated control op -> runbook
```

## F. Event Contracts
Consumes governance events; emits `korenet.governance.posture.changed.v1`.

## G. Data Models
No new primary store; a materialized read model:
```sql
CREATE MATERIALIZED VIEW governance.posture_snapshot AS
  SELECT now() AS as_of,
         (SELECT count(*) FROM governance.policy_bundle WHERE active) AS active_bundles,
         (SELECT count(*) FROM identity.agent WHERE state='active') AS active_agents,
         (SELECT count(*) FROM governance.approval_request WHERE state='open') AS open_approvals;
```

## H. Security Controls
All control ops gated + ABAC-authorized; read views ABAC-classified; no direct write path.

## I. Governance Controls
The plane cannot bypass any underlying gate; it only orchestrates them.

## J. Audit Controls
Unified audit query reads the append-only audit index (§5) + anchors (#70).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** read-only overview aggregating policy + identity + approvals.
**Phase 2 — Production:** unified audit query; control-op gateway (gated).
**Phase 3 — Scale:** operator console; posture-change events; refresh scheduling.
**Phase 4 — Enterprise:** tenant-scoped governance planes; cross-region posture roll-up.

## L. Test Strategy
Overview correctness vs source stores; control op cannot bypass runbook gate; ABAC on reads.

## M. Rollout Strategy
Read-only → control gateway → console.

## N. Risk Analysis
Becomes a high-value target (aggregates control) — **HIGH**.

## O. Safer Alternative
No write capability of its own — every mutation delegates to the already-gated primitive;
strict ABAC + JIT (#62) for console access.
