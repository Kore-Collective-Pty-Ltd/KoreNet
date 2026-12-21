# Rank 86 · #14 — Intent Graph Engine

**TITLE:** Intent Graph Engine
**PRIORITY:** P3.
**TIER:** T3 · **Composite:** 3.30

## A. Business Value
Models user/system intents and their relationships so the orchestrator understands *what* is
being asked (not just keywords), mapping intents to capabilities (#12) and workflows (#15).
Improves routing accuracy and reduces mis-handled requests.

## B. Technical Purpose
Maintain a graph of intents → sub-intents → required capabilities, with intent classification of
incoming requests and disambiguation.

## C. Architecture Design
- **Control plane:** intent graph + classifier.
- **Data plane:** request → intent → capability mapping.
- **Governance:** intent→capability respects authority.

```mermaid
C4Component
  title Intent Graph
  Container(cls,"Intent Classifier","","request -> intent")
  ContainerDb(g,"Intent Graph","","intents->caps")
  Container(cr,"Capability Routing (#12)","","fulfill")
  Rel(cls,g,"resolve")
  Rel(g,cr,"required capabilities")
```

## D. Components
Intent classifier (model, governed #45), intent graph, disambiguation prompts, capability
mapping (#12), confidence thresholds.

## E. APIs
```
POST /api/v1/intent/classify           # request -> {intent, confidence, capabilities}
GET  /api/v1/intent/graph
```

## F. Event Contracts
`korenet.intent.classified.v1`, `korenet.intent.ambiguous.v1`.

## G. Data Models
```sql
CREATE TABLE orchestration.intent (
  intent_id TEXT PRIMARY KEY, parent_id TEXT, required_capabilities TEXT[], authority_tier TEXT);
```

## H. Security Controls
Intent classification model governed (#45); low-confidence → clarify (not guess).

## I. Governance Controls
Intent→capability honours authority tier; money-intent always routes to gated path.

## J. Audit Controls
Classifications logged with confidence + model version.

## K. Implementation Steps (phased)
**Phase 1 — MVP:** intent taxonomy + rule/keyword classification.
**Phase 2 — Production:** model classifier (#45); capability mapping (#12); disambiguation.
**Phase 3 — Scale:** intent graph relationships; confidence-driven clarification.
**Phase 4 — Enterprise:** learned intents; multi-turn intent tracking.

## L. Test Strategy
Known request → correct intent; ambiguous → clarify; money-intent → gated path; low confidence
handled.

## M. Rollout Strategy
Rule-based → model → graph.

## N. Risk Analysis
Misclassified intent routes money work incorrectly — **MEDIUM/HIGH**.

## O. Safer Alternative
Low-confidence → human clarification (never guess on money-intent); intent→capability bounded by
authority tier; gated path is the destination for any financial intent regardless of confidence.
