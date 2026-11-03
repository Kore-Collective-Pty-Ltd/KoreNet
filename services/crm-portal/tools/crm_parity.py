"""Read-only CRM PostgreSQL -> SQL Server parity and delta plan (review decision D8).

Compares every table in ``main_schema_contract.json``: row counts, primary-key
sets and a normalized SHA-256 per row. Columns missing on either side are
reported, never assumed. Nothing is written to either database; the delta plan
is evidence for the separately approved cutover re-sync runbook.

Environment (values are never printed):
  KORENET_CRM_PG_CONNECTION_STRING   libpq URI/keywords for korenet_crm. Without a
                                     password on an Azure host, an Entra token is used.
  KORENET_CRM_SQL_CONNECTION_STRING  ODBC string for KoreNetProd (Entra token auth).

Usage: python tools/crm_parity.py [--sql-only] [--tables t1,t2] --out report.json
    python tools/crm_parity.py --intelligence-json SNAPSHOT_DIR --out report.json
"""

# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.



from __future__ import annotations
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import struct
import sys
import uuid
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from main_schema import physical_table  # noqa: E402  (D4: logical -> physical table)

CONTRACT = json.loads((ROOT / "main_schema_contract.json").read_text(encoding="utf-8"))
SQL_SCHEMA = "crm"
PG_SCHEMA = "public"
KEYS = {"crm_emergency_payroll_cases": "case_id"}
SAMPLE = 25


def intelligence_json_inventory(root: Path, *, max_file_bytes=32 * 1024 * 1024) -> dict:
    """Inspect a supplied snapshot without SQL access, writes or record disclosure."""
    from crm_intelligence import _SqlStore, _Store

    if type(max_file_bytes) is not int or max_file_bytes < 1:
        raise ValueError('Invalid inventory processing limit')
    root = Path(root)
    entries = []

    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON key')
            result[key] = value
        return result

    def reject_constant(value):
        raise ValueError('Non-finite JSON number')

    for collection in _Store.COLLECTIONS:
        source = root / f'{collection}.json'
        entry = {
            'source': source.name,
            'collection': collection,
            'status': 'UNKNOWN',
            'recordCount': None,
            'sha256': None,
        }
        try:
            with source.open('rb') as stream:
                raw = stream.read(max_file_bytes + 1)
            if len(raw) > max_file_bytes:
                raise ValueError('Inventory processing limit exceeded')
            entry['sha256'] = hashlib.sha256(raw).hexdigest()
            records = json.loads(
                raw.decode('utf-8'), object_pairs_hook=unique_object,
                parse_float=Decimal, parse_constant=reject_constant,
            )
            if not isinstance(records, dict):
                raise ValueError('Collection must be a JSON object')
            for record_id, record in records.items():
                _SqlStore.validate_identifier(record_id)
                if not isinstance(record, dict) or record.get('id') != record_id:
                    raise ValueError('Record identity mismatch')
            entry.update(status='PASS', recordCount=len(records))
        except FileNotFoundError:
            entry['errorCode'] = 'SOURCE_MISSING'
        except (OSError, UnicodeError, ValueError, RecursionError) as error:
            entry.update(status='FAIL', errorCode=type(error).__name__)
        entries.append(entry)

    for entry in entries:
        if entry['status'] != 'PASS':
            continue
        try:
            with (root / entry['source']).open('rb') as stream:
                current = stream.read(max_file_bytes + 1)
            if hashlib.sha256(current).hexdigest() != entry['sha256']:
                entry.update(status='FAIL', errorCode='SOURCE_CHANGED')
        except OSError:
            entry.update(status='FAIL', errorCode='SOURCE_CHANGED')

    statuses = [entry['status'] for entry in entries]
    shape = 'FAIL' if 'FAIL' in statuses else 'UNKNOWN' if 'UNKNOWN' in statuses else 'PASS'
    return {
        'generatedAtUtc': dt.datetime.now(dt.timezone.utc).isoformat(),
        'mode': 'intelligence-json-inventory',
        'status': 'FAIL' if shape == 'FAIL' else 'UNKNOWN',
        'sourceShapeStatus': shape,
        'tenantOwnershipVerified': False,
        'dataEquivalenceVerified': False,
        'migrationReady': False,
        'maxFileBytes': max_file_bytes,
        'collections': entries,
    }


def key_column(table: str) -> str:
    return KEYS.get(table, "id")


