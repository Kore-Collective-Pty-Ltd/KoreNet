# Treasury Clearing Core — Operational Runbooks

All routes are under `/api/v1/treasury-clearing` (auth-gated). All operations act
on the internal clearing sub-ledger and decisioning layer — **no external money
movement is executed here**; a live bank adapter (#5) performs execution against
the decisions produced by this layer.

Correlation: pass/propagate a `correlation_id` on every call; every emitted event
is correlation-stamped and error events route to the mapped Service Bus topic.

---

## RB-1 — End-of-Day Sweep (ZBA)

Concentrate idle balances from operational domains back to Treasury Core.

1. Dry-run the plan: `GET /sweep/plan` — review `total_minor` and per-leg amounts.
2. Execute: `POST /sweep/execute`.
3. Verify ZBA: response `zba_residual` MUST be `{}` (empty).
4. Verify clearing zeroed: `GET /reconciliation/clearing` → `all_zero: true`.

Rollback: sweeps are ordinary governed flows; a failed leg lands in the exception
workbench (RB-3). No manual ledger edits — book a compensating flow instead.

---

## RB-2 — Settlement Queue Release

1. Submit for settlement (does not settle): `POST /settlement-queue/submit`.
2. Inspect queue: `GET /settlement-queue` (depth + by_status).
3. Release ready items in priority order: `POST /settlement-queue/release-ready`.
   - Items whose rail window is closed stay `HELD` until the rail opens.
4. For a single item: `POST /settlement-queue/{clearing_id}/release`.

Fail-closed: release calls the orchestrator settle path, which requires the
instruction to be `CLEARED`; a bypass attempt is rejected with `NO_BYPASS_VIOLATION`.

---

## RB-3 — Exception Workbench

1. List open exceptions: `GET /exceptions` (HELD/REJECTED clearing + HELD/FAILED queue).
2. Retry a stuck item (governed): `POST /exceptions/{clearing_id}/retry`
   - HELD funding shortfall → re-runs the funding clear; if now funded it proceeds.
   - Queue HELD/FAILED → re-attempts a governed release.
3. Resolve (annotate + close): `POST /exceptions/{clearing_id}/resolve` `{ "note": "..." }`.

Never force-settle from the workbench — retries always traverse the governed path.

---

## RB-4 — Multi-Layer Reconciliation

1. Run: `POST /reconciliation/multilayer`.
2. Inspect `overall` (PASS/FAIL) and per-layer results:
   `BANK_VS_SETTLEMENT`, `SETTLEMENT_VS_LEDGER`, `LEDGER_INTEGRITY`, `VAULT`, `INFRASTRUCTURE_AUDIT`.
3. On FAIL, drill into `breaks[]` for each failing layer; open exceptions for the
   affected clearing ids.
4. A recon FAIL is a rollback trigger — see RB-6.

---

## RB-5 — Dead-Letter Replay & Resync

1. Snapshot: `GET /deadletter` (by_status).
2. Replay pending entries: `POST /deadletter/replay` (optional `?kind=`).
3. Entries that exhaust `max_attempts` become `DEAD`.
4. Build the manual resync plan: `GET /deadletter/resync-plan`.
5. After manual remediation, mark resynced via the engine (`mark_resynced`).

Backoff is exponential per entry; retries invoke the registered handler (the same
governed path that originally failed).

---

## RB-6 — Domain Rollback / Fallback

1. Check triggers: `GET /migration/rollback-triggers` (reads live KPIs + recon).
2. Roll a domain back to LEGACY routing: `POST /migration/rollback`
   `{ "domain": "SETTLEMENT_OUT", "reason": "recon break" }`.
   - Payroll rollback also relaxes the ring-fence flag (audited).
3. Re-activate after remediation: `POST /migration/activate` `{ "domain": "..." }`.
4. Confirm state: `GET /migration/status` (`any_legacy`).

Rollback is reversible and audited; it changes which routing path future flows
take — it does not alter already-posted movements.

---

## RB-7 — Batch Payout Run

1. Validate beneficiaries first (RB-8).
2. Ensure the settlement source is prefunded (`POST /flows/prefund`).
3. Submit: `POST /payouts/batch` with an array of payout items (each has a client
   `reference` = idempotency key).
4. Review `succeeded`, `failed`, `skipped_duplicates` and per-item `results`.
   Duplicate references are skipped; failures are isolated per item.

---

## RB-8 — Beneficiary Data Quality Gate

1. Validate: `POST /beneficiary/validate`.
2. `valid: false` → fix hard `errors` (name, IBAN mod-97, BIC ISO 9362, country ISO-2).
3. `warnings` are advisory (structured-address recommendations, hybrid address).
4. Only build a payment instruction from a `valid: true` beneficiary.

---

## RB-9 — Instant-Payments Readiness

1. Assess: `POST /instant/readiness` (amount, source_id, corridor, approval flag).
2. `ready: true` requires all five checks: instant rail available, beneficiary
   instant-capable, rail open, funding available, approved.
3. On `ready: true`, hand `selected_rail` to the bank adapter (#5) for execution.

---

## RB-10 — KPI / Health Snapshot

`GET /kpis` returns: clearing-zero compliance, instructions-by-state, orphan/held
count, ZBA residual, Treasury-Core concentration ratio, concentration breaches,
settlement-queue depth, cutoff status, exceptions summary, and reconciliation verdict.
