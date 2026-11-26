"""Fail-closed contract tests for the SWIFT GPI status oracle.

The oracle is a money-path read surface: its only safe outputs are real
bank-side evidence or an explicit not-credited response. These tests pin
that contract - no connection string means 503, a query failure is absent
evidence (never credit), and evidence resolves in the declared order.
"""

import os
import sys
import types
from decimal import Decimal
from pathlib import Path

import pytest

# Stub heavy runtime deps so the module logic is exercised in isolation.
_pyodbc = types.ModuleType("pyodbc")
_pyodbc.connect = lambda *a, **k: pytest.fail("no connection should be opened")
sys.modules.setdefault("pyodbc", _pyodbc)

_fastapi = types.ModuleType("fastapi")


class _HTTPException(Exception):
    def __init__(self, status_code, detail=None):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class _FastAPI:
    def __init__(self, *a, **k):
        pass

    def get(self, *a, **k):
        return lambda fn: fn

    def middleware(self, *a, **k):
        return lambda fn: fn


_fastapi.FastAPI = _FastAPI
_fastapi.HTTPException = _HTTPException
sys.modules.setdefault("fastapi", _fastapi)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402


@pytest.fixture(autouse=True)
def _clear_dsn_env(monkeypatch):
    for key in app.DSN_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def test_missing_dsn_fails_closed_with_503():
    with pytest.raises(_HTTPException) as exc:
        app._conn()
    assert exc.value.status_code == 503


def test_normalize_dsn_translates_ado_form(monkeypatch):
    dsn = app._normalize_dsn(
        "Server=sql.example.com;Database=korenet_fabric;User Id=svc;Password=pw"
    )
    assert "server={sql.example.com}" in dsn
    assert "database={korenet_fabric}" in dsn
    assert "uid={svc}" in dsn
    assert "encrypt={yes}" in dsn
    assert "trustservercertificate={no}" in dsn
    assert "applicationintent={ReadOnly}" in dsn


def test_normalize_dsn_quotes_specials():
    dsn = app._normalize_dsn("Server=h;Database=d;User Id=u;Password={p;w}}x}")
    assert "pwd={p;w}}x}" in dsn


@pytest.mark.parametrize(
    "dsn",
    [
        "postgresql://host/db",
        "Host=h;Database=d",
        "Server=h;Database=d;SslMode=Require",
    ],
)
def test_legacy_postgres_configuration_is_rejected(dsn):
    with pytest.raises(ValueError):
        app._normalize_dsn(dsn)


def test_sql_connection_options_and_row_mapping(monkeypatch):
    class RawCursor:
        __slots__ = ()
        description = [("amount",), ("uetr",)]

        def fetchone(self):
            return (Decimal("123456789012345.12345678"), "uetr-1")

    class RawConnection:
        def cursor(self):
            return RawCursor()

    calls = []
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=h;Database=d;Authentication=ActiveDirectoryMsi",
    )
    monkeypatch.setattr(
        app.pyodbc,
        "connect",
        lambda dsn, **kwargs: calls.append((dsn, kwargs)) or RawConnection(),
    )
    connection = app._conn()
    cursor = connection.cursor()
    assert connection._connection.timeout == 15
    assert cursor.fetchone()["amount"] == "123456789012345.12345678"
    assert calls[0][1] == {"timeout": 15, "autocommit": False}


@pytest.mark.parametrize(
    "value, expected",
    [
        ("123456789012345.12345678", "123456789012345.12345678"),
        (0, "0"),
        (None, None),
        ("NaN", None),
    ],
)
def test_credit_amount_preserves_exact_and_unknown_values(value, expected):
    assert (
        app._credited("u", "bank_statement", "ref", {"amount": value})["amount"]
        == expected
    )


