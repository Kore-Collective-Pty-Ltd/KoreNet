# Rank 56 · #60 — Fleet Health Monitoring

**TITLE:** Fleet Health Monitoring
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.65

## A. Business Value
Real-time health of all 43+ agents + services (heartbeats, error rates, SLA, dependency
status) in one view — catch degradation before it becomes an incident. Builds on the existing
`agent.heartbeat` / `sentinel-events` fabric.

## B. Technical Purpose
Aggregate heartbeats (HTTP + bus), health probes, error-topic rates, and SLA metrics into a
fleet health model with alerting and status derivation.

## C. Architecture Design
- **Control plane:** health aggregator.
- **Data plane:** heartbeat + probe + error-rate ingestion.
- **Observability:** dominant.
- **Reliability:** early degradation detection → self-healing (#95).

```mermaid
C4Component
  title Fleet Health
  ContainerQueue(sb,"sentinel-events","","agent.heartbeat")
  Container(agg,"Health Aggregator","","status derivation")
  Container(probe,"Health Probes","","/health endpoints")
  Container(dash,"Fleet Dashboard","","status")
  Rel(sb,agg,"heartbeats")
  Rel(probe,agg,"probe results")
  Rel(agg,dash,"status")
```

## D. Components
Health aggregator (consumes `korenet_getAgentHeartbeats` + bus), probe scheduler, status
model (healthy/degraded/down), alerting, self-healing trigger (#95).

## E. APIs
```
GET  /api/v1/fleet/health                # all agents/services status
GET  /api/v1/fleet/health/{id}           # detail + history
```

## F. Event Contracts
Consumes `agent.heartbeat`; emits `korenet.fleet.health.degraded.v1`,
`korenet.fleet.health.recovered.v1`.

## G. Data Models
```sql
CREATE TABLE observability.fleet_health (
  entity_id TEXT PRIMARY KEY, status TEXT, last_heartbeat TIMESTAMPTZ,
  error_rate NUMERIC, sla_status TEXT, updated_at TIMESTAMPTZ);
```

## H. Security Controls
Heartbeats LICK-verified (per AGENTS.md); malformed/too-old heartbeats dead-lettered.

## I. Governance Controls
Status thresholds are policy; degradation escalation path defined (#39).

## J. Audit Controls
Health transitions logged; heartbeat gaps tracked; feeds self-healing decisions (#95).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** consume heartbeats + derive up/down status; basic dashboard.
**Phase 2 — Production:** health probes; error-rate + SLA integration; alerting.
**Phase 3 — Scale:** degradation prediction; self-healing trigger (#95); history.
**Phase 4 — Enterprise:** multi-region fleet view; dependency health graph.

## L. Test Strategy
Missing heartbeat → degraded/down; probe failure reflected; recovery detected; malformed
heartbeat dead-lettered (not crash).

## M. Rollout Strategy
Heartbeat status → probes/SLA → prediction.

## N. Risk Analysis
False "healthy" masks a real outage — **MEDIUM/HIGH**.

## O. Safer Alternative
Multi-signal health (heartbeat AND probe AND error-rate) — a single positive signal never
overrides negative ones; stale heartbeat treated as unknown/degraded, not healthy.
