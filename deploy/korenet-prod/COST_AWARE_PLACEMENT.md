# Cost Aware Workload Placement

## Objective
Prevent over provisioning and wasted spend while preserving performance.

## Principles
- do not run heavyweight workloads on small clusters unless required
- prefer regional consolidation for expensive workloads
- match replica count to cluster capacity

## Workload weights
- light: stateless APIs, edge routing, lightweight workers
- medium: core services, moderate CPU memory
- heavy: blockchain nodes, analytics, simulation, high IO

## Placement rules
- xs: light only (medium optional, heavy blocked)
- s: light plus limited medium
- m: light plus medium plus selective heavy
- l and xl: full workload support

## Scaling caps
- xs: max 2 replicas
- s: max 4 replicas
- m: max 8 replicas
- l: max 15 replicas
- xl: max 30 plus replicas

## Validation failures
- heavy workloads on xs without explicit override
- more replicas than nodes available
- duplicate heavy workloads across all regions when one regional instance suffices

## Optimization
- centralize blockchain nodes in large clusters
- share analytics pipelines regionally
- scale down idle workers in small clusters
