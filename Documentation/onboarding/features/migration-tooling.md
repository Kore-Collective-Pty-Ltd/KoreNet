# Migration Tooling — PostgreSQL → MSSQL Validation (§1)

Spec-to-code map for the migration validation toolset in
`Tools/mssql-migration/`. Context and the full migration plan:
`Documentation/onboarding/mssql-migration-assessment.md`.

The mandate: migrated data must **validate schema, records, keys, totals,
constraints, relationships** before cutover, with rollback retained until
the migration is proven.

## Mandate → implementation

| Mandate term | Implementation |
|---|---|
| **schema** | Table map is declared, not implied: `manifest.yaml` `tables[].source/target` pins each postgres `schema.table` to its consolidated MSSQL schema (`onboarding`/`registry`/`policy`/`dsm`/`audit`, per `KoreDb.SchemaMap`). `validate_migration.py` validates the manifest itself before emitting anything — an unmapped table cannot pass silently. Upstream, schema *port* conformance is the EF-model diff in assessment step 2–3 (canonical DDL: `sql/001_universal_onboarding_mssql.sql`). |
| **records** | `checks/001_rowcount_parity.sql` — `COUNT(*)` (postgres) vs `COUNT_BIG(*)` (mssql), rendered per table per side by `--generate-sql`. Results fed back as `table,src_count,dst_count` CSV; `--compare` emits `{table,srcCount,dstCount,match}` JSON and exits non-zero on any mismatch or missing declared table. `--live` queries both engines directly via `dsn_env` when drivers exist. |
| **keys** | Manifest `pk` (plus `unique:` sets) renders `004_constraint_spot.sql` UNIQUE blocks — duplicate-group queries that must return empty on both sides. PK columns are implied into both the NOT NULL and UNIQUE checks automatically. |
| **totals** | `checks/003_checksum_totals.sql` — `CHECKSUM_AGG(BINARY_CHECKSUM(*))` on mssql, order-insensitive md5-sum on postgres. Same-engine freeze/post-cutover snapshots only; cross-engine equality is via record counts + key sets, never the raw checksum scalars (the two algorithms differ — noted in the template header). |
| **constraints** | `checks/004_constraint_spot.sql` — NOT NULL spot checks (`null_violations = 0`) for `pk` + declared `not_null` columns; UNIQUE spot checks (empty result set) for `pk` + declared `unique` column sets. Rendered on both sides: postgres run is the pre-migration baseline, mssql run is the post-pump proof. |
| **relationships** | `checks/002_fk_integrity.sql` — LEFT-JOIN orphan detection (`orphan_count = 0`) per manifest `fks[]` entry. Relations are declared explicitly so **logical FKs with no database constraint are still checked** (per the template header contract). `references:` takes `schema.table.column`; `source_column`/`source_references` cover divergent source naming. |
| **rollback until proven** | `Tools/mssql-migration/rollback_plan_template.md` — source read-only for N days, optional dual-write, connection-string revert via `KoreDb` provider flip (`KORENET_DB_PROVIDER=postgres`), six sign-off gates before the source may be decommissioned (see `features/decommissioning.md`). |

## Files

- `Tools/mssql-migration/checks/001…004.sql` — engine-tagged templates
  (`-- >>> postgres` / `-- >>> mssql` blocks, `{schema}.{table}`
  placeholders). Runnable by hand; extracted programmatically by the
  runner. `004` carries two block pairs: NOT NULL first, UNIQUE second.
- `Tools/mssql-migration/validate_migration.py` — Python 3, **stdlib
  only** (manifest parses an internal YAML subset or plain JSON; driver
  imports for `--live` are guarded and fail closed). Modes:
  `--generate-sql --out DIR`, `--compare counts.csv` (exit 1 on
  mismatch/missing), `--report` (full JSON), `--dry-run`, `--live`.
- `Tools/mssql-migration/manifest.example.yaml` — annotated example map
  onto `registry` / `onboarding` / `policy` / `dsm` / `audit`.
- `Tools/mssql-migration/rollback_plan_template.md` — rollback window
  template.
- `Tools/mssql-migration/README.md` — usage + the six-phase plan
  (inventory → schema port → data pump → validation → cutover →
  rollback window).

## Usage gate

```bash
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --generate-sql --out out   # render checks
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --compare counts.csv       # exit 0 = go
```

A green `--compare` plus clean `002`/`004` results and stable same-engine
`003` snapshots is the evidence pack that moves a wave from **VALIDATION**
to **CUTOVER**; the rollback-window sign-off gates in
`rollback_plan_template.md` are what makes the migration "proven".
