# Rank 43 · #45 — Model Accountability Records

**TITLE:** Model Accountability Records (AI model cards + provenance)
**PRIORITY:** P2.
**TIER:** T2 · **Composite:** 3.75

## A. Business Value
An immutable record for every model/prompt/ruleset version used in a decision — training data
lineage, evaluation results, approver, deployment window. Satisfies EU AI Act / model-risk
governance and lets you prove which model made which decision.

## B. Technical Purpose
Register model artifacts with versioned metadata (card, eval metrics, approvals) and bind every
decision (via #37 GenAI instrumentation) to the exact model version, anchored (#70).

## C. Architecture Design
- **Control plane:** model registry (MLflow-backed via LiVinci Codex).
- **Data plane:** model-version binding on decisions.
- **Compliance:** dominant.
- **Observability:** model performance + drift over time.

```mermaid
C4Component
  title Model Accountability
  Container(reg,"Model Registry","MLflow","versions + cards + evals")
  Container(dec,"Decisions","","#5/#33/#34")
  ContainerDb(rec,"Accountability Store","PG","model->decision binding")
  Rel(dec,rec,"model_version")
  Rel(reg,rec,"card + eval + approval")
```

## D. Components
Model registry (MLflow), model-card generator, evaluation-result recorder, deployment-approval
gate, decision-binding index.

## E. APIs
```
POST /api/v1/models                       # register version (card + evals)
POST /api/v1/models/{id}/approve           # gated deployment approval
GET  /api/v1/models/{id}                    # card + evals + approvals
GET  /api/v1/models/decisions?modelVersion=..
```

## F. Event Contracts
`korenet.model.registered.v1`, `korenet.model.approved.v1`, `korenet.model.retired.v1`.

## G. Data Models
```sql
CREATE TABLE governance.model_version (
  model_id TEXT, version TEXT, card JSONB, eval_metrics JSONB, training_data_lineage JSONB,
  approved_by TEXT, deployed_from TIMESTAMPTZ, retired_at TIMESTAMPTZ, PRIMARY KEY(model_id, version));
```

## H. Security Controls
Model artifacts signed; cards immutable per version; deployment gated (#25).

## I. Governance Controls
No model serves production without a card + passing evals + approval; version binding mandatory
on every AI decision.

## J. Audit Controls
Card + evals + approvals + decision bindings anchored; drift monitored → re-eval trigger.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** model registry + card + version binding for risk model (#5).
**Phase 2 — Production:** eval recording; gated deployment approval.
**Phase 3 — Scale:** all AI decisions bound; drift monitoring + re-eval; retirement.
**Phase 4 — Enterprise:** continuous eval (Foundry); training-data lineage (#74); AI-Act reporting.

## L. Test Strategy
Decision carries correct model version; unapproved model cannot serve; card retrievable;
drift triggers re-eval.

## M. Rollout Strategy
One model → all models via mandatory registration gate.

## N. Risk Analysis
Unregistered/unapproved model in production — **HIGH**.

## O. Safer Alternative
Serving layer refuses any model version not present + approved in the registry (fail-closed);
version binding enforced at inference, not optional logging.
