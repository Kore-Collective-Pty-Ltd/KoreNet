"""Generate the consolidated PG->Azure SQL migration spec + target DDL.

Option A consolidation: every non-empty business table on the source server
lands in KoreNetProd under a per-domain schema; telemetry/readiness planes and
derived indexes (blockscout) are classified BLOB_TIER for the append-only
parquet/blob export instead of relational copy.

Outputs (repo-relative):
  db/migration-specs/consolidated.spec.json   spec entries + classifications
  db/azure-sql/010_consolidated.sql           schema/table DDL (idempotent)

The generated spec is loadable by rb_pg_to_sql_migration_001.py via the
parameters.specFile pointer (repo-relative path). All column/table names are
preserved verbatim so column resolution is identity-mapped — no guessing.

Usage: KORENET_PG_CONNECTION_STRING=... python Scripts/generate_consolidation_spec.py
"""
import json
import os
import sys
import urllib.parse
from datetime import datetime, timezone

import psycopg2

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
SPEC_OUT = os.path.join(REPO, "db", "migration-specs", "consolidated.spec.json")
DDL_OUT = os.path.join(REPO, "db", "azure-sql", "010_consolidated.sql")

# Tables already migrated by the hand-declared spec in
# rb_pg_to_sql_migration_001.py (all in korenet_fabric).
ALREADY_MIGRATED = {
    "railsync.canonical_payment",
    "settlement.inward_statements",
    "settlement.inward_statement_entries",
    "settlement.bank_ack",
    "settlement.inward_confirmations",
    "settlement.payment",
    "ledger.ledger_accounts",
    "railsync.reconciliation_break",
}

# Telemetry/readiness planes + derived index data -> blob export, not SQL.
BLOB_TIER_SCHEMAS = {"readiness_core", "readiness_audit", "readiness_reports",
                     "readiness_exceptions"}
BLOB_TIER_TABLES = {"korenet_fabric.public.bank_deployments"}
BLOB_TIER_DBS = {"blockscout"}  # derived chain index — archive, rebuildable


def target_schema(db: str, src_schema: str) -> str:
    """Target schema = source db minus korenet_ prefix; korenet_fabric
    public maps to `fabric`, other fabric schemas keep their own name.
    Non-fabric DBs: public (or a schema matching the domain) -> domain;
    any other source schema -> domain_srcSchema."""
    if db == "korenet_fabric":
        return "fabric" if src_schema == "public" else src_schema
    domain = db[len("korenet_"):] if db.startswith("korenet_") else db
    if src_schema in ("public", domain):
        return domain
    return f"{domain}_{src_schema}"


# EF Core bookkeeping — provider-specific migration history; the SQL Server
# target runs its own history. Recorded for evidence, never copied.
EF_HISTORY_TABLE = "__efmigrationshistory"


# Per-table semantic overrides where the honest home isn't the default.
SCHEMA_OVERRIDES = {
    ("korenet_fabric", "public", "EscrowSettlements"): "escrow",
}

PG_TO_SQL = {
    "integer": "int", "bigint": "bigint", "smallint": "smallint",
    "double precision": "float", "real": "real",
    "boolean": "bit",
    "text": "nvarchar(max)",
    "uuid": "uniqueidentifier",
    "timestamp with time zone": "datetime2(6)",
    "timestamp without time zone": "datetime2(6)",
    "date": "date", "time without time zone": "time(6)",
    "jsonb": "nvarchar(max)", "json": "nvarchar(max)",
    "bytea": "varbinary(max)",
    "inet": "nvarchar(50)", "cidr": "nvarchar(50)", "macaddr": "nvarchar(24)",
    "interval": "nvarchar(64)", "xml": "nvarchar(max)",
    "money": "decimal(19,4)",
    "ARRAY": "nvarchar(max)",        # materialises to JSON text via to_param
    "USER-DEFINED": "nvarchar(200)",  # enums/domains
}
FALLBACK_TYPE = "nvarchar(max)"


def sql_type(data_type: str, char_len, num_prec, num_scale, udt: str,
             key_col: bool = False):
    """PG column type -> T-SQL. Conservative; wide types preferred.
    Key/indexed text columns must be bounded — nvarchar(max) cannot be a
    PK/index key in SQL Server (900-byte limit -> nvarchar(450)).
    Returns None for genuinely unknown types (caller flags REVIEW)."""
    if data_type == "numeric":
        p = num_prec or 38
        s = num_scale if num_scale is not None else 18
        if p > 38:
            p = 38
        return f"decimal({p},{s})"
    if data_type == "character varying":
        n = char_len if char_len and 0 < char_len <= 4000 else (
            450 if key_col else "max")
        return f"nvarchar({n})"
    if data_type == "character":
        n = char_len if char_len and 0 < char_len <= 4000 else 1
        return f"nchar({min(n, 4000)})"
    if data_type == "text":
        return "nvarchar(450)" if key_col else "nvarchar(max)"
    if data_type == "USER-DEFINED" and udt == "vector":
        return "nvarchar(max)"
    t = PG_TO_SQL.get(data_type)
    if t is None:
        return None
    if key_col and t == "nvarchar(max)":
        return "nvarchar(450)"
    return t


