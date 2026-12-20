"""Tests for the read-only PostgreSQL source (pcr.pg_source).

The low-level DB call ``_pg_query_sync`` is monkeypatched so these run with no
live database. They assert the honest confirmation mapping and fail-closed paths.
"""

from __future__ import annotations

import dataclasses
from typing import Any, Dict, List

from pcr import pg_source
from pcr.config import Settings
from pcr.models import ConfirmationEvidence, PendingPayment


def _settings() -> Settings:
    return dataclasses.replace(
        Settings(),
        pg_connection_string="Server=offline;Database=fixture;Trusted_Connection=yes",
    )


def test_disabled_without_connection_string() -> None:
    src = pg_source.PgSources(Settings())
    assert src.enabled is False
    assert src.get_pending_payments(10) == []
    assert src.get_evidence("11111111-2222-4333-8444-555555555555") is None


def test_evidence_returns_real_reference(monkeypatch) -> None:
    def fake_query(
        conn: str, sql: str, params: Dict[str, Any], t: int
    ) -> List[Dict[str, Any]]:
        assert params["uetr"] == "ac61198a-ed96-43b8-91e2-63c625a253df"
        return [
            {
                "uetr": params["uetr"],
                "settlement_reference": "SREF-20250809-000106",
                "bank_swift": "CITIUS33",
                "settlement_status": "Settled",
                "status": "Settled",
            }
        ]

    monkeypatch.setattr(pg_source, "_pg_query_sync", fake_query)
    ev = pg_source.PgSources(_settings()).get_evidence(
        "ac61198a-ed96-43b8-91e2-63c625a253df"
    )
    assert isinstance(ev, ConfirmationEvidence)
    assert ev.bank_reference == "SREF-20250809-000106"
    assert ev.source == "pg.settlement_transactions"
    assert ev.evidence_ref == "Settled"


def test_evidence_none_when_no_genuine_row(monkeypatch) -> None:
    # The SQL already excludes synthetic rows, so a placeholder-only payment
    # yields zero rows -> no evidence (never a fabricated confirmation).
    monkeypatch.setattr(pg_source, "_pg_query_sync", lambda *a, **k: [])
    ev = pg_source.PgSources(_settings()).get_evidence(
        "11111111-2222-4333-8444-555555555555"
    )
    assert ev is None


def test_evidence_fail_closed_on_error(monkeypatch) -> None:
    def boom(*a, **k):
        raise RuntimeError("connection refused")

    monkeypatch.setattr(pg_source, "_pg_query_sync", boom)
    assert (
        pg_source.PgSources(_settings()).get_evidence(
            "ac61198a-ed96-43b8-91e2-63c625a253df"
        )
        is None
    )


def test_pending_maps_rows(monkeypatch) -> None:
    def fake_query(
        conn: str, sql: str, params: Dict[str, Any], t: int
    ) -> List[Dict[str, Any]]:
        assert params["limit"] <= 500
        assert params["window_minutes"] == 2880  # default 48h recent-dispatch window
        return [
            {
                "uetr": "dead0000-0000-4000-8000-000000000001",
                "status": "PENDING",
                "settlement_status": "PENDING",
                "settlement_reference": None,
                "bank_swift": None,
                "amount": 250000,
                "currency": "USD",
                "beneficiary_bic": None,
                "created_at": None,
                "age_minutes": 45,
            }
        ]

    monkeypatch.setattr(pg_source, "_pg_query_sync", fake_query)
    out = pg_source.PgSources(_settings()).get_pending_payments(10)
    assert len(out) == 1
    assert isinstance(out[0], PendingPayment)
    assert out[0].uetr == "dead0000-0000-4000-8000-000000000001"
    assert out[0].amount == "250000"  # exact string, never float
    assert out[0].currency == "USD"
    assert out[0].age_minutes == 45  # computed in SQL, surfaced to the engine
    assert out[0].source == "pg.settlement_transactions"


def test_pending_fail_closed_on_error(monkeypatch) -> None:
    def boom(*a, **k):
        raise RuntimeError("statement timeout")

    monkeypatch.setattr(pg_source, "_pg_query_sync", boom)
    assert pg_source.PgSources(_settings()).get_pending_payments(10) == []


def test_historical_union_maps_payment_missing_from_legacy(monkeypatch) -> None:
    def fake_query(
        conn: str, sql: str, params: Dict[str, Any], timeout: int
    ) -> List[Dict[str, Any]]:
        assert "payments_sa.transactions" in sql
        assert params["bank_bics"] == ["FIRNZAJJ", "SBZAZAJJ"]
        return [
            {
                "uetr": "44444444-4444-4444-8444-444444444444",
                "source_id": "KORE-SA-1",
                "amount": 100,
                "currency": "ZAR",
                "beneficiary_bic": "FIRNZAJJ",
                "created_at": None,
                "source": "pg.payments_sa.transactions",
                "age_minutes": 500,
            }
        ]

    monkeypatch.setattr(pg_source, "_pg_query_sync", fake_query)
    payments = pg_source.PgSources(_settings()).get_historical_unconfirmed_payments(
        ["SBZAZAJJ", "FIRNZAJJ"], 50
    )
    assert len(payments) == 1
    assert payments[0].uetr == "44444444-4444-4444-8444-444444444444"
    assert payments[0].beneficiary_bic == "FIRNZAJJ"
    assert payments[0].source == "pg.payments_sa.transactions"


