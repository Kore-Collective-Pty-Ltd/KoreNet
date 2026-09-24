# Rank 47 · #83 — Domain Event Registry

**TITLE:** Domain Event Registry
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.75

## A. Business Value
Organizes events by bounded domain (payment, settlement, compliance, governance, identity) with
clear ownership, naming standards, and lifecycle — preventing event sprawl and enforcing
domain-driven consistency across the fleet.

## B. Technical Purpose
Authoritative registry of domains, their owned event types, naming conventions
(`korenet.<domain>.<name>.v<n>`), and lifecycle states (proposed/active/deprecated).

## C. Architecture Design
- **Control plane:** domain registry.
- **Data plane:** consulted by schema registry (#84) + catalog (#82).
- **Governance:** enforces naming + ownership.
- **Observability:** per-domain event inventory.

```mermaid
C4Component
  title Domain Event Registry
  ContainerDb(dr,"Domain Registry","PG","domains + owners + naming")
  Container(sr,"Schema Registry (#84)","","validates naming/domain")
  Container(cat,"Catalog (#82)","","groups by domain")
  Rel(sr,dr,"validate domain+name")
  Rel(cat,dr,"group")
```

## D. Components
Domain registry, naming validator, ownership assignments, lifecycle manager
(proposed→active→deprecated), deprecation policy.

## E. APIs
```
GET  /api/v1/domains
POST /api/v1/domains/{domain}/events      # propose event type (gated by owner)
POST /api/v1/domains/{domain}/events/{type}/deprecate
```

## F. Event Contracts
`korenet.domain.event.proposed.v1`, `korenet.domain.event.deprecated.v1`.

## G. Data Models
```sql
CREATE TABLE eventing.domain (
  domain TEXT PRIMARY KEY, owner_team TEXT, naming_prefix TEXT);
CREATE TABLE eventing.domain_event (
  event_type TEXT PRIMARY KEY, domain TEXT, lifecycle TEXT CHECK (lifecycle IN ('proposed','active','deprecated')),
  owner_sub TEXT, deprecate_after DATE);
```

## H. Security Controls
Event proposal gated to domain owner; naming enforced (rejects off-standard names).

## I. Governance Controls
Schema registration (#84) rejects events not registered to a domain with valid naming;
deprecation requires migration plan + consumer notice.

## J. Audit Controls
Lifecycle changes anchored; deprecation timeline tracked.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** domain + naming registry; validate at schema registration.
**Phase 2 — Production:** ownership + proposal workflow; lifecycle states.
**Phase 3 — Scale:** deprecation policy + consumer notice; catalog grouping (#82).
**Phase 4 — Enterprise:** domain SLAs; cross-domain contract testing.

## L. Test Strategy
Off-standard name rejected; event without domain rejected at #84; deprecation notifies
consumers; owner-only proposal.

## M. Rollout Strategy
Naming enforcement → ownership → lifecycle/deprecation.

## N. Risk Analysis
Rigid governance slows legitimate new events — **LOW/MEDIUM**.

## O. Safer Alternative
Lightweight self-service proposal within a domain (owner approves) to avoid central
bottleneck; deprecation always keeps a grace window with consumer migration tracking.
