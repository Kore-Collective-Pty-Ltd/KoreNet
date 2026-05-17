# Closed Loop GitOps and Remediation

## Objective
Complete the autonomous deployment loop so KoreNet can reconcile, detect drift, pause rollout on anomalies, and recover in a governed way.

## Closed loop
1. ingest live repo and Azure truth
2. hydrate desired state
3. validate desired state with strict policy
4. apply canary wave
5. observe health, cost, secret sync, EventBus, and Graph signals
6. promote or rollback automatically
7. reconcile drift continuously through GitOps
8. emit audit and incident artifacts

## Required capabilities
- GitOps reconciler such as Argo CD or Flux
- EventBus rollout status topics
- drift detection between hydrated values and live cluster state
- rollback artifact generation
- explicit human override path for policy bypass

## Signals that must pause rollout
- policy violation
- pod readiness failure
- ingress health failure
- secret sync failure
- EventBus connectivity failure
- Graph connectivity failure
- cost anomaly
- drift severity above threshold

## Signals that must trigger remediation
- single service crash loop in current wave
- transient secret sync failure
- failed canary due to temporary dependency outage

## Non negotiable
- mutable tags remain blocked
- unresolved secret refs remain blocked
- heavy workloads remain blocked on xs without explicit override
- reconciliation must converge to hydrated truth, not ad hoc manual changes
