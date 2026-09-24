# Rank 97 · #98 — Platform Cost Intelligence

**TITLE:** Platform Cost Intelligence
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.00

## A. Business Value
Full visibility + attribution of platform cost (compute, LLM tokens, data, egress) by service/
agent/tenant/deal — with budgets, anomaly alerts, and optimization recommendations. Controls
the significant cost of an AI-native financial platform.

## B. Technical Purpose
Ingest Azure Cost Management + LLM token metrics (#53), attribute by tags/correlationId, enforce
budgets, and surface optimization opportunities.

## C. Architecture Design
- **Control plane:** cost intelligence service.
- **Data plane:** cost + usage ingestion + attribution.
- **Observability:** cost dashboards + budget alerts.

```mermaid
C4Component
  title Cost Intelligence
  Container(cm,"Azure Cost Mgmt","","infra cost")
  Container(tok,"Token metrics (#53)","","LLM cost")
  Container(ci,"Cost Intelligence","","attribute + budget")
  Container(dash,"Cost Dashboards","","")
  Rel(cm,ci,"cost")
  Rel(tok,ci,"tokens")
  Rel(ci,dash,"render")
```

## D. Components
Cost ingestor (Azure Cost Mgmt + token metrics #53), attribution engine (tags/correlationId),
budget manager, anomaly detector, optimization recommender.

## E. APIs
```
GET  /api/v1/cost/attribution?by=service|agent|tenant|deal
GET  /api/v1/cost/budgets
POST /api/v1/cost/budgets               # set budget + alert threshold
```

## F. Event Contracts
`korenet.cost.budget.breach.v1`, `korenet.cost.anomaly.v1`.

## G. Data Models
```sql
CREATE TABLE ops.cost_attribution (
  period TEXT, dimension TEXT, key TEXT, cost NUMERIC(38,4), tokens BIGINT,
  PRIMARY KEY(period, dimension, key));
CREATE TABLE ops.cost_budget (
  budget_id UUID PRIMARY KEY, scope TEXT, amount NUMERIC(38,4), alert_pct INT);
```
Cost uses exact decimal.

## H. Security Controls
Cost data access ABAC-scoped; no sensitive workload detail exposed; tenant cost isolation.

## I. Governance Controls
Budgets governed; breach alerts (advisory — never auto-kill a financial workload for cost);
token budgets per agent (#69 spend ceiling linkage).

## J. Audit Controls
Cost attribution + budget events retained; optimization actions tracked.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** infra cost ingestion + service attribution.
**Phase 2 — Production:** token cost (#53); agent/tenant attribution; budgets + alerts.
**Phase 3 — Scale:** deal-level attribution; anomaly detection; recommendations.
**Phase 4 — Enterprise:** predictive cost; automated (advisory) rightsizing; showback/chargeback.

## L. Test Strategy
Cost attributed correctly; budget breach alerts; token cost accurate; tenant isolation;
exact-decimal cost.

## M. Rollout Strategy
Infra → tokens → deal-level.

## N. Risk Analysis
Cost-driven action degrades a financial service — **MEDIUM**.

## O. Safer Alternative
Cost controls are advisory/alert-only for financial workloads (never auto-throttle settlement);
agent token ceilings enforced via boundaries (#69), not by killing in-flight work.
