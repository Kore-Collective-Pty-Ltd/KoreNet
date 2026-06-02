# KoreNet Ingress Dedup Handover — 2026-06-02

## What was implemented

A full read-only operational planning pack was generated for the shadowed-ingress remediation campaign.

### Core artifacts

- `korenet-readonly-register-2026-06-02.md` — normalized source register
- `korenet-missing-dark-services-2026-06-02.csv` — missing/dark overlay
- `korenet-shadowed-ingress-dedup-matrix-2026-06-02.csv` — per-host dedup matrix
- `korenet-shadowed-ingress-execution-phases-2026-06-02.csv` — P0/P1/P2 prioritization
- `korenet-shadowed-ingress-parallel20-plan-2026-06-02.csv` — forward execution schedule
- `korenet-shadowed-ingress-parallel20-rollback-2026-06-02.csv` — rollback mirror plan
- `korenet-shadowed-ingress-master-control-2026-06-02.csv` — single control sheet for all 99 hosts
- `korenet-shadowed-ingress-wave1-ready-2026-06-02.csv` — immediate cutover-ready subset

## Current status

- Shadowed hosts tracked: **99**
- Scheduled hosts: **94**
- Blocked hosts: **5**
- Wave 1 ready hosts after filtering (`scheduled` + `missing_dark=no`): **19**
  - P0: **12**
  - P1: **7**

## Important caveats

- Winner/drop ingress fields are still placeholders in the planning sheets and must be filled after live endpoint verification.
- One original source inconsistency remains documented: declared missing/dark count was 102, while listed sub-buckets totaled 103.
- Some hosts are shadowed *and* dark; the master control sheet already flags these via `missing_dark_flag` and `missing_dark_classification`.

## Recommended next operator steps

1. Start with `korenet-shadowed-ingress-wave1-ready-2026-06-02.csv`.
2. For each row, verify:
   - ready endpoints
   - TLS secret validity
   - canonical service owner
3. Fill in:
   - `winner_ingress`
   - `recommended_drop`
4. Execute dedup in Wave 1 slot order.
5. If traffic regresses, use `korenet-shadowed-ingress-parallel20-rollback-2026-06-02.csv` in reverse wave order.

## Best operator view

For overall control, use:

- `korenet-shadowed-ingress-master-control-2026-06-02.csv`

For immediate action, use:

- `korenet-shadowed-ingress-wave1-ready-2026-06-02.csv`

## Outcome

This handover leaves the ingress cleanup campaign at the point where an operator can move directly from planning to validated execution. No state-changing actions were performed in this session.