class _Cursor:
    """Fake cursor that returns a scripted row per query text."""

    def __init__(self, script):
        self._script = script
        self._last = None
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        assert sql.count("?") == len(params)
        assert "LIMIT" not in sql and "ILIKE" not in sql and "::text" not in sql
        assert sql.strip().startswith("SELECT TOP (")
        for needle, row in self._script.items():
            if needle in sql:
                self._last = row
                return
        self._last = None

    def fetchone(self):
        return self._last

    def fetchall(self):
        return [self._last] if self._last is not None else []


class _Conn:
    def __init__(self, script):
        self._cursor = _Cursor(script)
        self.closed = False
        self.rollbacks = 0

    def cursor(self):
        return self._cursor

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True


def test_bank_ack_is_highest_authority_evidence(monkeypatch):
    conn = _Conn(
        {
            "settlement.bank_ack": {
                "payment_id": "p1",
                "ack_ref": "ACK-123",
                "bank_name": "FNB",
                "ack_at": None,
                "message_type": "MT199",
            },
            # Lower-authority rows also exist but must not be consulted first.
            "EscrowSettlements": {"EscrowId": "E1"},
        }
    )
    monkeypatch.setattr(app, "_conn", lambda: conn)

    out = app.gpi_status("uetr-1")
    assert out["credited"] is True
    assert out["creditBasis"] == "bank_ack"
    assert out["bankReference"] == "ACK-123"
    assert out["bankName"] == "FNB"
    assert conn.closed


def test_no_evidence_reports_not_credited(monkeypatch):
    conn = _Conn({})
    monkeypatch.setattr(app, "_conn", lambda: conn)

    out = app.gpi_status("uetr-missing")
    assert out["credited"] is False
    assert out["creditBasis"] == "none"
    assert out["amount"] is None
    assert conn.closed


def test_query_failure_is_absent_evidence_not_credit(monkeypatch):
    class _BoomCursor:
        def execute(self, sql, params):
            raise RuntimeError("relation missing")

        def fetchone(self):
            return None

    class _BoomConn:
        def __init__(self):
            self.closed = False

        def cursor(self):
            return _BoomCursor()

        def rollback(self):
            pass

        def close(self):
            self.closed = True

    conn = _BoomConn()
    monkeypatch.setattr(app, "_conn", lambda: conn)

    out = app.gpi_status("uetr-x")
    assert out["credited"] is False
    assert out["evidenceErrors"], "per-query failures must be reported"
    assert out["evidenceState"] == "unknown"
    assert all("RuntimeError" in error for error in out["evidenceErrors"])
    assert not any("relation missing" in error for error in out["evidenceErrors"])


def test_all_status_queries_use_tsql_and_bound_parameters(monkeypatch):
    conn = _Conn({})
    monkeypatch.setattr(app, "_conn", lambda: conn)
    out = app.gpi_status("u'etr")
    assert out["evidenceErrors"] == []
    assert len(conn._cursor.calls) == 6
    assert all("u'etr" not in sql for sql, params in conn._cursor.calls)
    assert "nostro_posted = 1" in conn._cursor.calls[4][0]
    assert "[VaultDebitSucceeded] = 1" in conn._cursor.calls[5][0]
    assert "[LegalSignature] IS NOT NULL" in conn._cursor.calls[5][0]


def test_search_queries_use_tsql_and_preserve_empty_state(monkeypatch):
    conn = _Conn({})
    monkeypatch.setattr(app, "_conn", lambda: conn)
    out = app.gpi_search("u'etr")
    assert len(conn._cursor.calls) == 6
    assert out["reconciled"] is False
    assert out["evidenceState"] == "available"
    assert out["evidenceErrors"] == []


def test_search_failures_are_unknown_and_logged_with_correlation(monkeypatch, caplog):
    class FailingCursor:
        def execute(self, sql, params):
            raise RuntimeError("Password=not-for-output")

    conn = _Conn({})
    monkeypatch.setattr(conn, "cursor", lambda: FailingCursor())
    monkeypatch.setattr(app, "_conn", lambda: conn)
    token = app._correlation_id.set("lane3-test")
    try:
        out = app.gpi_search("uetr")
    finally:
        app._correlation_id.reset(token)
    assert out["correlationId"] == "lane3-test"
    assert out["evidenceState"] == "unknown"
    assert all(value is None for value in out["verdict"].values())
    assert len(out["evidenceErrors"]) == 6
    assert "lane3-test" in caplog.text
    assert "not-for-output" not in caplog.text