def test_postgres_failure_emits_structured_error_context(monkeypatch):
    errors = []

    def boom(*_args, **_kwargs):
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(pg_source, "_pg_query_sync", boom)
    monkeypatch.setattr(
        pg_source,
        "emit_error",
        lambda *_args, **kwargs: errors.append(kwargs),
    )

    src = pg_source.PgSources(_settings())
    assert (
        src.get_evidence(
            "11111111-2222-4333-8444-555555555555",
            correlation_id="corr-pg",
            causation_id="cause-pg",
        )
        is None
    )
    assert errors == [
        {
            "code": "EVIDENCE_SQL_SOURCE_FAILED",
            "message": "SQL Server evidence lookup failed (fail-closed): RuntimeError",
            "correlation_id": "corr-pg",
            "causation_id": "cause-pg",
            "category": "settlement",
        }
    ]


def test_normalize_rejects_postgres() -> None:
    import pytest

    with pytest.raises(ValueError):
        pg_source._normalize_conn("postgresql://offline/fixture")
    with pytest.raises(ValueError):
        pg_source._normalize_conn("Host=offline;Database=fixture")


def test_normalize_odbc() -> None:
    cs = "Server=offline;Database=fixture;Trusted_Connection=yes"
    info = pg_source._normalize_conn(cs)
    assert "server=offline;database=fixture" in info
    assert "ODBC Driver 18 for SQL Server" in info
    assert "encrypt=yes" in info
    assert "trustservercertificate=no" in info
    assert "applicationintent=ReadOnly" in info


def test_sql_config_ignores_legacy_environment(monkeypatch) -> None:
    monkeypatch.delenv("SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING_ODBC", raising=False)
    monkeypatch.setenv("POSTGRES_CONNECTION_STRING", "postgresql://offline/fixture")
    assert Settings().pg_connection_string == ""
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING", "Server=offline;Database=fixture"
    )
    assert Settings().pg_connection_string == "Server=offline;Database=fixture"


def test_sql_config_prefers_odbc_connection_string(monkeypatch) -> None:
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING",
        "Server=offline;Database=fixture;Authentication=Active Directory Default",
    )
    monkeypatch.setenv(
        "KORENET_SQL_CONNECTION_STRING_ODBC",
        "Driver={ODBC Driver 18 for SQL Server};Server=offline;Database=fixture",
    )
    assert Settings().pg_connection_string.startswith("Driver={ODBC Driver 18")


def test_pyodbc_connect_retries_transient_login_timeout(monkeypatch) -> None:
    import sys
    from types import SimpleNamespace

    class OperationalError(Exception):
        pass

    calls = []

    class Connection:
        pass

    def connect(*args, **kwargs):
        calls.append((args, kwargs))
        if len(calls) == 1:
            raise OperationalError("HYT00")
        return Connection()

    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=connect, OperationalError=OperationalError),
    )
    monkeypatch.setattr(pg_source.time, "sleep", lambda _: None)
    conn = pg_source._connect_pyodbc(
        "Server=offline;Database=fixture;UID=u;PWD=p", 1501
    )
    assert isinstance(conn, Connection)
    assert len(calls) == 2
    assert calls[0][1] == {"autocommit": False, "timeout": 2}


def test_pyodbc_connect_does_not_retry_permanent_login_failure(monkeypatch) -> None:
    import sys
    from types import SimpleNamespace

    import pytest

    class OperationalError(Exception):
        pass

    calls = []

    def connect(*args, **kwargs):
        calls.append((args, kwargs))
        raise OperationalError("28000")

    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=connect, OperationalError=OperationalError),
    )
    with pytest.raises(OperationalError):
        pg_source._connect_pyodbc("Server=offline;Database=fixture;UID=u;PWD=p", 1501)
    assert len(calls) == 1


def test_pyodbc_entra_token_strips_driver_spn_credentials(monkeypatch) -> None:
    import sys
    from types import SimpleNamespace

    calls = []

    class Connection:
        pass

    def connect(*args, **kwargs):
        calls.append((args, kwargs))
        return Connection()

    class Provider:
        def token_struct(self):
            return b"token-struct"

    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=connect))
    monkeypatch.setattr(pg_source, "_token_provider", lambda: Provider())
    conn = pg_source._connect_pyodbc(
        "Driver={ODBC Driver 18 for SQL Server};Server=offline;Database=fixture;"
        "Authentication=ActiveDirectoryServicePrincipal;UID=client-id;PWD=secret",
        1501,
    )
    assert isinstance(conn, Connection)
    conn_string = calls[0][0][0]
    assert "UID=" not in conn_string
    assert "PWD=" not in conn_string
    assert "Authentication=" not in conn_string
    assert "secret" not in conn_string
    assert calls[0][1]["attrs_before"] == {1256: b"token-struct"}


