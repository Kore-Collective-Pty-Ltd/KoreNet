# Rank 44 · #10 — Agent Trust Scoring

**TITLE:** Agent Trust Scoring
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.75

## A. Business Value
A dynamic trust score per agent (based on attestation history, error rate, anomaly flags #68,
policy-deny rate, incident involvement) that adjusts how much autonomy an agent is granted —
high-trust agents move faster, low-trust agents get tighter gates.

## B. Technical Purpose
Continuously compute agent trust from behavioural + integrity signals, feeding ABAC (#61),
risk (#5), and permission decisions.

## C. Architecture Design
- **Control plane:** trust scoring service.
- **Data plane:** signal ingestion → score; consumed by authz.
- **Security:** low trust tightens controls (never loosens hard floors).
- **Observability:** trust trend per agent.

```mermaid
C4Component
  title Agent Trust Scoring
  Container(ts,"Trust Scorer","","score = f(signals)")
  Container(sig,"Signals","","attestation/errors/anomalies/denies")
  Container(cons,"Consumers","","#61/#5 gating")
  Rel(sig,ts,"ingest")
  Rel(cons,ts,"trust(agentId)")
```

## D. Components
Trust scorer, signal collectors (attestation #7, tool abuse #68, policy denies #21, incidents
#66), score store, decay model, consumer hooks.

## E. APIs
```
GET  /api/v1/agents/{id}/trust      # score + contributing signals
```

## F. Event Contracts
`korenet.agent.trust.changed.v1`, `korenet.agent.trust.degraded.v1` (crosses threshold).

## G. Data Models
```sql
CREATE TABLE identity.agent_trust (
  agent_id TEXT PRIMARY KEY, score NUMERIC, band TEXT, signals JSONB, updated_at TIMESTAMPTZ);
```

## H. Security Controls
Trust can only tighten controls beyond the permission boundary floor (#69), never grant beyond it.

## I. Governance Controls
Trust bands → autonomy policy is gated; degradation auto-tightens gates + alerts.

## J. Audit Controls
Score changes anchored; trust degradation triggers review.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** score from attestation success + policy-deny rate.
**Phase 2 — Production:** anomaly (#68) + incident signals; band→gating in #5/#61.
**Phase 3 — Scale:** decay/recovery model; trust dashboards; fleet-wide.
**Phase 4 — Enterprise:** peer-trust graph; tenant trust baselines.

## L. Test Strategy
Repeated denies lower score; low trust raises required approvals; trust never grants beyond
boundary; recovery over time.

## M. Rollout Strategy
Advisory score → gating on non-money → money-path gating influence.

## N. Risk Analysis
Trust gaming (agent behaves to inflate score) — **MEDIUM**.

## O. Safer Alternative
Trust only *raises* controls; hard boundaries (#69) + gates (#27) independent of trust;
integrity signals weighted over volume signals to resist gaming.
