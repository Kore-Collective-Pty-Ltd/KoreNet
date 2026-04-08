# GitOps Reconciler Integration

## Recommended
- Argo CD or Flux

## Role
- continuously enforce desired state from hydrated values
- detect drift between cluster state and desired state
- revert unauthorized manual changes

## Integration points
- source: hydrated values.yaml and umbrella chart
- sync: automatic with health checks
- rollback: driven by Git state or orchestrator signals

## Critical
GitOps is not optional in autonomous mode. It is the mechanism that keeps reality aligned with intent.
