# Rollback Plan — PostgreSQL → MSSQL Cutover

> **Template — copy per migration wave / service.** Fill every `<…>`.
> Per the migration directive: the PostgreSQL source is retained, in a
> proven-rollback posture, until the migration is *proven*. This document
> is what "proven" means.

| Field | Value |
|---|---|
| Migration wave / service(s) | `<e.g. onboarding wave 2 — BankOnboarding.Module>` |
| Manifest | `<path to manifest.yaml used for this wave>` |
| Cutover owner | `<name>` |
| Rollback decision owner | `<name>` |
| Cutover date | `<YYYY-MM-DD>` |
| Rollback window | `<N>` days, ending `<YYYY-MM-DD>` |

## 1. Pre-cutover freeze

- [ ] Final validation passed: `validate_migration.py --compare counts.csv`
      exited `0` (row counts equal), all emitted `002`/`004` checks returned
      expected results (`orphan_count = 0`, `null_violations = 0`, empty
      unique-violation sets).
- [ ] Same-engine checksum snapshot taken **before** cutover on the MSSQL
      target (`003_checksum_totals` mssql block) — this is the freeze
      baseline for drift detection inside the window.
- [ ] PostgreSQL source confirmed quiesced for writes (or write-path
      fenced) before the final data sync.

## 2. Source read-only window

- [ ] PostgreSQL source set **read-only** (role `ALTER … READ ONLY` /
      revoke write grants / `default_transaction_read_only`) for
      **`<N>` days** after cutover.
- [ ] Source **not** dropped, archived, or schema-mutated during the
      window. Reads remain available for forensic / audit queries.
- [ ] Retention owner confirmed PITR/backup coverage spans the whole
      window plus `<buffer>` days.

## 3. Optional dual-write

> Use only where the service supports it and the write paths are
> idempotent. Not required for rollback — the read-only source is the
> fallback — but it shortens re-sync if exercised.

- [ ] Dual-write enabled for `<tables/services>`: writes go to MSSQL
      (primary) and PostgreSQL (shadow).
- [ ] Shadow-write failures alert but do not block the primary write.
- [ ] If dual-write is NOT used: rollback restores connectivity to the
      frozen source and the delta is `<describe: replay from queue /
      export-import / accepted loss window>`.

## 4. Rollback procedure (connection-string revert)

Rollback is a **configuration revert**, not a data migration — this is
the core safety property of `KoreDb`.

1. Announce rollback in `<channel>`; freeze deployments to the affected
   services.
2. Flip provider config back: `KORENET_DB_PROVIDER=postgres`
   (or revert `KoreDb:Provider` / the `UseKoreDb` connection string)
   per service, in reverse cutover order: `<order>`.
3. Restore source write access (undo §2 read-only step).
4. Reconcile any delta written to MSSQL since the freeze:
   `<replay / export-import / manual reconciliation>`.
5. Re-run `validate_migration.py --compare` against the restored state
   to prove the source is whole.
6. Verify service health gates green; declare rollback complete.
7. Post-incident: file `<gap-report / RCA>`; MSSQL target retained
   `<read-only / dropped>` pending review.

## 5. Drift detection inside the window

- [ ] Scheduled re-run of the emitted `001` row-count + `003` checksum
      files (same-engine mssql blocks, compared to the §1 freeze
      baseline — never cross-engine).
- [ ] `002`/`004` checks re-run after any data-fix applied during the
      window.
- [ ] Any drift → evaluate §4 immediately; do not wait for window end.

## 6. Sign-off gates

The window closes (source may be decommissioned per
`features/decommissioning.md`) only when **all** of the following hold:

| Gate | Evidence | Signed by | Date |
|---|---|---|---|
| Validation clean | `--compare` exit 0; `emitted_checks.json` archived in evidence pack | `<validation lead>` | `<…>` |
| No drift in window | scheduled check re-runs logged, deltas = 0 | `<ops>` | `<…>` |
| Service health | health gates green for `<N>` consecutive days | `<service owner>` | `<…>` |
| Rollback rehearsal | §4 procedure walked (tabletop or live) at least once | `<rollback owner>` | `<…>` |
| Audit trail | cutover + window events in `audit.*` / AuditFabric | `<compliance>` | `<…>` |
| Final approval | source decommission authorised | `<rollback decision owner>` | `<…>` |

> **Non-resurrection rule:** once the window closes and the source is
> decommissioned, rollback becomes a *restore-from-backup* operation —
> a different plan entirely. Do not let the window lapse quietly.
