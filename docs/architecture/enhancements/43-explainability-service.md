# Rank 42 · #44 — Explainability Service

**TITLE:** Decision Explainability Service
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.80

## A. Business Value
Every automated/AI decision (risk score, compliance verdict, routing, screening) comes with a
human-readable, faithful explanation of *why* — required for GDPR Art. 22, model governance,
dispute handling, and regulator trust.

## B. Technical Purpose
Generate and store faithful explanations (contributing factors, rule paths, feature
attributions) tied to each decision, retrievable on demand and attached to evidence.

## C. Architecture Design
- **Control plane:** explanation generator.
- **Data plane:** reads decision inputs + model/rule metadata.
- **Compliance:** dominant.
- **Observability:** explanation coverage metric.

```mermaid
C4Component
  title Explainability
  Container(exp,"Explanation Generator","","factors/rule-path/attribution")
  Container(dec,"Decision sources","","#5/#23/#33/#34")
  ContainerDb(store,"Explanation Store","PG","per-decision explanation")
  Rel(dec,exp,"decision + inputs")
  Rel(exp,store,"persist")
```

## D. Components
Explanation generator (rule-trace for OPA decisions; SHAP-style attribution for ML),
explanation store, renderer (human-readable), evidence attachment.

## E. APIs
```
GET  /api/v1/explain/{decisionId}       # explanation
POST /api/v1/explain/generate           # (re)generate for a decision
```

## F. Event Contracts
`korenet.decision.explained.v1`.

## G. Data Models
```sql
CREATE TABLE governance.decision_explanation (
  decision_id UUID PRIMARY KEY, decision_type TEXT, factors JSONB, rule_path JSONB,
  attributions JSONB, model_version TEXT, generated_at TIMESTAMPTZ);
```

## H. Security Controls
Explanations classified same as the decision; no PII leakage beyond the subject's own data.

## I. Governance Controls
Explanations must be faithful (validated against the actual decision path), not post-hoc
rationalizations; coverage SLO on high-impact decisions.

## J. Audit Controls
Explanation anchored with the decision; retrievable via Compliance Audit API (#43).

## K. Implementation Steps (phased)
**Phase 1 — MVP:** rule-trace explanations for OPA policy decisions (#21).
**Phase 2 — Production:** risk-score factor explanations (#5); compliance-verdict reasons (#23).
**Phase 3 — Scale:** ML attributions (screening/rating); coverage metric; renderer.
**Phase 4 — Enterprise:** subject-facing explanation portal; counterfactual explanations.

## L. Test Strategy
Explanation matches actual decision path (faithfulness test); coverage on required decision
types; classification honoured.

## M. Rollout Strategy
Rule-based decisions → risk/compliance → ML decisions.

## N. Risk Analysis
Misleading (unfaithful) explanation creates false assurance — **MEDIUM/HIGH**.

## O. Safer Alternative
Derive explanations from the real decision trace (OPA decision log / model internals), not a
separate narrative model; flag low-confidence attributions rather than fabricating certainty.
