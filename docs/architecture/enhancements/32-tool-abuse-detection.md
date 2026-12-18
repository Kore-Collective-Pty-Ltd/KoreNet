# Rank 31 · #68 — Tool Abuse Detection

**TITLE:** Tool Abuse Detection
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.90

## A. Business Value
Detects agents misusing their granted tools — abnormal call volumes, out-of-pattern
sequences, data-exfiltration-shaped access — before harm occurs. Complements permission
boundaries (#69) with behavioural detection.

## B. Technical Purpose
Baseline each agent's normal tool-usage profile and flag deviations (rate spikes, unusual tool
combinations, bulk data pulls), feeding risk (#5) and Sentinel.

## C. Architecture Design
- **Control plane:** behaviour analytics service.
- **Data plane:** tool-call telemetry stream → scoring.
- **Security:** dominant.
- **Observability:** per-agent usage baselines + anomaly feed.

```mermaid
C4Component
  title Tool Abuse Detection
  Container(tap,"Tool Telemetry","","every tool call")
  Container(base,"Baseline Model","","per-agent profile")
  Container(det,"Anomaly Detector","","deviation score")
  Rel(tap,det,"stream")
  Rel(det,base,"compare")
```

## D. Components
Tool-call telemetry tap, per-agent baseline builder, anomaly detector, response actions
(throttle/quarantine via boundaries #69), Sentinel integration.

## E. APIs
```
GET  /api/v1/toolabuse/baseline/{agentId}
GET  /api/v1/toolabuse/anomalies?agentId=..
```

## F. Event Contracts
`korenet.security.tool_abuse.detected.v1` → `korenet-vault-errors` + Sentinel.

## G. Data Models
```sql
CREATE TABLE security.tool_usage_baseline (
  agent_id TEXT, tool TEXT, mean_rate NUMERIC, stddev NUMERIC, typical_sequences JSONB,
  updated_at TIMESTAMPTZ, PRIMARY KEY(agent_id, tool));
CREATE TABLE security.tool_anomaly (
  anomaly_id UUID PRIMARY KEY, agent_id TEXT, tool TEXT, score NUMERIC, detail JSONB,
  detected_at TIMESTAMPTZ);
```

## H. Security Controls
Response actions bounded by permission boundaries (#69); quarantine is reversible + gated.

## I. Governance Controls
Detection thresholds are policy; auto-throttle allowed, auto-quarantine of an agent requires alert + review.

## J. Audit Controls
Anomalies + responses anchored; baselines versioned.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** rate-based anomaly on tool calls for high-privilege agents.
**Phase 2 — Production:** sequence/combination baselines; anomaly feed to risk (#5).
**Phase 3 — Scale:** fleet-wide baselines; auto-throttle response; Sentinel wiring.
**Phase 4 — Enterprise:** ML behavioural models; cross-agent campaign detection.

## L. Test Strategy
Rate spike detected; exfil-shaped bulk pull flagged; benign burst not false-positived beyond
bound; throttle response within boundary.

## M. Rollout Strategy
Detect-and-alert → auto-throttle → gated quarantine.

## N. Risk Analysis
False positive throttles a legitimate agent mid-task — **MEDIUM**.

## O. Safer Alternative
Throttle (reversible) before quarantine; quarantine always alerts + is gated; baselines require
minimum learning window before enforcement.
