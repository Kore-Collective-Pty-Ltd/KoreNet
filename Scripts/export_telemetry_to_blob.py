#!/usr/bin/env python3
"""Export PostgreSQL telemetry/readiness planes to append-only Parquet in blob storage.

Streams each in-scope table via a server-side cursor, writes Parquet part files
(~part_rows each), uploads to koreconfigsa/telemetry-archive, and emits a
per-table manifest.json with part digests + row counts. Resumable: tables whose
manifest already exists in the container are skipped. Source sessions are
read-only; no DDL, no deletes, no authority change.
"""
import argparse, hashlib, io, json, os, sys, tempfile, time, uuid, datetime
import psycopg2, urllib.parse
import pyarrow as pa, pyarrow.parquet as pq
from azure.identity import DefaultAzureCredential
from azure.storage.blob import BlobServiceClient, ContainerClient, ContentSettings

ACCOUNT = "koreconfigsa"
CONTAINER = "telemetry-archive"
PART_ROWS = 2_000_000
FETCH = 50_000

TABLES = [
    ("korenet_fabric", "public", "bank_deployments"),
    ("korenet_fabric", "readiness_audit", "readiness_audit_entries"),
    ("korenet_fabric", "readiness_core", "__ef_migrations_history"),
    ("korenet_fabric", "readiness_core", "domain_readiness_results"),
    ("korenet_fabric", "readiness_core", "readiness_check_results"),
    ("korenet_fabric", "readiness_core", "readiness_runs"),
    ("korenet_fabric", "readiness_exceptions", "remediation_records"),
    ("korenet_fabric", "readiness_reports", "readiness_reports"),
]


def pg_connect(raw, dbname):
    if "://" in raw:
        u = urllib.parse.urlparse(raw)
        host, port = u.hostname, u.port or 5432
        user = urllib.parse.unquote(u.username) if u.username else None
        password = urllib.parse.unquote(u.password) if u.password else None
    else:
        kv = dict(p.split("=", 1) for p in raw.split(";") if "=" in p)
        host = kv.get("Host") or kv.get("Server")
        port = int(kv.get("Port") or 5432)
        user = kv.get("Username") or kv.get("User Id") or kv.get("UserId")
        password = kv.get("Password")
    c = psycopg2.connect(host=host, port=port,
                         user=user,
                         password=password,
                         dbname=dbname, sslmode="require",
                         connect_timeout=30)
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


def export_table(pg, blobs, db, schema, table, scratch):
    prefix = f"telemetry/{db}/{schema}.{table}"
    # resume check
    try:
        if blobs.get_blob_client(f"{prefix}/manifest.json").exists():
            return {"table": f"{db}.{schema}.{table}", "status": "ALREADY_EXPORTED"}
    except Exception:
        pass

    cur = pg.cursor(name=f"exp_{schema}_{table}".replace("-", "_")[:60])
    cur.itersize = FETCH
    cur.execute(f'SELECT * FROM "{schema}"."{table}"')
    chunk = cur.fetchmany(FETCH)
    if not chunk:
        cur.close()
        return {"table": f"{db}.{schema}.{table}", "status": "EMPTY"}
    cols = [d.name for d in cur.description]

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
        print(json.dumps({"table": f"{db}.{schema}.{table}", "part": part_no,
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
    pg.rollback()

    manifest = {
        "table": f"{db}.{schema}.{table}",
        "source": f"postgres://{db}/{schema}.{table}",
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
    return {"table": f"{db}.{schema}.{table}", "status": "EXPORTED",
            "rows": total, "parts": len(parts)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--progress-file", default="deployments/sovereign_evidence/telemetry-export-progress.json")
    ap.add_argument("--table", action="append", default=None,
                    help="db.schema.table to export; repeatable. Default: the telemetry TABLES list.")
    ap.add_argument("--nonempty-only", action="store_true",
                    help="Skip tables reporting pg_class.reltuples <= 0.")
    args = ap.parse_args()
    raw = os.environ["KORENET_PG_CONNECTION_STRING"]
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
        tables = [tuple(t.split(".")) for t in args.table]
        if args.nonempty_only:
            keep = []
            for db, schema, table in tables:
                pg = pg_connect(raw, db)
                cur = pg.cursor()
                cur.execute("""SELECT COALESCE(c.reltuples,0) FROM pg_class c
                               JOIN pg_namespace n ON n.oid = c.relnamespace
                               WHERE n.nspname = %s AND c.relname = %s""",
                            (schema, table))
                row = cur.fetchone()
                pg.close()
                if row and row[0] > 0:
                    keep.append((db, schema, table))
            tables = keep
            print(json.dumps({"selected": tables}), flush=True)
    results = []
    for db, schema, table in tables:
        t0 = time.time()
        try:
            pg = pg_connect(raw, db)
            r = export_table(pg, blobs, db, schema, table, scratch)
            pg.close()
        except Exception as e:
            r = {"table": f"{db}.{schema}.{table}", "status": "ERROR", "error": repr(e)}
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
