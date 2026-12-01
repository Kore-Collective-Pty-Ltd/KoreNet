#!/usr/bin/env python3
"""Export SQL Server (KoreNetProd) telemetry/readiness planes to append-only Parquet in blob storage.

Streams each in-scope table in chunks, writes Parquet part files
(~part_rows each), uploads to koreconfigsa/telemetry-archive, and emits a
per-table manifest.json with part digests + row counts. Resumable: tables whose
manifest already exists in the container are skipped. Source sessions are
read-only; no DDL, no deletes, no authority change.
"""
import argparse, hashlib, io, json, os, sys, tempfile, time, uuid, datetime
import pyarrow as pa, pyarrow.parquet as pq
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContainerClient, ContentSettings

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _sql_env import connect, sql_connection_string

ACCOUNT = "koreconfigsa"
CONTAINER = "telemetry-archive"
PART_ROWS = 2_000_000
FETCH = 50_000
DATABASE = "KoreNetProd"

# (logical plane label, schema, table) — all planes consolidated into KoreNetProd.
TABLES = [
    ("fabric", "dbo", "bank_deployments"),
    ("fabric", "readiness_audit", "readiness_audit_entries"),
    ("fabric", "readiness_core", "__ef_migrations_history"),
    ("fabric", "readiness_core", "domain_readiness_results"),
    ("fabric", "readiness_core", "readiness_check_results"),
    ("fabric", "readiness_core", "readiness_runs"),
    ("fabric", "readiness_exceptions", "remediation_records"),
    ("fabric", "readiness_reports", "readiness_reports"),
]


def sql_connect_db(raw, dbname):
    c = connect(raw, database=dbname)
    c.set_session(readonly=True)
    return c


def norm(v):
    if v is None:
        return None
    if isinstance(v, uuid.UUID):
        return str(v)
    if isinstance(v, (memoryview, bytearray)):
        return bytes(v)
    if isinstance(v, float) and v != v:  # NaN
        return None
    if isinstance(v, (dict, list)):
        return json.dumps(v, sort_keys=True, default=str)
    if isinstance(v, datetime.datetime) and v.tzinfo is not None:
        return v.astimezone(datetime.timezone.utc).replace(tzinfo=None)
    return v


