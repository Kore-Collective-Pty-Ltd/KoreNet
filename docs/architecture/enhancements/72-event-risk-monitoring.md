# Rank 71 · #87 — Event Risk Monitoring

**TITLE:** Event Risk Monitoring
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.50

## A. Business Value
Watches event streams for risk signals in real time — volume anomalies, error-rate spikes,
unusual value flows, suspicious sequences — surfacing emerging operational/financial risk
before it materializes into loss.

## B. Technical Purpose
Stream-analytics over the event fabric computing risk indicators (rates, values, patterns) with
thresholds feeding the Dynamic Risk Engine (#5) and alerting.

## C. Architecture Design
- **Control plane:** stream risk analytics.
- **Data plane:** consumes event streams; computes indicators.
- **Observability:** risk indicator dashboards.
- **Security:** feeds threat detection (#66).

```mermaid
C4Component
  title Event Risk Monitoring
  ContainerQueue(sb,"Event streams","","")
  Container(sa,"Stream Analytics","","rates/values/patterns")
  Container(re,"Risk Engine (#5)","","consume indicators")
  Rel(sb,sa,"stream")
  Rel(sa,re,"indicators")
```

## D. Components
Stream analytics (windowed aggregations), indicator library, threshold config, alerting, risk
engine feed (#5), anomaly patterns.

## E. APIs
```
GET  /api/v1/eventrisk/indicators
GET  /api/v1/eventrisk/alerts
```

## F. Event Contracts
`korenet.eventrisk.indicator.v1`, `korenet.eventrisk.threshold.breach.v1` → mapped error topic.

## G. Data Models
```sql
CREATE TABLE risk.event_indicator (
  indicator TEXT, window_start TIMESTAMPTZ, window_end TIMESTAMPTZ, value NUMERIC,
  threshold NUMERIC, breached BOOLEAN, PRIMARY KEY(indicator, window_start));
```

## H. Security Controls
Indicators use metadata/aggregates (no raw PII); thresholds governed.

## I. Governance Controls
Thresholds are policy; breach severity routes appropriately; value-flow indicators use exact decimal.

## J. Audit Controls
Indicator history retained; breaches tracked; feeds risk scoring provenance.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** volume + error-rate indicators per topic with thresholds.
**Phase 2 — Production:** value-flow + sequence indicators; risk-engine feed (#5).
**Phase 3 — Scale:** anomaly patterns; threat feed (#66); dashboards.
**Phase 4 — Enterprise:** ML anomaly detection; predictive risk indicators.

## L. Test Strategy
Volume spike breaches threshold; value anomaly detected; indicators feed #5; exact-decimal
value aggregation.

## M. Rollout Strategy
Rate indicators → value/sequence → ML anomaly.

## N. Risk Analysis
Alert fatigue from noisy thresholds — **MEDIUM**.

## O. Safer Alternative
Baseline-relative thresholds (not fixed) with warm-up; severity tiering to reduce noise;
indicators advisory into #5 (which applies the hard controls), not directly blocking.
