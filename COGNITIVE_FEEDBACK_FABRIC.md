# COGNITIVE FEEDBACK FABRIC

**Spec §46–§56, §72, §77–§79.**

## The two planes (§47)

| Plane | Contents |
|---|---|
| TRUTH | observed, evidenced, corroborated — `TruthClassification.Authoritative/Observed/Corroborated/Correlated/Contradicted` |
| COGNITIVE | predicted, inferred, suspected, recommended — `Predicted/Inferred` only |

`CognitiveInferenceClassifier` enforces the boundary: `Sanitise` clamps any
assessment trying to claim a truth-plane classification down to `PREDICTED`;
`MayPromoteToAuthoritative` requires independent evidence — AI output can never
become authoritative by reclassification.

## Components (`src/KoreNet.Qgm/Cognitive/`)

| Spec | Component | What it does |
|---|---|---|
| §48 | `ConvergencePredictor` | likely next convergence state + missing evidence (PREDICTED) |
| §48/§51 | `ObservationPlanner` | next most informative AUTHORISED observation query |
| §52 | `EntanglementAnomalyDetector` | baseline-pattern departure → `KRPT.ENTANGLEMENT.ANOMALY` |
| §48 | `TopologyAnomalyDetector` | observed path ≠ intended path on a plane |
| §53 | `TrustRiskModel` | advisory 0–1 risk score; influences verification, never overrides rules |
| §55 | `EvidenceGapDetector` | missing §26 evidence legs → `KRPT.COGNITION.EVIDENCE_GAP_DETECTED` |
| §56 | `AdaptiveRoutingModel` | picks among already-authorised routes (reliability, latency) |
| §79 | `PolicyRecommendationEngine` | advisory; `RequiresGovernanceReview` always true |
| §77 | `ModelGovernanceRegistry` | modelId/version/training class/purpose/approval state/drift |
| §78 | `ModelDriftMonitor` | rolling-mean drift detection; never auto-retrains |

`KoreCognitiveFeedbackFabric` is the facade; all assessments are stored per-KoreID
via `Record` (sanitised) and surface in `QgmCommandCenter` views.

## Fast loop (§49)

new observation → state change → cognitive assessment → policy check → bounded
adaptive response (re-observe, step-up auth, switch authorised route, request
re-attestation, freeze convergence, raise anomaly) → convergence re-evaluation.

## Slow loop (§50)

historical evidence → pattern learning → recommendations → **governance review** →
approved change. ML never silently changes constitutional or sovereign boundaries —
policy recommendations are `KRPT.COGNITION.POLICY_RECOMMENDATION` advisories only.