def test_lower_authority_credit_retains_prior_query_errors(monkeypatch):
    conn = _Conn(
        {"settlement.inward_confirmations": {"amount": "0.00", "currency": "ZAR"}}
    )
    original = conn._cursor.execute

    def execute(sql, params):
        if "settlement.bank_ack" in sql:
            raise RuntimeError("unavailable")
        original(sql, params)

    monkeypatch.setattr(conn._cursor, "execute", execute)
    monkeypatch.setattr(app, "_conn", lambda: conn)
    out = app.gpi_status("uetr")
    assert out["credited"] is True
    assert out["amount"] == "0.00"
    assert out["evidenceState"] == "partial"
    assert out["evidenceErrors"] == ["bank_ack: RuntimeError"]


def test_health_endpoint_is_unconditional():
    out = app.health()
    assert out["status"] == "healthy"
    assert out["service"] == "swift-gpi-oracle"


def test_readyz_fails_closed_without_sql(monkeypatch):
    from fastapi import HTTPException

    for key in app.DSN_ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    with pytest.raises(HTTPException) as exc:
        app.readyz()
    assert exc.value.status_code == 503


def test_readyz_ready_when_sql_answers(monkeypatch):
    executed = []

    class _Cursor:
        def execute(self, sql, params):
            executed.append(sql)

        def fetchone(self):
            return (1,)

    class _Conn:
        closed = False

        def cursor(self):
            return _Cursor()

        def close(self):
            _Conn.closed = True

    monkeypatch.setattr(app, "_conn", lambda: _Conn())
    assert app.readyz()["status"] == "ready"
    assert executed == ["SELECT 1"] and _Conn.closed


def test_container_and_manifest_use_sql_server_only():
    import yaml

    root = Path(__file__).resolve().parents[1]
    dockerfile = (root / "Dockerfile").read_text()
    assert "pyodbc==5.2.0" in dockerfile
    assert "msodbcsql18" in dockerfile
    assert "slim-bookworm" in dockerfile
    assert "psycopg" not in dockerfile
    deployment, service = list(yaml.safe_load_all((root / "k8s.yaml").read_text()))
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert container["env"] == [
        {
            "name": "KORENET_SQL_CONNECTION_STRING",
            "valueFrom": {
                "secretKeyRef": {
                    "name": "korenet-secrets",
                    "key": "KORENET_SQL_CONNECTION_STRING",
                    "optional": True,
                }
            },
        }
    ]
    assert service["spec"]["ports"][0]["targetPort"] == 8080


def test_connection_failure_is_sanitized_and_logged(monkeypatch, caplog):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "Server=h;Database=d")

    def fail(*args, **kwargs):
        raise RuntimeError("Password=not-for-output")

    monkeypatch.setattr(app.pyodbc, "connect", fail)
    with pytest.raises(_HTTPException) as exc:
        app._conn()
    assert exc.value.status_code == 503
    assert "not-for-output" not in str(exc.value)
    assert "not-for-output" not in caplog.text
    assert "sql_connection: RuntimeError" in caplog.text


def test_request_correlation_and_read_audit(caplog):
    import asyncio
    import logging

    request = types.SimpleNamespace(headers={"X-Correlation-ID": "lane3-request"})
    response = types.SimpleNamespace(headers={}, status_code=200)

    async def next_request(request):
        assert app._correlation_id.get() == "lane3-request"
        return response

    with caplog.at_level(logging.INFO, logger="swift-gpi-oracle"):
        assert asyncio.run(app.correlate_request(request, next_request)) is response
    assert response.headers["X-Correlation-ID"] == "lane3-request"
    assert app._correlation_id.get() is None
    assert "gpi.evidence.read" in caplog.text
    assert "lane3-request" in caplog.text