def export_table(db_conn, blobs, plane, schema, table, scratch):
    prefix = f"telemetry/{DATABASE}/{schema}.{table}"
    # resume check
    try:
        if blobs.get_blob_client(f"{prefix}/manifest.json").exists():
            return {"table": f"{DATABASE}.{schema}.{table}", "status": "ALREADY_EXPORTED"}
    except Exception:
        pass

    cur = db_conn.cursor()
    cur.execute(f"SELECT * FROM [{schema}].[{table}]")
    chunk = cur.fetchmany(FETCH)
    if not chunk:
        cur.close()
        return {"table": f"{DATABASE}.{schema}.{table}", "status": "EMPTY"}
    cols = [d[0] for d in cur.description]

    parts, total, part_no = [], 0, 0
    buf = {c: [] for c in cols}
    schema_pa = None

    def flush():
        nonlocal part_no, schema_pa
        n = len(buf[cols[0]])
        if not n:
            return
        arrays = {}
        for c in cols:
            arrays[c] = [norm(v) for v in buf[c]]
        try:
            t = pa.table(arrays, schema=schema_pa) if schema_pa else pa.table(arrays)
        except pa.ArrowInvalid:
            # mixed/untypable column -> stringify whole column set
            arrays2 = {c: [None if v is None else (v if isinstance(v, (bytes,)) else str(v)) for v in arrays[c]] for c in cols}
            t = pa.table(arrays2, schema=schema_pa) if schema_pa else pa.table(arrays2)
        if schema_pa is None:
            schema_pa = t.schema
        elif t.schema != schema_pa:
            t = t.cast(schema_pa)
        path = os.path.join(scratch, f"{schema}.{table}.{part_no:05d}.parquet")
        pq.write_table(t, path, compression="zstd")
        data = open(path, "rb").read()
        sha = hashlib.sha256(data).hexdigest()
        name = f"{prefix}/part-{part_no:05d}.parquet"
        blobs.get_blob_client(name).upload_blob(
            data, overwrite=False,
            content_settings=ContentSettings(content_type="application/octet-stream"))
        parts.append({"name": name, "sha256": sha, "rows": n, "bytes": len(data)})
        part_no += 1
        print(json.dumps({"table": f"{DATABASE}.{schema}.{table}", "part": part_no,
                          "rowsSoFar": total}), flush=True)
        os.remove(path)
        for c in cols:
            buf[c].clear()

    while chunk:
        for row in chunk:
            for c, v in zip(cols, row):
                buf[c].append(v)
        total += len(chunk)
        if total % PART_ROWS < FETCH or len(buf[cols[0]]) >= PART_ROWS:
            flush()
        chunk = cur.fetchmany(FETCH)
    flush()
    cur.close()
    db_conn.rollback()

    manifest = {
        "table": f"{DATABASE}.{schema}.{table}",
        "source": f"sqlserver://{DATABASE}/{schema}.{table}",
        "plane": plane,
        "exportedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "rowCount": total,
        "partRows": PART_ROWS,
        "compression": "zstd",
        "parts": parts,
        "manifestSha256": None,
    }
    body = json.dumps({k: v for k, v in manifest.items() if k != "manifestSha256"},
                      sort_keys=True).encode()
    manifest["manifestSha256"] = hashlib.sha256(body).hexdigest()
    blobs.get_blob_client(f"{prefix}/manifest.json").upload_blob(
        json.dumps(manifest, indent=1).encode(), overwrite=False,
        content_settings=ContentSettings(content_type="application/json"))
    return {"table": f"{DATABASE}.{schema}.{table}", "status": "EXPORTED",
            "rows": total, "parts": len(parts)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--progress-file", default="deployments/sovereign_evidence/telemetry-export-progress.json")
    ap.add_argument("--table", action="append", default=None,
                    help="schema.table to export; repeatable. Default: the telemetry TABLES list.")
    ap.add_argument("--nonempty-only", action="store_true",
                    help="Skip tables reporting zero estimated rows in sys.partitions.")
    args = ap.parse_args()
    raw = sql_connection_string()
    stor_cs = os.environ.get("KORENET_STORAGE_CONNECTION_STRING")
    if stor_cs:
        blobs = ContainerClient.from_connection_string(stor_cs, CONTAINER)
    else:
        cred = DefaultAzureCredential()
        blobs = BlobServiceClient(f"https://{ACCOUNT}.blob.core.windows.net",
                                  credential=cred).get_container_client(CONTAINER)
    scratch = tempfile.mkdtemp(prefix="telemetry-export-")
    tables = TABLES
    if args.table:
        tables = [("cli",) + tuple(t.split(".", 1)) for t in args.table]
        if args.nonempty_only:
            keep = []
            for plane, schema, table in tables:
                db_conn = sql_connect_db(raw, DATABASE)
                cur = db_conn.cursor()
                cur.execute("""SELECT COALESCE(SUM(p.rows), 0) FROM sys.partitions p
                               JOIN sys.tables t ON p.object_id = t.object_id
                               JOIN sys.schemas s ON t.schema_id = s.schema_id
                               WHERE s.name = ? AND t.name = ? AND p.index_id IN (0,1)""",
                            (schema, table))
                row = cur.fetchone()
                db_conn.close()
                if row and row[0] > 0:
                    keep.append((plane, schema, table))
            tables = keep
            print(json.dumps({"selected": tables}), flush=True)
    results = []
    for plane, schema, table in tables:
        t0 = time.time()
        try:
            db_conn = sql_connect_db(raw, DATABASE)
            r = export_table(db_conn, blobs, plane, schema, table, scratch)
            db_conn.close()
        except Exception as e:
            r = {"table": f"{DATABASE}.{schema}.{table}", "status": "ERROR", "error": repr(e)}
        r["seconds"] = round(time.time() - t0, 1)
        results.append(r)
        with open(args.progress_file, "w") as f:
            json.dump({"results": results,
                       "updatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat()},
                      f, indent=1)
        print(json.dumps(r), flush=True)
    out = {"status": "EXPORTED" if all(r["status"] in ("EXPORTED", "ALREADY_EXPORTED", "EMPTY") for r in results) else "PARTIAL",
           "account": ACCOUNT, "container": CONTAINER,
           "completedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "results": results}
    path = f"deployments/sovereign_evidence/telemetry-export-{uuid.uuid4().hex[:12]}.json"
    body = json.dumps(out, sort_keys=True).encode()
    out["evidenceSha256"] = hashlib.sha256(body).hexdigest()
    with open(path, "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"evidence": path, "status": out["status"]}))


if __name__ == "__main__":
    main()