def dsn_for(db: str) -> dict:
    raw = os.environ["KORENET_PG_CONNECTION_STRING"]
    u = urllib.parse.urlparse(raw)
    if u.scheme in ("postgres", "postgresql"):
        return dict(host=u.hostname, port=u.port or 5432,
                    user=urllib.parse.unquote(u.username),
                    password=urllib.parse.unquote(u.password),
                    dbname=db, sslmode="require")
    vals = {}
    for seg in raw.split(";"):
        if "=" in seg:
            k, v = seg.split("=", 1)
            vals[k.strip().lower()] = v.strip()
    return dict(host=vals.get("host") or vals.get("server"),
                port=int(vals.get("port", "5432")),
                user=vals.get("username") or vals.get("userid") or vals.get("user"),
                password=vals.get("password"), dbname=db, sslmode="require")


def list_dbs():
    c = psycopg2.connect(**dsn_for("postgres"))
    cur = c.cursor()
    cur.execute("""select datname from pg_database
                   where not datistemplate
                   and datname not in ('azure_maintenance','azure_sys','postgres')
                   order by datname""")
    dbs = [r[0] for r in cur.fetchall()]
    c.close()
    return dbs


def inventory(db: str):
    """Return {schema.table: {cols:{name:{...}}, pk:[cols], rows:int}}."""
    out = {}
    try:
        c = psycopg2.connect(**dsn_for(db))
        c.set_session(readonly=True)
        cur = c.cursor()
        cur.execute("""select table_schema, table_name from information_schema.tables
                       where table_type='BASE TABLE'
                       and table_schema not in ('pg_catalog','information_schema')""")
        tables = cur.fetchall()
        for sch, tbl in tables:
            cur.execute("""select column_name, data_type, is_nullable,
                                  character_maximum_length, numeric_precision,
                                  numeric_scale, udt_name
                           from information_schema.columns
                           where table_schema=%s and table_name=%s
                           order by ordinal_position""", (sch, tbl))
            cols = {r[0]: {"type": r[1], "nullable": r[2] == "YES",
                           "len": r[3], "prec": r[4], "scale": r[5],
                           "udt": r[6]} for r in cur.fetchall()}
            cur.execute("""select kcu.column_name from information_schema.table_constraints tc
                           join information_schema.key_column_usage kcu
                             on tc.constraint_name=kcu.constraint_name
                            and tc.table_schema=kcu.table_schema
                            and tc.table_name=kcu.table_name
                           where tc.table_schema=%s and tc.table_name=%s
                             and tc.constraint_type='PRIMARY KEY'
                           order by kcu.ordinal_position""", (sch, tbl))
            pk = [r[0] for r in cur.fetchall()]
            cur.execute(f'select count(*) from "{sch}"."{tbl}"')
            rows = cur.fetchone()[0]
            out[f"{sch}.{tbl}"] = {"cols": cols, "pk": pk, "rows": rows,
                                  "schema": sch, "table": tbl}
        c.close()
    except Exception as e:
        print(f"  {db}: inventory failed: {e}", file=sys.stderr)
    return out


