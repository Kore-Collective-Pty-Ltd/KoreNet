# Fabric capacity pause/resume procedure

Capacity: `korenetfabric01` (F2, resource group `korenetprod-southafricanorth`,
subscription-scope ARM resource `Microsoft.Fabric/capacities`).

**Billing rule:** F2 bills per hour whenever state is `Active`. State `Paused`
stops billing. There is no data loss either way - capacity state does not touch
workspace content. Resume takes seconds to minutes.

**Current posture (2026-12-13):** PAUSED. Per gap G-P1-009 the substrate carries
no pipelines, warehouses or data, so there is nothing to schedule around. When
real Fabric workloads exist, tie resume/suspend to their scheduling as below.

## Before any Fabric work (pipelines, warehouse, Power BI refresh)

```bash
az rest --method post --url \
 "https://management.azure.com/subscriptions/<sub>/resourceGroups/korenetprod-southafricanorth/providers/Microsoft.Fabric/capacities/korenetfabric01/resume?api-version=2023-11-01"
```

Verify `properties.state == Active` before starting dependent work.

## After work completes

```bash
az rest --method post --url \
 "https://management.azure.com/subscriptions/<sub>/resourceGroups/korenetprod-southafricanorth/providers/Microsoft.Fabric/capacities/korenetfabric01/suspend?api-version=2023-11-01"
```

Verify `properties.state == Paused`.

## Rules

1. Never suspend mid-pipeline: check for running jobs first. While no pipelines
   exist (G-P1-009) this check is vacuous; once they do, the scheduler that
   triggers the pipeline owns the resume, and the pipeline's completion step
   owns the suspend.
2. If a pipeline or refresh fails with capacity errors, first check whether the
   capacity is Paused - that is the expected failure mode of this procedure.
3. Suspend is idempotent and safe to re-run (e.g. from a nightly hygiene job).

## Optional automation

A nightly automation job may re-assert `suspend` defensively (idempotent).
Resume must remain demand-driven by the workload scheduler - never time-based -
or the capacity bills for hours nobody uses.
