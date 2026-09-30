"""Fail-closed contract tests for the SWIFT GPI status oracle.

The oracle is a money-path read surface: its only safe outputs are real
bank-side evidence or an explicit not-credited response. These tests pin
that contract - no connection string means 503, a query failure is absent
evidence (never credit), and evidence resolves in the declared order.
"""

import os
import sys
import types
from pathlib import Path

import pytest

# Stub heavy runtime deps so the module logic is exercised in isolation.
_psycopg2 = types.ModuleType("psycopg2")
_psycopg2_extras = types.ModuleType("psycopg2.extras")
_psycopg2_extras.RealDictCursor = object
_psycopg2.extras = _psycopg2_extras
_psycopg2.connect = lambda *a, **k: pytest.fail("no connection should be opened")
sys.modules.setdefault("psycopg2", _psycopg2)
sys.modules.setdefault("psycopg2.extras", _psycopg2_extras)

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
        "Server=pg.example.com;Database=korenet_fabric;User Id=svc;Password=pw;SslMode=Require"
    )
    assert "host='pg.example.com'" in dsn
    assert "dbname='korenet_fabric'" in dsn
    assert "user='svc'" in dsn
    assert "sslmode='require'" in dsn


def test_normalize_dsn_quotes_specials():
    dsn = app._normalize_dsn("Server=h;User Id=u;Password=p'w")
    assert "password='p\\'w'" in dsn


class _Cursor:
    """Fake cursor that returns a scripted row per query text."""

    def __init__(self, script):
        self._script = script
        self._last = None

    def execute(self, sql, params):
        for needle, row in self._script.items():
            if needle in sql:
                self._last = row
                return
        self._last = None

    def fetchone(self):
        return self._last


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
    assert out["amount"] == 0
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


def test_health_endpoint_is_unconditional():
    out = app.health()
    assert out["status"] == "healthy"
    assert out["service"] == "swift-gpi-oracle"
