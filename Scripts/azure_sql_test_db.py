"""Disposable Azure SQL test databases (replaces SQL Server LocalDB fixtures).

Every connection is Entra token-authenticated through azure-identity
(``az login`` locally, Workload Identity in-cluster); no password path exists.
Databases are created as Basic edition and must match the test-name guard, so
this helper can never create, touch or drop a production database.

Usage (subcommands):
  create   --database KoreAcademySqlTest_ab12   -> prints an ODBC connection string
  exec     --database X --file path.sql [--file ...]
  scalar   --database X --query "SELECT COUNT(*) ..."
  drop     --database X
  conn     --database X                          -> prints the ODBC connection string
"""

from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
import time

SQL_SCOPE = "https://database.windows.net/.default"
_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN
_DRIVERS = ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")
DEFAULT_SERVER = "korenet-sql-san-prod.database.windows.net"
# Disposable test databases only. Anything else is refused before a connection is opened.
TEST_DB_PATTERN = re.compile(r"^Kore(Net|Academy)[A-Za-z]*Test_[0-9a-fA-F]{8,32}$")


def server() -> str:
    value = os.environ.get("KORENET_SQL_TEST_SERVER", "").strip() or DEFAULT_SERVER
    if not value.lower().endswith(".database.windows.net"):
        raise SystemExit(
            "FAIL-CLOSED: KORENET_SQL_TEST_SERVER must be an Azure SQL FQDN"
        )
    return value


def guard(database: str) -> str:
    if not TEST_DB_PATTERN.match(database):
        raise SystemExit(
            f"FAIL-CLOSED: '{database}' is not a disposable test database name"
        )
    return database


def driver() -> str:
    import pyodbc

    installed = {d.lower(): d for d in pyodbc.drivers()}
    for d in _DRIVERS:
        if d.lower() in installed:
            return installed[d.lower()]
    raise SystemExit("FAIL-CLOSED: no Microsoft ODBC Driver for SQL Server installed")


def odbc_connection_string(database: str, with_driver: bool = True) -> str:
    parts = [
        f"Server=tcp:{server()},1433",
        f"Database={database}",
        "Encrypt=yes",
        "TrustServerCertificate=no",
        "Connection Timeout=30",
    ]
    if with_driver:
        parts.insert(0, f"Driver={{{driver()}}}")
    return ";".join(parts) + ";"


def token_attrs() -> dict:
    from azure.identity import DefaultAzureCredential

    token = (
        DefaultAzureCredential(exclude_interactive_browser_credential=True)
        .get_token(SQL_SCOPE)
        .token
    )
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return {_TOKEN_ATTR: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)}


def connect(database: str, autocommit: bool = True):
    import pyodbc

    return pyodbc.connect(
        odbc_connection_string(database),
        attrs_before=token_attrs(),
        autocommit=autocommit,
        timeout=30,
    )


def create(database: str) -> None:
    guard(database)
    with connect("master") as conn:
        cur = conn.cursor()
        if cur.execute("SELECT DB_ID(?)", database).fetchone()[0] is not None:
            raise SystemExit(
                "FAIL-CLOSED: test database already exists; refusing to reuse it"
            )
        cur.execute(
            f"CREATE DATABASE [{database}] (EDITION = 'Basic', SERVICE_OBJECTIVE = 'Basic', MAXSIZE = 100 MB)"
        )
    # Azure provisions asynchronously; wait until the database accepts connections.
    deadline = time.time() + 300
    while True:
        try:
            with connect(database) as conn:
                conn.cursor().execute("SELECT 1").fetchone()
            return
        except Exception:
            if time.time() > deadline:
                raise SystemExit(
                    "FAIL-CLOSED: test database did not come online within 300s"
                )
            time.sleep(5)


def drop(database: str) -> None:
    guard(database)
    with connect("master") as conn:
        cur = conn.cursor()
        for attempt in range(12):
            try:
                cur.execute(f"DROP DATABASE IF EXISTS [{database}]")
                return
            except Exception:
                if attempt == 11:
                    raise
                time.sleep(5)


def exec_files(database: str, files: list[str]) -> None:
    guard(database)
    with connect(database, autocommit=True) as conn:
        cur = conn.cursor()
        for path in files:
            with open(path, "r", encoding="utf-8-sig") as fh:
                cur.execute(fh.read())
            while cur.nextset():
                pass


def exec_query(database: str, query: str) -> None:
    guard(database)
    with connect(database) as conn:
        cur = conn.cursor()
        cur.execute(query)
        while cur.nextset():
            pass


def scalar(database: str, query: str):
    guard(database)
    with connect(database) as conn:
        row = conn.cursor().execute(query).fetchone()
        return None if row is None else row[0]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="azure_sql_test_db")
    ap.add_argument(
        "command", choices=["create", "drop", "exec", "scalar", "conn", "query"]
    )
    ap.add_argument("--database", required=True)
    ap.add_argument("--file", action="append", default=[])
    ap.add_argument("--query")
    ap.add_argument(
        "--expect-fail-code",
        type=int,
        help="for exec/query: succeed only if SQL raises this error number",
    )
    args = ap.parse_args(argv)
    try:
        if args.command == "create":
            create(args.database)
            print(odbc_connection_string(args.database))
        elif args.command == "drop":
            drop(args.database)
        elif args.command in ("exec", "query"):
            try:
                if args.command == "exec":
                    exec_files(args.database, args.file)
                else:
                    exec_query(args.database, args.query)
            except Exception as exc:
                if args.expect_fail_code and str(args.expect_fail_code) in str(exc):
                    print(json.dumps({"expectedFailure": args.expect_fail_code}))
                    return 0
                raise
            else:
                if args.expect_fail_code:
                    raise SystemExit(
                        f"expected SQL error {args.expect_fail_code} but the statement succeeded"
                    )
        elif args.command == "scalar":
            print(scalar(args.database, args.query))
        elif args.command == "conn":
            print(odbc_connection_string(args.database))
    except SystemExit:
        raise
    except Exception as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
