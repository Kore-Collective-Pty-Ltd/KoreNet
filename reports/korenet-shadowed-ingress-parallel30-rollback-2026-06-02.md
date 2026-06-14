# KoreNet Parallel-30 Rollback Companion (Read-Only)

Snapshot: 2026-06-02

> Note: **Parallel-20 is the default operational profile**. Use this rollback companion only when executing the parallel-30 plan variant.

## Rollback model

- Roll back in reverse wave order (Wave N -> 1).
- Keep same slot index per host.
- Trigger on health regression, 5xx spike, or TLS/route mismatch.

## Rollback waves

- Rollback Wave 4: **4**
- Rollback Wave 3: **30**
- Rollback Wave 2: **30**
- Rollback Wave 1: **30**

## Artifact

- `reports/korenet-shadowed-ingress-parallel30-rollback-2026-06-02.csv`
