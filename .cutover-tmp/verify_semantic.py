"""Semantic (normalized) cross-DB verification for RB-PG-TO-SQL-MIGRATION-001.

The runbook's canonical_digest hashes str(v) tuples, which produces false
mismatches across psycopg2/pyodbc serialization (bool True/False vs 1/0,
tz-aware vs naive datetime, uuid casing, decimal scale). This verifier
compares the SAME mapped column sets with per-value normalization.
"""
import os, sys, json, urllib.parse, hashlib
from datetime import datetime, date
from decimal import Decimal
import uuid as _uuid

sys.path.insert(0, "Scripts")
import rb_pg_to_sql_migration_001 as M


def norm(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return "0x" + bytes(v).hex()
    if isinstance(v, datetime):
        return v.replace(tzinfo=None).isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        try:
            return str(v.normalize())
        except Exception:
            return str(v)
    if isinstance(v, float):
        return str(Decimal(str(v)).normalize())
    if isinstance(v, _uuid.UUID):
        return str(v)
    s = str(v)
    try:
        return str(_uuid.UUID(s))
    except Exception:
        return s


def sortable(v):
    return (v is None, str(v))


def rows_for(conn, schema, table, cols, dialect):
    cur = conn.cursor()
    if dialect == "pg":
        q = 'SELECT {} FROM "{}"."{}"'.format(
            ", ".join('"' + c + '"' for c in cols), schema, table)
    else:
        q = "SELECT {} FROM [{}].[{}]".format(
            ", ".join("[" + c + "]" for c in cols), schema, table)
    cur.execute(q)
    return sorted(
        (tuple(norm(v) for v in r) for r in cur.fetchall()),
        key=lambda t: tuple(sortable(v) for v in t))


def main():
    raw = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    u = urllib.parse.urlparse(raw)
    pg_dsn = f"postgresql://{u.username}:{u.password}@{u.hostname}:{u.port or 5432}/korenet_fabric?sslmode=require"

    pg = M.connect_postgres(pg_dsn)
    sql = M.connect_sql({"sqlAuth": "entra"})

    specs = [s for d in M.DOMAIN_MIGRATIONS.values() for s in d]
    # merge specs feeding the same target so multi-source tables compare as one
    by_target = {}
    for s in specs:
        by_target.setdefault(s["target"], []).append(s)

    report = {}
    for target, slist in sorted(by_target.items()):
        tgt_schema, tgt_table = target.split(".", 1)
        tgt_cols = M.sql_columns(sql, tgt_schema, tgt_table)
        src_sets = []
        union_cols = None
        for spec in slist:
            src_schema, src_table = spec["source"].split(".", 1)
            src_cols = M.pg_columns(pg, src_schema, src_table)
            if not src_cols:
                src_sets.append(set())
                continue
            resolved = M.resolve_map(spec, src_cols, tgt_cols)
            mapping = resolved[0]  # target col -> source col
            scols = [mapping[c] for c in sorted(mapping)]
            src_sets.append(set(rows_for(pg, src_schema, src_table, scols, "pg")))
            union_cols = sorted(mapping)
        src_all = set().union(*src_sets) if src_sets else set()
        if union_cols:
            tgt_rows = set(rows_for(sql, tgt_schema, tgt_table, union_cols, "sql"))
        else:
            tgt_rows = set()
        missing = src_all - tgt_rows
        extra = tgt_rows - src_all
        report[target] = {
            "sourceRows": len(src_all), "targetRows": len(tgt_rows),
            "missingInTarget": len(missing), "extraInTarget": len(extra),
            "match": not missing and not extra,
            "sampleMissing": [list(t) for t in list(missing)[:3]],
            "sampleExtra": [list(t) for t in list(extra)[:3]],
        }
    print(json.dumps(report, indent=1, default=str))
    pg.close(); sql.close()


if __name__ == "__main__":
    main()
