# Rank 76 · #76 — Trusted Memory Zones

**TITLE:** Trusted Memory Zones
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.45

## A. Business Value
Segregates agent memory into trust/classification zones (public, internal, confidential,
regulated) with enforced isolation — so sensitive context never leaks into a lower-trust zone
or an unauthorized agent, and prompt-injection (#67) can't exfiltrate across zones.

## B. Technical Purpose
Zone-partitioned memory stores with ABAC-enforced read/write, classification tagging, and
cross-zone flow control (no write-down / read-up violations).

## C. Architecture Design
- **Control plane:** zone policy + memory broker.
- **Data plane:** partitioned memory stores per zone.
- **Security:** dominant — isolation + flow control.
- **Compliance:** data classification enforced in memory.

```mermaid
C4Component
  title Trusted Memory Zones
  Container(brk,"Memory Broker","","zone-aware R/W")
  ContainerDb(z1,"Public zone","","")
  ContainerDb(z2,"Confidential zone","","")
  ContainerDb(z3,"Regulated zone","","")
  Rel(brk,z1,"ABAC")
  Rel(brk,z2,"ABAC")
  Rel(brk,z3,"ABAC")
  Note right of brk: no write-down / read-up
```

## D. Components
Memory broker, zone stores (isolated), classification tagger, flow-control policy (Bell-LaPadula
style), cross-zone request auditor.

## E. APIs
```
POST /api/v1/memory/{zone}             # write (ABAC + classification)
GET  /api/v1/memory/{zone}/search      # read (zone-scoped)
```

## F. Event Contracts
`korenet.memory.zone.access.denied.v1` → `korenet-vault-errors`;
`korenet.memory.flow.violation.v1`.

## G. Data Models
```sql
CREATE TABLE knowledge.memory_entry (
  entry_id UUID PRIMARY KEY, zone TEXT, classification TEXT, owner_agent TEXT,
  content_ref TEXT, provenance_id UUID, created_at TIMESTAMPTZ);
```

## H. Security Controls
Zone isolation enforced (no cross-zone read/write without policy); no write-down (confidential →
public) or unauthorized read-up; tainted context (#67) can't write to trusted zones.

## I. Governance Controls
Classification mandatory on write; zone access ABAC-gated (#61); flow violations blocked + alerted.

## J. Audit Controls
Cross-zone access + violations anchored; zone data inventory auditable.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** two zones (internal/confidential) with ABAC read/write.
**Phase 2 — Production:** classification tagging; flow-control policy; violation alerts.
**Phase 3 — Scale:** regulated zone; provenance link (#74); injection-taint enforcement (#67).
**Phase 4 — Enterprise:** per-tenant zones; crypto-isolation per zone.

## L. Test Strategy
Cross-zone read denied; write-down blocked; tainted context can't write trusted zone;
classification enforced.

## M. Rollout Strategy
Two zones → full classification → tenant isolation.

## N. Risk Analysis
Sensitive memory leaking to lower zone / wrong agent — **HIGH**.

## O. Safer Alternative
Deny-by-default cross-zone; classification required (no default "public"); flow control enforced
at the broker independent of agent logic.
