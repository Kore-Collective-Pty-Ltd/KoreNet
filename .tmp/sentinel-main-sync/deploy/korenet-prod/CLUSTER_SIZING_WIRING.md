# Cluster Size-Aware Wiring

## Problem
Not all clusters are the same size. Some are very small and must not receive the same workload mix, replicas, HPA ceilings, or rollout concurrency as larger clusters.

## Required model
Introduce explicit cluster classes:
- `xs` = very small
- `s` = small
- `m` = medium
- `l` = large
- `xl` = very large

## Required wiring

### Inventory
Every cluster entry must include:
- `clusterClass`
- `maxRolloutConcurrency`
- `workloadProfile`

### Overlay order
The orchestrator must merge in this order:
1. master values
2. class overlay (`values/classes/<clusterClass>.yaml`)
3. cluster overlay (`values/clusters/<cluster>.yaml`)

### Workload placement controls
Every service should support:
- `allowedClusterClasses`
- `minimumClusterClass`
- `deployOnSmallClusters`
- `workloadWeight` (`light`, `medium`, `heavy`)

### Enforcement
For `xs` clusters:
- deploy only mandatory edge/control-plane/light workloads by default
- block heavyweight blockchain, analytics, and non-essential workers unless explicitly allowlisted
- use lower replicas and tighter HPA ceilings
- rollout concurrency must be 1

For `s` clusters:
- limited broader workload set
- modest replicas/HPA

For `m/l/xl` clusters:
- progressively enable broader workload packs and capacity

## Definition of done additions
- no heavyweight service can land on `xs` by accident
- class overlays exist for `xs/s/m/l/xl`
- orchestrator merges class overlays before cluster overlays
- dry-run reflects size-aware placement and scale decisions
