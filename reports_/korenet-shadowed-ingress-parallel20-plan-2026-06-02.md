# KoreNet Shadowed Ingress Parallel-20 Plan (Read-Only)

Snapshot: 2026-06-02

## Concurrency model
- Max parallelism: **20** per wave
- Scheduling: **P0 first**, then **P1**
- P2 blocked hosts excluded from this plan

## Priority totals
- P0: **13**
- P1: **81**

## Wave totals
- Wave 1: **20**
- Wave 2: **20**
- Wave 3: **20**
- Wave 4: **20**
- Wave 5: **14**

## Operator rule
- Each slot executes only after endpoint readiness + TLS + owner approval checks pass.
- If any slot in a wave fails precheck, skip that host and continue with other slots.

## Artifact
- `reports/korenet-shadowed-ingress-parallel20-plan-2026-06-02.csv`
