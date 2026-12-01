# mssql-migration — PostgreSQL → MSSQL validation toolset

Companion tooling for the migration plan in
`Documentation/onboarding/mssql-migration-assessment.md`: **Microsoft SQL
Server / Azure SQL is the exclusive relational standard**, and every moved
table must be proven — not assumed — before cutover.

This directory contains only *validation* tooling. The migration vehicle
itself is `KoreDb` (`KORENET_DB_PROVIDER=postgres|sqlserver`,
`UseKoreDb`, `KoreDb.SchemaMap`) plus the `KoreNet.Data.Migrator`
fixtures. This toolset answers the other question: *did the data actually
land correctly?*

## Contents

| Path | Purpose |
|---|---|
| `checks/*.sql` | Engine-tagged validation SQL templates (`-- >>> postgres` / `-- >>> mssql` blocks, `{schema}.{table}` placeholders). Runnable by hand after placeholder substitution. |
| `validate_migration.py` | Python 3, **stdlib only**. Renders the templates per declared table map and compares row counts. No DB driver needed for `--generate-sql` / `--dry-run` / CSV `--compare`. |
| `cutover.py` | Python 3, **stdlib only** (reuses `validate_migration`'s manifest loader + driver detection). The data-pump runner: `--plan` orders tables parent-first, `--run` copies batched rows (**dry-run default** — `--apply` moves data), `--verify` proves live row-count parity, `--rollback-sql` emits DELETE-by-PK only for journal-confirmed copies. Every step appends to a JSONL journal → `--resume` continues after failure. |
| `manifest.example.yaml` | Annotated example manifest mapping hypothetical postgres schemas onto the MSSQL `onboarding` / `registry` / `policy` / `dsm` / `audit` schemas. Copy it, rename the tables, keep the shape. |
| `rollback_plan_template.md` | Fill-in rollback plan: read-only window, optional dual-write, connection-string revert, sign-off gates. |
| `out/` | Generated output directory (`--out`). Regenerate on demand — safe to delete / gitignore. |

## Manifest

`validate_migration.py` reads a small manifest describing the table map.
It accepts a **YAML subset** (mappings, lists, scalars, flow `[]`/`{}`,
`#` comments — parsed internally, no PyYAML needed) **or plain JSON** —
a `.json` manifest parses identically:

```yaml
source: {type: postgres,  dsn_env: PG_DSN}
target: {type: sqlserver, dsn_env: SQL_DSN}
tables:
  - source: public.cases
    target: onboarding.applications
    pk: application_id
    fks:
      - column: tenant_id                      # child column (target naming)
        references: registry.tenants.tenant_id # parent schema.table.column
        source_column: core_tenant_id          # optional: source naming
        source_references: core.tenants.tenant_id
    not_null: [tenant_id, state]               # pk is implied
    unique: [[tenant_id, case_no]]             # pk is implied
    checks: [rowcount, fk, checksum, constraints]  # default: all four
```

DSNs are referenced **by env-var name only** — credentials never live in
the manifest (Key Vault / Workload Identity posture).

## Usage

```bash
# 1. Validate the manifest itself
python Tools/mssql-migration/validate_migration.py \
    --manifest Tools/mssql-migration/manifest.example.yaml

# 2. Render all validation SQL (no DB needed)
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --generate-sql --out out

# 3. Dry-run the render plan
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --generate-sql --dry-run

# 4. Compare exported row counts — CSV of table,src_count,dst_count
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --compare counts.csv
#    -> prints [{table,srcCount,dstCount,match}] JSON; exit 1 on any
#       mismatch or declared table missing from the CSV

# 5. Live count compare (optional drivers: psycopg/psycopg2 + pyodbc/pymssql)
export PG_DSN=...; export SQL_DSN=...
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --compare counts.csv --live

# 6. Full JSON report (manifest summary + emitted files + compare result)
python Tools/mssql-migration/validate_migration.py \
    --manifest manifest.yaml --generate-sql --out out \
    --compare counts.csv --report
```

Exit codes: `0` pass · `1` validation failure (count mismatch, missing
declared table) · `2` usage / manifest / IO error.

Each emitted file carries a header recording its source template
(`checks/NNN_*.sql`), engine block, side, and expected result, and
`out/emitted_checks.json` indexes the whole batch for the evidence pack.

## Phased plan

```
INVENTORY ─► SCHEMA PORT ─► DATA PUMP ─► VALIDATION ─► CUTOVER ─► ROLLBACK WINDOW
```

| Phase | What happens | Toolset role |
|---|---|---|
| **1. Inventory** | Enumerate postgres databases/schemas/tables/FKs (see assessment §1); classify per `KoreDb.SchemaMap`; write the manifest `tables:` entries — one per table, with `fks` declared explicitly so logical FKs without DB constraints are still checked. | `manifest.example.yaml` as the starting shape; manifest-only run validates the map. |
| **2. Schema port** | Emit MSSQL DDL (canonical: `sql/001_universal_onboarding_mssql.sql`); `jsonb`→`nvarchar(max)`+`ISJSON`, `uuid`→`uniqueidentifier`, `timestamptz`→`datetime2`, `serial`→`IDENTITY`, arrays→JSON columns. Diff the generated EF model — every divergence is a work item. | — |
| **3. Data pump** | `cutover.py --run` (journaled, batched, resume-safe) or bulk copy via `KoreNet.Data.Migrator` fixtures / `bcp`/`SqlBulkCopy` / ADF. Deterministic column order — the checksum check depends on it. | `cutover.py` — plan/run/resume + journal. |
| **3b. Journal** | Every table/batch lands in `out/cutover-journal.jsonl` before it counts as done. | `--journal`; `--resume` skips confirmed copies. |
| **4. Validation** | `--generate-sql --out out`, then run: **postgres-block** files against the source (baseline), **mssql-block** files against the target. 001 row counts must be equal; 002 `orphan_count = 0`; 004 `null_violations = 0` and unique result sets empty. 003 checksums are *same-engine before/after* snapshots — never compare the postgres md5 scalar to the MSSQL `BINARY_CHECKSUM` scalar (different algorithms; see the template header). Export row counts to CSV and run `--compare` for the machine-checked gate. | `validate_migration.py` + `checks/*.sql` — the whole phase. |
| **5. Cutover** | `cutover.py --verify` proves live parity after final sync; then flip `KORENET_DB_PROVIDER=sqlserver` / `UseKoreDb` per service, behind existing health gates, service-by-service. | `cutover.py --verify` + `--compare` re-run are the go/no-go signal. |
| **6. Rollback window** | Source stays **read-only** for N days (per `rollback_plan_template.md`); optional dual-write for drift safety; revert = connection-string flip back to `postgres`. `cutover.py --rollback-sql` emits per-table DELETE-by-PK for journal-confirmed copies only. | `rollback_plan_template.md` + `cutover.py --rollback-sql`; re-run validation inside the window to prove no drift. |

## Notes / limits

- The YAML subset parser intentionally does **not** support anchors,
  multi-line `|`/`>` blocks, or tabs. Keep manifests simple — or use JSON.
- `004_constraint_spot.sql` contains two engine-block pairs (NOT NULL
  first, UNIQUE second); the runner picks them by occurrence order.
- `--live` is a convenience, not a requirement: in environments with no
  drivers, run the emitted SQL by hand and feed the counts to `--compare`.
