# Migration Plan — Dual-Account → Segmented Clearing Topology

Safe, phased, reversible migration from the legacy dual-account operational
concentration model to the segmented clearing-based topology. Every phase has a
validation checkpoint and a rollback trigger. No-dropped-transaction is guaranteed
because clearing instructions are append-only and re-drivable.

## Preconditions

- Register the real account topology via `register_topology` (Treasury Core sweep
  target, one Clearing account per currency, Switch/Settlement/Payroll/Corporate-Ops).
- Confirm `GET /topology` reflects the intended accounts and domains.
- Baseline KPIs: `GET /kpis` and `POST /reconciliation/multilayer` → PASS.

## Phase 0 — Shadow (no cutover)

- Run representative flows through the clearing core **in parallel** with legacy.
- Compare `validation_kpis()` + `reconciliation/clearing` against legacy figures.
- **Checkpoint:** clearing `all_zero == true`; recon `overall == PASS`.
- **Rollback trigger:** any divergence → stay in shadow, do not cut over.

## Phase 1 — Switch Inflow (collections)

- Route card/EFT/wallet inflows through `INBOUND` (external → Switch).
- Keep Settlement / Payroll / Corporate-Ops on legacy routing (`MigrationController`
  LEGACY for those domains).
- **Checkpoint:** Switch balances match collected volume; sweep to core clean;
  `verify_zba()` empty after EOD sweep.
- **Rollback trigger:** clearing non-zero, ZBA residual, or recon FAIL → `POST /migration/rollback {domain: SWITCH_INFLOW}`.

## Phase 2 — Settlement Out + Prefunding

- Enable `PREFUND` (Treasury Core → Settlement Out) and `OUTBOUND` payouts.
- **Checkpoint:** no `HELD`/`REJECTED` orphans (`kpis.orphan_or_held == 0`);
  Settlement Out prefunded before each payout; fee analytics sane.
- **Rollback trigger:** funding holds spike or recon FAIL → rollback SETTLEMENT_OUT.

## Phase 3 — Payroll Ring-Fence

- Route payroll via `PAYROLL` flows; enforce ring-fence (default on).
- **Checkpoint:** any payroll flow referencing Switch/Settlement/Ops is rejected
  with `PAYROLL_RINGFENCE_VIOLATION`.
- **Rollback trigger:** payroll disbursement failures → rollback PAYROLL (relaxes
  ring-fence flag, audited) and fall back to legacy payroll routing.

## Phase 4 — Full segmentation + purity enforcement

- Enable purity globally (default on) + EOD sweep automation (RB-1).
- Corporate-Ops flows via `OUTBOUND` from Corporate-Ops domain.
- **Checkpoint:** Treasury-Core concentration ratio trends up; Clearing zero daily;
  all five reconciliation layers PASS.

## Continuous rollback triggers (all phases)

Evaluate `GET /migration/rollback-triggers` on a schedule. Recommend rollback when:

| Trigger | Signal | Recommended action |
|---|---|---|
| `reconciliation_fail` | recon overall FAIL | rollback SETTLEMENT_OUT + SWITCH_INFLOW |
| `clearing_nonzero` | clearing not zero | rollback SETTLEMENT_OUT |
| `zba_residual` | un-swept operational balance | review owning domain |
| `orphans_present` | HELD/REJECTED > 0 | review + fallback |

## Fallback routing

`MigrationController.route(source_domain, dest_domain)` returns `LEGACY` if either
endpoint domain is in LEGACY mode; the payment orchestration layer uses this to
decide whether a flow takes the new clearing path or the legacy path — enabling
per-domain, non-disruptive fallback without redeploying.

## No-dropped-transaction guarantee

- Clearing instructions are append-only; a failed flow is `HELD`/`REJECTED`, never lost.
- Re-drive via the exception workbench (RB-3) or dead-letter replay (RB-5).
- Compensating flows (never ledger edits) correct any booking error.
