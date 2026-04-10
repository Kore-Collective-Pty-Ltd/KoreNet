# Canary and Blast-Radius Rollout Policy

## Objective
Make rollout progression explicit and safe across asymmetric clusters.

## Deployment waves
1. `xs-canary`: one very small or low-risk cluster only
2. `s-canary`: one small cluster
3. `m-wave`: medium clusters in limited concurrency
4. `l-wave`: large clusters
5. `xl-wave`: very large clusters / full regional footprint

## Rules
- never deploy all clusters in parallel
- always begin with the lowest-risk class canary for control-plane changes
- heavyweight blockchain / analytics workloads must start in a non-xs canary unless specifically designed for xs
- stop wave progression on validation failure, readiness failure, error budget breach, or cost anomaly

## Per-class concurrency defaults
- xs: 1
- s: 1
- m: 2
- l: 3
- xl: 5

## Health gates
Each wave must verify:
- helm upgrade success
- pod readiness
- ingress health where applicable
- EventBus connectivity
- Graph connectivity for graph-enabled services
- external secret sync success

## Rollback guidance
- rollback only the failing wave first
- preserve successful lower-risk waves unless fault is systemic
- emit incident metadata identifying cluster class, region, and workload set
