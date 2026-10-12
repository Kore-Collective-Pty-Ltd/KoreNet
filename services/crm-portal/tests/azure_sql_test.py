"""Disposable SQL Server databases for CRM portal real-SQL tests.

Replaces the former SQL Server LocalDB fixtures. Entra token auth only
(az login locally, Workload Identity in-cluster). Opt-in: tests skip unless
``CRM_TEST_AZURE_SQL=1`` (server defaults to korenet-sql-san-prod; override
with ``KORENET_SQL_TEST_SERVER``). Only ``KoreNet*Test_<hex>`` databases can be
created or dropped.

``CRM_TEST_LOCALDB=1`` selects the fixed local MSSQLLocalDB instance instead,
using Windows integrated authentication and no Azure connections. Each test
database is uniquely named and only a successfully created database is dropped.
"""

from __future__ import annotations

import os
import re
import struct
import time
import uuid
from contextlib import contextmanager

import pyodbc
import pytest

_SCOPE = "https://database.windows.net/.default"
_TOKEN_ATTR = 1256
_DEFAULT_SERVER = "korenet-sql-san-prod.database.windows.net"
_TEST_DB = re.compile(r"^KoreNet[A-Za-z]*Test_[0-9a-fA-F]{8,32}$")


def _driver() -> str:
    for name in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server"):
        if name in pyodbc.drivers():
            return name
    pytest.fail(
        "A Microsoft SQL Server ODBC driver is required for Azure SQL validation"
    )


def _server() -> str:
    server = os.environ.get("KORENET_SQL_TEST_SERVER", "").strip() or _DEFAULT_SERVER
    if not server.lower().endswith(".database.windows.net"):
        pytest.fail("KORENET_SQL_TEST_SERVER must be an Azure SQL FQDN")
    return server


def dsn_for(database: str) -> str:
    return (
        f"DRIVER={{{_driver()}}};SERVER=tcp:{_server()},1433;DATABASE={database};"
        "Encrypt=yes;TrustServerCertificate=no;"
    )


def _token_attrs() -> dict:
    from azure.identity import DefaultAzureCredential

    token = (
        DefaultAzureCredential(exclude_interactive_browser_credential=True)
        .get_token(_SCOPE)
        .token
    )
    exptoken = b"".join(bytes([b, 0]) for b in token.encode())
    return {_TOKEN_ATTR: struct.pack(f"<i{len(exptoken)}s", len(exptoken), exptoken)}


def connect(dsn: str, autocommit: bool = True, timeout: int = 30):
    if "SERVER=(localdb)\\MSSQLLocalDB;" in dsn:
        if os.environ.get("CRM_TEST_LOCALDB") != "1":
            raise RuntimeError("LocalDB test connections require explicit opt-in")
        return pyodbc.connect(dsn, autocommit=autocommit, timeout=timeout)
    return pyodbc.connect(
        dsn, autocommit=autocommit, timeout=timeout, attrs_before=_token_attrs()
    )


@contextmanager
def disposable_database(prefix: str, collation: str | None = None):
    """Yield ``(dsn, connect)`` for a fresh explicitly opted-in test database."""
    if os.environ.get("CRM_TEST_LOCALDB") == "1":
        name = f"{prefix}_{uuid.uuid4().hex}"
        if not _TEST_DB.fullmatch(name):
            raise ValueError("Invalid disposable SQL test database name")
        if collation and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", collation):
            raise ValueError("Invalid test database collation")
        local_dsn = (
            f"DRIVER={{{_driver()}}};SERVER=(localdb)\\MSSQLLocalDB;"
            "DATABASE=master;Trusted_Connection=yes;Encrypt=no;"
        )
        admin = connect(local_dsn)
        created = False
        try:
            collate = f" COLLATE {collation}" if collation else ""
            admin.execute(f"CREATE DATABASE [{name}]{collate}")
            created = True
            yield local_dsn.replace("DATABASE=master;", f"DATABASE={name};"), connect
        finally:
            try:
                if created:
                    admin.execute(f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
                    admin.execute(f"DROP DATABASE [{name}]")
            finally:
                admin.close()
        return
    if os.environ.get("CRM_TEST_AZURE_SQL") != "1":
        pytest.skip("Opt-in disposable SQL check (CRM_TEST_LOCALDB=1 or CRM_TEST_AZURE_SQL=1)")
    name = f"{prefix}_{uuid.uuid4().hex}"
    assert _TEST_DB.match(name), name
    admin = connect(dsn_for("master"))
    collate = f" COLLATE {collation}" if collation else ""
    admin.execute(
        f"CREATE DATABASE [{name}]{collate} (EDITION = 'Basic', SERVICE_OBJECTIVE = 'Basic', MAXSIZE = 100 MB)"
    )
    dsn = dsn_for(name)
    try:
        deadline = time.time() + 300
        while True:
            try:
                connect(dsn).close()
                break
            except pyodbc.Error:
                if time.time() > deadline:
                    raise
                time.sleep(5)
        yield dsn, connect
    finally:
        for attempt in range(12):
            try:
                admin.execute(f"DROP DATABASE IF EXISTS [{name}]")
                break
            except pyodbc.Error:
                if attempt == 11:
                    raise
                time.sleep(5)
        admin.close()
