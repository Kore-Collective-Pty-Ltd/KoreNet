"""NK-level content verification: for each spec, compare source vs target
rows keyed by natural key, field-by-field on the mapped columns,
normalizing serialization differences (datetimeoffset bytes skipped,
bool/int, Decimal, uuid, date/datetime)."""
import os, sys, json, urllib.parse
from datetime import datetime, date
from decimal import Decimal
import uuid as _uuid

sys.path.insert(0, "Scripts")
import rb_pg_to_sql_migration_001 as M


def norm(v, tgt_type=None):
    if v is None:
        return None
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return "bin:" + bytes(v).hex()
    if isinstance(v, datetime):
        return "dt:" + v.replace(tzinfo=None).isoformat()
    if isinstance(v, date):
        return "dt:" + v.isoformat() + "T00:00:00"
    if isinstance(v, Decimal):
        try:
            return "num:" + str(v.normalize())
        except Exception:
            return "num:" + str(v)
    if isinstance(v, float):
        return "num:" + str(Decimal(str(v)).normalize())
    if isinstance(v, _uuid.UUID):
        return "uuid:" + str(v).lower()
    s = str(v)
    # pyodbc returns datetimeoffset as raw TDS-decoded str -> mark unverifiable
    if tgt_type == "datetimeoffset":
        return "dto:<skip>"
    try:
        return "uuid:" + str(_uuid.UUID(s)).lower()
    except Exception:
        return "str:" + s


def fetch(conn, schema, table, cols, dialect, tgt_cols=None):
    cur = conn.cursor()
    if dialect == "pg":
        q = 'SELECT {} FROM "{}"."{}"'.format(
            ", ".join('"' + c + '"' for c in cols), schema, table)
    else:
        exprs = []
        for c in cols:
            if (tgt_cols or {}).get(c, {}).get("type") == "datetimeoffset":
                exprs.append("CONVERT(datetime2, [{}]) AS [{}]".format(c, c))
            else:
                exprs.append("[{}]".format(c))
        q = "SELECT {} FROM [{}].[{}]".format(", ".join(exprs), schema, table)
    cur.execute(q)
    out = []
    for r in cur.fetchall():
        out.append(tuple(norm(v, (tgt_cols or {}).get(c, {}).get("type"))
                         for c, v in zip(cols, r)))
    return out


def main():
    raw = os.environ["KORENET_CRM_PG_CONNECTION_STRING"]
    u = urllib.parse.urlparse(raw)
    pg = M.connect_postgres(
        f"postgresql://{u.username}:{u.password}@{u.hostname}:{u.port or 5432}"
        "/korenet_fabric?sslmode=require")
    sql = M.connect_sql({"sqlAuth": "entra"})

    report = {}
    for domain, specs in M.DOMAIN_MIGRATIONS.items():
        for spec in specs:
            src_schema, src_table = spec["source"].split(".", 1)
            tgt_schema, tgt_table = spec["target"].split(".", 1)
            key = spec["source"] + "->" + spec["target"]
            src_cols = M.pg_columns(pg, src_schema, src_table)
            tgt_cols = M.sql_columns(sql, tgt_schema, tgt_table)
            if not src_cols or not tgt_cols:
                report[key] = {"error": "missing table"}
                continue
            resolved = M.resolve_map(spec, src_cols, tgt_cols)
            mapping = resolved[0]
            nk = spec["naturalKey"]
            tcols = sorted(mapping)
            scols = [mapping[c] for c in tcols]
            src_rows = fetch(pg, src_schema, src_table, scols, "pg")
            tgt_rows = fetch(sql, tgt_schema, tgt_table, tcols, "sql", tgt_cols)
            unmapped_nk = [c for c in nk if c not in mapping]
            if unmapped_nk:
                report[key] = {
                    "sourceRows": len(src_rows), "targetRows": len(tgt_rows),
                    "nkUnmapped": unmapped_nk,
                    "note": "NK col is computed/literal; target-empty check only",
                }
                continue
            nk_idx = [tcols.index(c) for c in nk]

            def nk_tuple(row):
                return tuple(row[i] for i in nk_idx)

            src_by_nk = {nk_tuple(r): r for r in src_rows}
            tgt_by_nk = {nk_tuple(r): r for r in tgt_rows}
            missing_nk = [k for k in src_by_nk if k not in tgt_by_nk]
            content_diff = []
            for k, sr in src_by_nk.items():
                tr = tgt_by_nk.get(k)
                if tr is None:
                    continue
                diffs = [tcols[i] for i in range(len(tcols))
                         if sr[i] != tr[i]]
                if diffs:
                    content_diff.append({"nk": k, "cols": diffs,
                                         "src": [sr[i] for i in range(len(tcols)) if tcols[i] in diffs],
                                         "tgt": [tr[i] for i in range(len(tcols)) if tcols[i] in diffs]})
            report[key] = {
                "sourceRows": len(src_rows), "targetRows": len(tgt_rows),
                "nkMissingInTarget": len(missing_nk),
                "nkContentDiffs": len(content_diff),
                "sampleDiffs": content_diff[:3],
                "sampleMissingNk": missing_nk[:3],
            }
    print(json.dumps(report, indent=1, default=str))
    pg.close(); sql.close()


if __name__ == "__main__":
    main()