def normalize(value, spec: dict | None):
    if value is None:
        return None
    if spec and (spec["json"] or spec["sourceType"] == "TEXT[]"):
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except ValueError:
                return value
        return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, Decimal):
        return format(value.normalize(), "f") if value else "0"
    if isinstance(value, dt.datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt.timezone.utc)  # D2: SQL datetime2 is UTC
        return value.astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")
    if isinstance(value, dt.date):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    if isinstance(value, float):
        return repr(value)
    text = str(value)
    if spec and spec["sourceType"] == "UUID" and re.fullmatch(r"[0-9a-fA-F-]{36}", text):
        return text.lower()
    return text


def row_digest(row: dict, columns: list[str], specs: dict) -> str:
    canonical = json.dumps([normalize(row.get(c), specs.get(c)) for c in columns], ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _cell(value, spec) -> tuple[str, str, float | None]:
    """Per-cell fingerprint, driver type name and UTC epoch for timestamps; never the value."""
    canonical = json.dumps(normalize(value, spec), ensure_ascii=False)
    epoch = None
    if isinstance(value, dt.datetime):
        epoch = (value if value.tzinfo else value.replace(tzinfo=dt.timezone.utc)).timestamp()
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16], type(value).__name__, epoch


def snapshot(rows: list[dict], table: str, columns: list[str]) -> dict:
    specs = CONTRACT[table]
    key = key_column(table)
    digests: dict[str, str] = {}
    cells: dict[str, list[tuple[str, str]]] = {}
    duplicates = 0
    for row in rows:
        k = normalize(row.get(key), specs.get(key))
        if k in digests:
            duplicates += 1
        digests[k] = row_digest(row, columns, specs)
        cells[k] = [_cell(row.get(c), specs.get(c)) for c in columns]
    return {"count": len(rows), "duplicateKeys": duplicates, "digests": digests, "cells": cells, "columns": list(columns)}


def column_differences(pg: dict, sql: dict, keys: list[str]) -> dict:
    """Which compared columns differ across changed rows, with driver type pairs (names only)."""
    counts: dict[str, int] = {}
    types: dict[str, set] = {}
    deltas: dict[str, list[float]] = {}
    for key in keys:
        left, right = pg.get("cells", {}).get(key), sql.get("cells", {}).get(key)
        if left is None or right is None:
            continue
        for column, (lh, lt, le), (rh, rt, re_) in zip(pg.get("columns", []), left, right):
            if lh != rh:
                counts[column] = counts.get(column, 0) + 1
                types.setdefault(column, set()).add(f"{lt}->{rt}")
                if le is not None and re_ is not None:
                    deltas.setdefault(column, []).append(round(le - re_, 6))
    result = {}
    for column in sorted(counts, key=lambda c: -counts[c]):
        entry = {"rows": counts[column], "types": sorted(types[column])}
        if column in deltas:
            values = deltas[column]
            distinct: dict[float, int] = {}
            for value in values:
                distinct[value] = distinct.get(value, 0) + 1
            # PostgreSQL minus SQL Server, seconds: a single constant suggests a zone offset.
            entry["pgMinusSqlSeconds"] = {"min": min(values), "max": max(values), "distinct": len(distinct),
                                         "top": sorted(distinct.items(), key=lambda item: -item[1])[:5]}
        result[column] = entry
    return result


def compare(table: str, pg: dict | None, sql: dict, pg_columns: set | None, sql_columns: set) -> dict:
    contract = set(CONTRACT[table])
    result = {
        "table": table,
        "sqlCount": sql["count"],
        "sqlDuplicateKeys": sql["duplicateKeys"],
        "contractColumnsMissingInSql": sorted(contract - sql_columns),
    }
    if pg is None:
        result["status"] = "UNKNOWN"
        return result
    a, b = pg["digests"], sql["digests"]
    missing = sorted(k for k in a if k not in b)
    extra = sorted(k for k in b if k not in a)
    changed = sorted(k for k in a if k in b and a[k] != b[k])
    result.update(
        pgCount=pg["count"],
        pgDuplicateKeys=pg["duplicateKeys"],
        contractColumnsMissingInPg=sorted(contract - pg_columns),
        delta={"insertIntoSql": len(missing), "updateInSql": len(changed), "onlyInSql": len(extra)},
        sample={"insertIntoSql": missing[:SAMPLE], "updateInSql": changed[:SAMPLE], "onlyInSql": extra[:SAMPLE]},
        changedColumns=column_differences(pg, sql, changed),
    )
    clean = not (missing or extra or changed or pg["duplicateKeys"] or sql["duplicateKeys"] or result["contractColumnsMissingInSql"])
    result["status"] = "PASS" if clean else "FAIL"
    return result


