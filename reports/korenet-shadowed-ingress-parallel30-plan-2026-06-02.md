# KoreNet Shadowed Ingress Parallel-30 Plan (Read-Only)

Snapshot: 2026-06-02

> Note: **Parallel-20 is the default operational profile**. Use this parallel-30 plan only for explicitly approved high-concurrency windows.

## Concurrency model

- Max parallelism: **30** per wave
- Scheduling: **P0 first**, then **P1**
- P2 blocked hosts excluded from this plan

## Priority totals

- P0: **13**
- P1: **81**

## Wave totals

- Wave 1: **30**
- Wave 2: **30**
- Wave 3: **30**
- Wave 4: **4**

## Artifact

- `reports/korenet-shadowed-ingress-parallel30-plan-2026-06-02.csv`
