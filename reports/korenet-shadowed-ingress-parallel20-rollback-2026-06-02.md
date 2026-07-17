# KoreNet Parallel-20 Rollback Companion (Read-Only)

Snapshot: 2026-06-02

## Rollback model
- Roll back in **reverse wave order** (Wave 5 -> Wave 1).
- Keep **same slot index** per host to preserve operator ownership lanes.
- Trigger rollback on health regression, 5xx spike, or TLS/route mismatch.

## Rollback waves
- Rollback Wave 1: **20**
- Rollback Wave 2: **20**
- Rollback Wave 3: **20**
- Rollback Wave 4: **20**
- Rollback Wave 5: **14**

## Artifacts
- `reports/korenet-shadowed-ingress-parallel20-rollback-2026-06-02.csv`