def _azure_token(scope: str) -> str:
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential(exclude_interactive_browser_credential=True).get_token(scope).token


def sql_connection():
    import pyodbc

    dsn = os.environ.get("KORENET_CRM_SQL_CONNECTION_STRING", "").strip()
    if not dsn:
        raise SystemExit("KORENET_CRM_SQL_CONNECTION_STRING is required")
    attrs = {}
    if "database.windows.net" in dsn.lower() and not re.search(r"(?:^|;)\s*(authentication|pwd|password)\s*=", dsn, re.I):
        token = _azure_token("https://database.windows.net/.default").encode("utf-16-le")
        attrs = {1256: struct.pack("<I", len(token)) + token}
    connection = pyodbc.connect(dsn + ";ApplicationIntent=ReadOnly", attrs_before=attrs, autocommit=False, timeout=30)
    connection.add_output_converter(-155, lambda raw: _dto(raw))
    return connection


def _dto(raw: bytes):
    year, month, day, hour, minute, second, fraction, oh, om = struct.unpack("<6hI2h", raw)
    return dt.datetime(year, month, day, hour, minute, second, fraction // 1000, dt.timezone(dt.timedelta(hours=oh, minutes=om)))


_NPGSQL_KEYS = {
    "host": "host", "server": "host", "port": "port", "database": "dbname", "db": "dbname",
    "username": "user", "user id": "user", "userid": "user", "user": "user", "uid": "user",
    "password": "password", "pwd": "password", "ssl mode": "sslmode", "sslmode": "sslmode",
}


def pg_params(conninfo: str) -> dict:
    """Accept libpq URI/keyword strings and .NET (Npgsql) ``Key=Value;`` strings."""
    import psycopg

    if "://" not in conninfo and ";" in conninfo:
        params = {}
        for part in filter(None, (piece.strip() for piece in conninfo.split(";"))):
            key, _, value = part.partition("=")
            mapped = _NPGSQL_KEYS.get(key.strip().lower())
            if mapped:
                params[mapped] = value.strip()
        if "sslmode" in params:
            params["sslmode"] = {"require": "require", "verifyfull": "verify-full", "verify-full": "verify-full",
                                 "verifyca": "verify-ca", "prefer": "prefer", "disable": "disable"}.get(
                params["sslmode"].lower().replace(" ", ""), "require")
        return params
    return psycopg.conninfo.conninfo_to_dict(conninfo)


def pg_connection():
    raise SystemExit(
        "PostgreSQL source is RETIRED post-cutover — Azure SQL (KoreNetProd) is authoritative. "
        "Run with --sql-only for a SQL-side census; the parity leg cannot run because the "
        "PostgreSQL estate no longer exists."
    )
    if not conninfo:
        raise SystemExit("KORENET_CRM_PG_CONNECTION_STRING is required (or use --sql-only)")
    params = pg_params(conninfo)
    if not params.get("password") and str(params.get("host", "")).endswith(".postgres.database.azure.com"):
        params["password"] = _azure_token("https://ossrdbms-aad.database.windows.net/.default")
    params.setdefault("sslmode", "require")
    connection = psycopg.connect(**params)
    connection.read_only = True
    return connection


def sql_rows(connection, table: str) -> tuple[list[dict], set]:
    cursor = connection.cursor()
    columns = {row[0] for row in cursor.execute(
        "SELECT c.name FROM sys.columns c WHERE c.object_id = OBJECT_ID(?)", f"{SQL_SCHEMA}.{physical_table(table)}").fetchall()}
    wanted = [c for c in CONTRACT[table] if c in columns]
    if not wanted:  # table absent (e.g. migration not yet applied): reported, never queried
        connection.rollback()
        return [], columns
    cursor.execute(f"SELECT {', '.join('[' + c + ']' for c in wanted)} FROM [{SQL_SCHEMA}].[{physical_table(table)}]")
    rows = [dict(zip(wanted, values)) for values in cursor.fetchall()]
    connection.rollback()
    return rows, columns


def pg_rows(connection, table: str) -> tuple[list[dict], set]:
    from psycopg import sql as pgsql

    with connection.cursor() as cursor:
        cursor.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s", (PG_SCHEMA, table))
        columns = {row[0] for row in cursor.fetchall()}
        wanted = [c for c in CONTRACT[table] if c in columns]
        if not wanted:
            connection.rollback()
            return [], columns
        # jsonb and arrays are read as JSON text so both sides normalize through JSON
        # (PostgreSQL array text "{a,b}" is not JSON; SQL Server stores ["a","b"]).
        projection = pgsql.SQL(", ").join(
            pgsql.SQL("to_jsonb({})::text").format(pgsql.Identifier(c))
            if CONTRACT[table][c]["json"] or CONTRACT[table][c]["sourceType"] == "TEXT[]"
            else pgsql.Identifier(c) for c in wanted)
        cursor.execute(pgsql.SQL("SELECT {} FROM {}.{}").format(projection, pgsql.Identifier(PG_SCHEMA), pgsql.Identifier(table)))
        rows = [dict(zip(wanted, values)) for values in cursor.fetchall()]
    connection.rollback()
    return rows, columns


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--sql-only", action="store_true")
    mode.add_argument("--intelligence-json", type=Path)
    parser.add_argument("--tables")
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    if args.intelligence_json is not None:
        if args.tables:
            parser.error('--tables cannot be used with --intelligence-json')
        from crm_intelligence import _Store

        output = Path(args.out)
        if output.resolve().parent == args.intelligence_json.resolve() and output.name in {
            f'{collection}.json' for collection in _Store.COLLECTIONS
        }:
            parser.error('JSON inventory output must not replace a source collection')
        report = intelligence_json_inventory(args.intelligence_json)
        try:
            with output.open('x', encoding='utf-8') as stream:
                json.dump(report, stream, indent=1)
        except FileExistsError:
            parser.error('JSON inventory output must be a new report file')
        print(json.dumps({
            'status': report['status'],
            'sourceShapeStatus': report['sourceShapeStatus'],
            'migrationReady': False,
        }))
        return 1 if report['status'] == 'FAIL' else 2
    tables = args.tables.split(",") if args.tables else sorted(CONTRACT)
    unknown = [t for t in tables if t not in CONTRACT]
    if unknown:
        raise SystemExit(f"Not contract tables: {unknown}")
    sql = sql_connection()
    pg = None if args.sql_only else pg_connection()
    report = {"generatedAtUtc": dt.datetime.now(dt.timezone.utc).isoformat(), "mode": "sql-only" if pg is None else "parity", "tables": []}
    try:
        server, database = sql.cursor().execute("SELECT @@SERVERNAME, DB_NAME()").fetchone()
        report["sql"] = {"server": server, "database": database, "schema": SQL_SCHEMA}
        if pg is not None:
            with pg.cursor() as cursor:
                cursor.execute("SELECT current_database()")
                report["pg"] = {"database": cursor.fetchone()[0], "schema": PG_SCHEMA}
        for table in tables:
            sql_data, sql_columns = sql_rows(sql, table)
            columns = [c for c in CONTRACT[table] if c in sql_columns]
            pg_snapshot = pg_columns = None
            if pg is not None:
                pg_data, pg_columns = pg_rows(pg, table)
                columns = [c for c in columns if c in pg_columns]
                pg_snapshot = snapshot(pg_data, table, columns)
            entry = compare(table, pg_snapshot, snapshot(sql_data, table, columns), pg_columns, sql_columns)
            entry["comparedColumns"] = len(columns)
            entry["sqlTablePresent"] = bool(sql_columns)
            if pg_columns is not None:
                entry["pgTablePresent"] = bool(pg_columns)
            entry["sqlTablePresent"] = bool(sql_columns)
            if pg_columns is not None:
                entry["pgTablePresent"] = bool(pg_columns)
            entry["sqlTable"] = f"{SQL_SCHEMA}.{physical_table(table)}"
            entry["sqlTableSha256"] = hashlib.sha256("".join(sorted(snapshot(sql_data, table, columns)["digests"].values())).encode()).hexdigest()
            report["tables"].append(entry)
    finally:
        sql.close()
        if pg is not None:
            pg.close()
    statuses = [t["status"] for t in report["tables"]]
    report["status"] = "UNKNOWN" if "UNKNOWN" in statuses else "FAIL" if "FAIL" in statuses else "PASS"
    body = json.dumps(report, indent=1, default=str)
    if args.out == "-":
        print(body)
    else:
        Path(args.out).write_text(body, encoding="utf-8")
    print(json.dumps({"status": report["status"], "tables": len(statuses), "fail": statuses.count("FAIL"), "unknown": statuses.count("UNKNOWN")}))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