def test_odbc_rejects_unsafe_and_ambiguous_options():
    import pytest

    for suffix in (
        "Encrypt=no",
        "TrustServerCertificate=yes",
        "ApplicationIntent=ReadWrite",
        "Driver={ODBC Driver 17 for SQL Server}",
        "Server=other",
        "Host=other",
    ):
        with pytest.raises(ValueError):
            pg_source._normalize_conn("Server=offline;Database=fixture;" + suffix)
    normalized = pg_source._normalize_conn(
        "Server=offline;Initial Catalog=fixture;Password={semi;brace}}value}"
    )
    assert "pwd={semi;brace}}value}" in normalized


def test_invalid_evidence_is_not_confirmation(monkeypatch):
    uetr = "11111111-2222-4333-8444-555555555555"
    for reference, bic, row_uetr in (
        (uetr, "CITIUS33", uetr),
        ("REF", " ", uetr),
        (" ", "CITIUS33", uetr),
        ("REF", "CITIUS33", "other"),
    ):
        monkeypatch.setattr(
            pg_source,
            "_pg_query_sync",
            lambda *args: [
                {
                    "uetr": row_uetr,
                    "settlement_reference": reference,
                    "bank_swift": bic,
                }
            ],
        )
        assert pg_source.PgSources(_settings()).get_evidence(uetr) is None


def test_sql_timestamp_text_and_exact_amount_are_preserved(monkeypatch):
    from decimal import Decimal

    timestamp = "2026-10-11T05:06:07.1234567+02:00"
    amount = Decimal("12345678901234567890.12345678")
    monkeypatch.setattr(
        pg_source,
        "_pg_query_sync",
        lambda *args: [
            {
                "uetr": "11111111-2222-4333-8444-555555555555",
                "created_at": timestamp,
                "amount": amount,
                "currency": "ZAR",
                "beneficiary_bic": "CITIUS33",
                "source_id": "source-original",
                "source": "pg.payments_sa.transactions",
            }
        ],
    )
    source = pg_source.PgSources(_settings())
    for payment in (
        source.get_pending_payments(1)[0],
        source.get_historical_unconfirmed_payments(["CITIUS33"], 1)[0],
    ):
        assert payment.dispatched_at == timestamp
        assert payment.amount == "12345678901234567890.12345678"
        assert payment.age_minutes is None


def test_odbc_static_queries_parameters_cleanup_and_exact_values(monkeypatch):
    import json
    import sys
    from decimal import Decimal
    from types import SimpleNamespace

    import pytest

    calls = []
    connections = []

    class Cursor:
        description = [("amount",), ("missing",)]

        def execute(self, sql, params):
            calls.append((sql, params))
            if fail[0]:
                raise RuntimeError("query failed")

        def fetchall(self):
            return [(Decimal("12345678901234567890.12345678"), None)]

        def close(self):
            calls.append("cursor-close")

    class Connection:
        def cursor(self):
            return Cursor()

        def rollback(self):
            calls.append("rollback")

        def close(self):
            calls.append("connection-close")

    def connect(connection_string, **kwargs):
        connections.append((connection_string, kwargs))
        return Connection()

    fail = [False]
    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=connect))
    connection_string = _settings().pg_connection_string
    cases = [
        (pg_source._PENDING_SQL, {"limit": 4, "window_minutes": 2880}, (4, 2880)),
        (pg_source._EVIDENCE_SQL, {"uetr": "quote'--"}, ("quote'--",)),
        (
            pg_source._HISTORICAL_UNCONFIRMED_SQL,
            {"limit": 4, "bank_bics": ["CITIUS33"]},
            (json.dumps(["CITIUS33"]), json.dumps(["CITIUS33"]), 4),
        ),
    ]
    for sql, params, expected in cases:
        calls.clear()
        result = pg_source._pg_query_sync(connection_string, sql, params, 1501)
        assert result[0]["amount"] == Decimal("12345678901234567890.12345678")
        assert result[0]["missing"] is None
        assert calls[0] == (sql, expected)
        assert sql.count("?") == len(expected)
        assert calls[-3:] == ["cursor-close", "rollback", "connection-close"]
        assert connections[-1][1] == {"autocommit": False, "timeout": 2}
    fail[0] = True
    with pytest.raises(RuntimeError):
        pg_source._pg_query_sync(
            connection_string, pg_source._EVIDENCE_SQL, {"uetr": "U1"}, 1000
        )
    assert calls[-3:] == ["cursor-close", "rollback", "connection-close"]
    with pytest.raises(ValueError):
        pg_source._pg_query_sync(
            connection_string, "DELETE FROM dbo.settlement_transactions", {}, 1000
        )