def qident(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


def main():
    dbs = list_dbs()
    print(f"{len(dbs)} source databases")
    domains = {}
    ddl = []
    manifest = {"telemetry": [], "empty": [], "alreadyMigrated": [],
                "noPrimaryKey": [], "efBookkeeping": [], "collisions": []}
    skipped_dbs = []
    claimed = {}  # target schema -> {table: source fqtn} — collision resolver

    for db in dbs:
        if db in BLOB_TIER_DBS:
            skipped_dbs.append(f"{db} (blob tier)")
            continue
        inv = inventory(db)
        non_empty = {k: v for k, v in inv.items() if v["rows"] > 0}
        manifest["empty"] += [f"{db}.{k}" for k, v in inv.items()
                              if v["rows"] == 0]
        domain = db[len("korenet_"):].upper() if db.startswith("korenet_") else db.upper()
        specs = []
        for fq, meta in sorted(non_empty.items()):
            if db == "korenet_fabric" and fq in ALREADY_MIGRATED:
                manifest["alreadyMigrated"].append(f"{db}.{fq}")
                continue
            sch, tbl = meta["schema"], meta["table"]
            if tbl.lower() == EF_HISTORY_TABLE:
                manifest["efBookkeeping"].append(f"{db}.{fq}")
                continue
            if db == "korenet_fabric" and sch in BLOB_TIER_SCHEMAS:
                manifest["telemetry"].append(f"{db}.{fq}")
                continue
            if f"{db}.{fq}" in BLOB_TIER_TABLES:
                manifest["telemetry"].append(f"{db}.{fq}")
                continue
            tschema = SCHEMA_OVERRIDES.get((db, sch, tbl), target_schema(db, sch))
            ttbl = tbl
            # claimed keys are folded — SQL Server's CI collation makes
            # "vaults" and "Vaults" the same table even when PG kept both
            if tschema in claimed and tbl.lower() in claimed[tschema]:
                # another source already claimed this target — keep the
                # provenance-visible duplicate rather than merging silently
                ttbl = f"{db}_{tbl}"
                manifest["collisions"].append(
                    {"source": f"{db}.{fq}", "kept": claimed[tschema][tbl.lower()],
                     "renamedTo": f"{tschema}.{ttbl}"})
            else:
                claimed.setdefault(tschema, {})[tbl.lower()] = f"{db}.{fq}"
            pk = meta["pk"]
            spec = {"sourceDb": db, "source": fq,
                    "target": f"{tschema}.{ttbl}",
                    "naturalKey": pk if pk else ["_migration_key"],
                    "candidates": {}}
            if not pk:
                spec["computed"] = {"_migration_key": "row_sha256"}
                manifest["noPrimaryKey"].append(f"{db}.{fq}")
            specs.append(spec)
            ddl.append((tschema, ttbl, meta, bool(pk)))
        if specs:
            domains[domain] = specs
        print(f"  {db:35} tables={len(inv):3} nonempty={len(non_empty):3} "
              f"spec={len(specs):3} rows={sum(m['rows'] for m in non_empty.values()):,}")

    schemas = sorted({s for s, *_ in ddl})
    lines = [f"-- consolidated schema surface generated "
             f"{datetime.now(timezone.utc).isoformat()}",
             "-- one target schema per source domain; columns verbatim", ""]
    for s in schemas:
        lines.append(f"IF NOT EXISTS (SELECT 1 FROM sys.schemas WHERE name='{s}') "
                     f"EXEC('CREATE SCHEMA {qident(s)}');")
    lines.append("")
    for tschema, tbl, meta, has_pk in ddl:
        coldef = []
        for cname, cm in meta["cols"].items():
            st = sql_type(cm["type"], cm["len"], cm["prec"], cm["scale"],
                          cm["udt"], key_col=cname in meta["pk"])
            if st is None:
                st = FALLBACK_TYPE
                flag = f"  -- REVIEW: unmapped source type {cm['type']}/{cm['udt']}"
            else:
                flag = ""
            nul = "NULL" if cm["nullable"] else "NOT NULL"
            coldef.append(f"    {qident(cname)} {st} {nul}{flag}")
        if not has_pk:
            coldef.append("    [_migration_key] nvarchar(64) NOT NULL")
            coldef.append(f"    CONSTRAINT [PK_{tbl}_mig] PRIMARY KEY ([_migration_key])")
        else:
            pkcols = ", ".join(qident(c) for c in meta["pk"])
            coldef.append(f"    CONSTRAINT [PK_{tbl}] PRIMARY KEY ({pkcols})")
        lines.append(
            f"IF OBJECT_ID(N'{tschema}.{tbl}', 'U') IS NULL\n"
            f"CREATE TABLE {qident(tschema)}.{qident(tbl)} (\n"
            + ",\n".join(coldef) + "\n);")
        lines.append("")

    spec_doc = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "generator": "Scripts/generate_consolidation_spec.py",
        "note": ("GENERATED — verbatim column mapping, naturalKey=source PK "
                 "(or _migration_key row_sha256 where no PK). Do not hand-edit; "
                 "regenerate instead."),
        "domains": domains,
        "classification": manifest,
        "skippedDatabases": skipped_dbs,
    }
    os.makedirs(os.path.dirname(SPEC_OUT), exist_ok=True)
    os.makedirs(os.path.dirname(DDL_OUT), exist_ok=True)
    json.dump(spec_doc, open(SPEC_OUT, "w"), indent=1)
    open(DDL_OUT, "w").write("\n".join(lines))
    n_spec = sum(len(v) for v in domains.values())
    print(f"\nspec entries: {n_spec} across {len(domains)} domains")
    print(f"telemetry->blob: {len(manifest['telemetry'])}, "
          f"empty-skipped: {len(manifest['empty'])}, "
          f"no-pk(row_sha256): {len(manifest['noPrimaryKey'])}")
    print(f"spec: {SPEC_OUT}")
    print(f"ddl:  {DDL_OUT}")


if __name__ == "__main__":
    main()
