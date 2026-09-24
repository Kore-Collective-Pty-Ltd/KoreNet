# Adaptive Control

## Objective
Upgrade KoreNet from autonomous rollout to adaptive control so deployment, scaling, and placement respond to live signals instead of fixed assumptions.

## Adaptive loop
1. ingest live repo and Azure truth
2. hydrate desired state
3. validate policy
4. deploy canary wave
5. observe health, latency, error rate, secret sync, EventBus, Graph, and cost signals
6. classify signal state as stable, degraded, or critical
7. adapt by slowing rollout, pausing, rolling back, scaling, or rebalancing workloads
8. reconcile continuously through GitOps

## Required input signals
- pod readiness and restart rate
- ingress/API health and latency
- EventBus publish and subscribe failures
- Graph API error rate and throttling
- secret sync status
- cluster pressure signals such as CPU and memory saturation
- estimated cost anomaly signals
- drift severity

## Adaptive actions
- reduce rollout concurrency when degraded
- pause current wave when critical
- rollback current wave on sustained failure
- scale down non essential workloads on small clusters under pressure
- move heavy regional workloads toward l/xl clusters when capacity is constrained
- require explicit human override for policy bypass

## Required protections
- mutable tags remain blocked
- unresolved secret refs remain blocked
- heavy workloads remain blocked on xs unless explicitly overridden
- adaptive actions must emit audit events and rollout status events

## Definition of done
- rollout progression is signal driven
- concurrency is dynamically adjusted by health state
- workload placement can be reduced or constrained automatically on stressed small clusters
- GitOps reconciliation preserves desired state while allowing governed adaptive overrides
