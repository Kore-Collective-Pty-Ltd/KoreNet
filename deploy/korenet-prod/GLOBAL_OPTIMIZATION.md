# Global Optimization

## Objective
Optimize KoreNet globally across regions and cluster classes for resilience, cost, and performance instead of treating every cluster as identical.

## Optimization goals
- keep mandatory control plane and edge workloads broadly available
- concentrate expensive heavy workloads where capacity and economics are best
- reduce duplicate regional cost when one larger regional instance is sufficient
- maintain resilience by avoiding single region dependence for critical workloads
- adapt placement as cluster pressure, latency, and cost signals change

## Global optimization model
1. ingest live cluster capacity, cost, and health signals
2. classify workloads by criticality and weight
3. decide regional placement targets
4. scale up preferred clusters and scale down non preferred clusters
5. keep policy and safety constraints in force
6. emit optimization decisions and audit events

## Workload categories
- edge critical: ingress, routing, identity edge, mandatory control plane
- region shared: blockchain nodes, analytics, simulation, heavy workers
- local stateless: APIs and light workers that should exist near demand
- burstable: workloads that can move or scale down aggressively under pressure

## Placement rules
- xs clusters: edge critical and selected light workloads only
- s clusters: light workloads plus constrained regional spillover only when needed
- m clusters: balanced local stateless and selected shared workloads
- l and xl clusters: primary homes for heavy regional workloads

## Optimization actions
- prefer l/xl clusters for heavy workloads and shared services
- reduce duplicate heavy services in smaller clusters when health and latency allow
- shift burstable workloads away from stressed or expensive clusters
- preserve at least one alternate regional target for critical shared workloads
- lower rollout concurrency globally when cross region error rate rises

## Constraints
- no mutable tags
- no unresolved secret refs
- no heavy workloads on xs without explicit override
- policy and admission controls remain authoritative even during optimization

## Definition of done
- placement decisions are signal driven across regions
- heavy workloads are intentionally concentrated, not blindly duplicated
- smaller clusters remain protected from expensive or unstable workload mixes
- optimization emits audit and status events to EventBus
