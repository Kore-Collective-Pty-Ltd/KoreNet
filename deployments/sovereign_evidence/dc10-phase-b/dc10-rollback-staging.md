# DC10 Rollback Staging Proof

Correlation: 044bd568-a1fd-45b5-96f9-374ff7aea968
Staged: 2026-10-08, pre-Phase-D (gate: "Rollback staging proof required before
Phase D executes")

## Rollback triggers
- Any post-flip writer fails SQL health/auth
- Any reconciliation break observed during burn-in
- Owner halt (kill-switch supreme)

## Rollback procedure (staged, verified, not executed)

1. Re-flip `config/omegafinal/data-authority.v1.yaml`
   `currentAuthority: SQL:korenet-sql` -> `POSTGRESQL:korenetprog`
   and `migrationRequired: true` for the four flipped domains
   (PAYMENT_LIFECYCLE, LEDGER_ENTRIES, SETTLEMENT_STATE,
   RECONCILIATION_STATE). Exact revert = `git revert` of the Phase-D
   registry commit; the pre-flip file state is in git history.
2. Re-engage PG write path only if rollback is chosen: autonomy latch
   `ACTIVATED -> DISARMED` is the permitted reverse transition
   (`korenet_infrastructure/gates/autonomy_latch.py`), then re-enable
   any writer flags set during Phase A.
3. Reverse drift-sync: rows written to SQL during the burn-in window are
   identified by `created_at`/provenance > freeze timestamp
   (2026-10-08T18:35:58Z) and replayed into PG via the declared spec map
   reversed (`Scripts/rb_pg_to_sql_migration_001.py` spec definitions
   provide column provenance; reverse replay writes the SQL-era rows into
   the PG source tables by natural key, INSERT-only).
4. PG stays online READ-ONLY throughout burn-in — rollback target is
   never degraded during the window (DC12/A28 decommission is separate).

## Verified artifacts
- Pre-flip registry state: committed in git on fix/fastapi-redis.
- DC7 backup evidence sha256:
  103c8110f2bccf68aef1d28df425e488e72d2f6f7f8e324a269bf24b482cd3e2
  (263 tables, 3,186,423 rows fingerprinted, read-only verified).
- Phase-B zero-drift pack:
  dc10-phase-b-reproof/pg-sql-migration-3de5340acf9ccbf0.json
  sha256 3de5340acf9ccbf0db90836173bb5d61fdff2ab4b8a35de7b8807415457ad87e
- Drift-repair evidence:
  dc10-phase-b/drift-repair.json (1426 row diffs, all applied)
- DC9 reproof pack: dc10-phase-c-reproof.json
  sha256 dfa63c552b88d4aa258c73f2b0c7f6e14ce0847fd23d48cc9c5575d3f81200d0
- Phase-2 severance evidence: SOV-CUTOVER-372bc07d (referenced, not re-run)
