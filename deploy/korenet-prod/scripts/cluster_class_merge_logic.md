# Orchestrator Merge Logic (Cluster Classes)

The orchestrator must merge values in this exact order:

1. master values.yaml
2. class overlay (values/classes/<clusterClass>.yaml)
3. cluster overlay (values/clusters/<cluster>.yaml)

## Enforcement logic
Before deploying a service to a cluster:
- check service.allowedClusterClasses
- check service.minimumClusterClass
- check workloadPolicy for cluster class

If violation:
- skip deployment OR fail (configurable)

## Critical
This is not optional. Without this, small clusters will be overloaded.
