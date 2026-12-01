"""Disposable Azure SQL databases for real-SQL tests (replaces SQL Server LocalDB).

Opt-in via ``KORENET_RUN_AZURE_SQL_TESTS=true``. Every connection is Entra
token-authenticated through ``azure.identity.DefaultAzureCredential`` (``az
login`` locally, Workload Identity in-cluster); no password path exists.
Databases are created as Basic edition and must match the ``*Test_<hex>`` name
guard, so this helper can never create, touch or drop a production database.

Typical use::

    from korenet_infrastructure.testing.azure_sql import disposable_database

    @pytest.fixture
    def sql_database(monkeypatch):
        with disposable_database("KoreTreasurySqlStoreTest", monkeypatch) as db:
            db.execute_file(Path("sql/001_treasury_events.sql"))
            monkeypatch.setenv("KORETREASURY_SQL_CONNECTION_STRING", db.dsn)
            yield db.dsn

``disposable_database`` also patches ``pyodbc.connect`` for the test so that
stores opening the returned DSN themselves (plain ``pyodbc.connect(dsn)``)
transparently receive the access token. Production code paths are unchanged.
"""

from __future__ import annotations

import os
import re
import struct
import threading
import time
import uuid
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator, Optional

import pytest

OPT_IN_VARIABLE = "KORENET_RUN_AZURE_SQL_TESTS"
SERVER_VARIABLE = "KORENET_SQL_TEST_SERVER"
DEFAULT_SERVER = "korenet-sql-san-prod.database.windows.net"
_SQL_SCOPE = "https://database.windows.net/.default"
_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN
_TEST_DB = re.compile(r"^[A-Za-z][A-Za-z0-9]*Test_[0-9a-fA-F]{8,32}$")
_DRIVERS = ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server")

_TOKEN_LOCK = threading.Lock()
_TOKEN: dict = {"struct": None, "expires_on": 0.0}


def enabled() -> bool:
    return os.environ.get(OPT_IN_VARIABLE, "").lower() == "true"


def require_enabled() -> None:
    if not enabled():
        pytest.skip(f"Set {OPT_IN_VARIABLE}=true to run disposable Azure SQL tests")


def server() -> str:
    value = os.environ.get(SERVER_VARIABLE, "").strip() or DEFAULT_SERVER
    if not value.lower().endswith(".database.windows.net"):
        pytest.fail(f"{SERVER_VARIABLE} must be an Azure SQL FQDN")
    return value


def driver() -> str:
    import pyodbc

    installed = set(pyodbc.drivers())
    for name in _DRIVERS:
        if name in installed:
            return name
    pytest.fail("A Microsoft ODBC Driver for SQL Server (17/18) is required")


def dsn_for(database: str, *, with_driver: bool = True) -> str:
    parts = [
        f"Server=tcp:{server()},1433",
        f"Database={database}",
        "Encrypt=yes",
        "TrustServerCertificate=no",
        "Connection Timeout=30",
    ]
    if with_driver:
        parts.insert(0, f"DRIVER={{{driver()}}}")
    return ";".join(parts) + ";"


def token_attrs() -> dict:
    with _TOKEN_LOCK:
        if _TOKEN["struct"] is None or time.time() > _TOKEN["expires_on"] - 300:
            from azure.identity import DefaultAzureCredential

            access = DefaultAzureCredential(
                exclude_interactive_browser_credential=True
            ).get_token(_SQL_SCOPE)
            raw = access.token.encode("utf-16-le")
            _TOKEN["struct"] = struct.pack(f"<I{len(raw)}s", len(raw), raw)
            _TOKEN["expires_on"] = float(access.expires_on)
        return {_TOKEN_ATTR: _TOKEN["struct"]}


def needs_token(dsn: str) -> bool:
    low = dsn.lower()
    return "database.windows.net" in low and not re.search(
        r"(?:^|;)\s*(authentication|pwd|password|trusted_connection)\s*=", low
    )


def connect(dsn: str, *, autocommit: bool = True, timeout: int = 30):
    import pyodbc

    if "(localdb)" in dsn.lower():
        raise ValueError(
            "Azure SQL is required for real-SQL tests; LocalDB is not supported"
        )
    return pyodbc.connect(
        dsn, autocommit=autocommit, timeout=timeout, attrs_before=token_attrs()
    )


class DisposableDatabase:
    def __init__(self, name: str) -> None:
        self.name = name
        self.dsn = dsn_for(name)

    def connect(self, *, autocommit: bool = True):
        return connect(self.dsn, autocommit=autocommit)

    def execute(self, sql: str, *params) -> None:
        with closing(self.connect()) as conn:
            cur = conn.cursor()
            cur.execute(sql, *params)
            while cur.nextset():
                pass

    def execute_file(self, path: Path, times: int = 1) -> None:
        text = Path(path).read_text(encoding="utf-8-sig")
        for _ in range(times):
            self.execute(text)

    def scalar(self, sql: str, *params):
        with closing(self.connect()) as conn:
            row = conn.cursor().execute(sql, *params).fetchone()
            return None if row is None else row[0]


def _patch_pyodbc(monkeypatch) -> None:
    """Route store-owned ``pyodbc.connect(dsn)`` calls through token auth."""
    import pyodbc

    original = pyodbc.connect

    def patched(*args, **kwargs):
        dsn = args[0] if args else kwargs.get("connstring") or kwargs.get("dsn") or ""
        if isinstance(dsn, str) and "(localdb)" in dsn.lower():
            raise ValueError(
                "Azure SQL is required for real-SQL tests; LocalDB is not supported"
            )
        if isinstance(dsn, str) and needs_token(dsn) and "attrs_before" not in kwargs:
            kwargs["attrs_before"] = token_attrs()
        return original(*args, **kwargs)

    monkeypatch.setattr(pyodbc, "connect", patched)


@contextmanager
def disposable_database(
    prefix: str,
    monkeypatch=None,
    *,
    collation: Optional[str] = None,
    schema: Optional[str] = None,
) -> Iterator[DisposableDatabase]:
    """Create a fresh Basic-edition test database; drop it on exit."""
    require_enabled()
    name = f"{prefix}_{uuid.uuid4().hex[:16]}"
    if not _TEST_DB.match(name):
        pytest.fail(f"'{name}' is not a disposable test database name")
    if collation and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", collation):
        pytest.fail("Invalid test database collation")
    if monkeypatch is not None:
        _patch_pyodbc(monkeypatch)

    admin = connect(dsn_for("master"))
    created = False
    try:
        if admin.cursor().execute("SELECT DB_ID(?)", name).fetchone()[0] is not None:
            pytest.fail("Disposable test database already exists; refusing to reuse it")
        collate = f" COLLATE {collation}" if collation else ""
        admin.cursor().execute(
            f"CREATE DATABASE [{name}]{collate} (EDITION = 'Basic', SERVICE_OBJECTIVE = 'Basic', MAXSIZE = 100 MB)"
        )
        created = True
        db = DisposableDatabase(name)
        deadline = time.time() + 300
        while True:
            try:
                db.connect().close()
                break
            except Exception:
                if time.time() > deadline:
                    raise
                time.sleep(5)
        if schema:
            db.execute(f"CREATE SCHEMA [{schema}];")
        yield db
    finally:
        try:
            if created:
                for attempt in range(12):
                    try:
                        admin.cursor().execute(f"DROP DATABASE IF EXISTS [{name}]")
                        break
                    except Exception:
                        if attempt == 11:
                            raise
                        time.sleep(5)
        finally:
            admin.close()
