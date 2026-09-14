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
        Settings(), pg_connection_string="postgresql://u:p@h:5432/db"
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
    # SREF-20250809-000106 is our own sequence number, not a reference a bank assigned.
    assert ev.bank_sourced is False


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
            "code": "EVIDENCE_POSTGRES_SOURCE_FAILED",
            "message": "postgres evidence lookup failed (fail-closed): database unavailable",
            "correlation_id": "corr-pg",
            "causation_id": "cause-pg",
            "category": "settlement",
        }
    ]


def test_normalize_uri_passthrough() -> None:
    uri = "postgresql://u:p@h:5432/db?sslmode=require"
    assert pg_source._normalize_conn(uri) == {"conninfo": uri}


def test_normalize_dotnet_style() -> None:
    cs = "Host=h.postgres.database.azure.com;Port=5432;Database=korenet;Username=admin;Password=s3cr3t;Ssl Mode=Require"
    info = pg_source._normalize_conn(cs)["conninfo"]
    assert "host=h.postgres.database.azure.com" in info
    assert "dbname=korenet" in info
    assert "user=admin" in info
    assert "password=s3cr3t" in info
    assert "sslmode=require" in info


def test_normalize_dotnet_defaults_ssl_require() -> None:
    cs = "Host=h;Database=db;Username=u;Password=p"
    info = pg_source._normalize_conn(cs)["conninfo"]
    assert "sslmode=require" in info


# --- Sender BIC resolved from the SENDING ACCOUNT ---------------------------


def test_pending_sql_resolves_sender_from_sending_account() -> None:
    """The sender is joined from the bank holding the sending account, and is
    only accepted when exactly one bank holds it."""
    sql = pg_source._PENDING_SQL
    assert "public.nostro_accounts" in sql
    assert "n.account_number = st.account_number" in sql
    # Fail-closed on ambiguity: more than one distinct BIC yields no row.
    assert "HAVING count(DISTINCT upper(btrim(n.swift_code))) = 1" in sql
    # The vault is never used to infer a sender.
    assert "vault_id" not in sql


def test_historical_sql_resolves_sender_per_branch() -> None:
    sql = pg_source._HISTORICAL_UNCONFIRMED_SQL
    assert "n.account_number = st.account_number" in sql
    assert "n.account_number = t.debtor_account_number" in sql
    assert sql.count("HAVING count(DISTINCT upper(btrim(n.swift_code))) = 1") == 2
    assert "vault_id" not in sql


def test_pending_payment_carries_resolved_sender(monkeypatch) -> None:
    def fake_query(
        conn: str, sql: str, params: Dict[str, Any], t: int
    ) -> List[Dict[str, Any]]:
        return [
            {
                "uetr": "ac61198a-ed96-43b8-91e2-63c625a253df",
                "beneficiary_bic": "CITIUS33",
                "sender_bic": "SBZAZAJJ",
                "amount": None,
                "currency": "ZAR",
                "created_at": None,
                "age_minutes": 42,
            }
        ]

    monkeypatch.setattr(pg_source, "_pg_query_sync", fake_query)
    rows = pg_source.PgSources(_settings()).get_pending_payments(10)
    assert len(rows) == 1
    assert isinstance(rows[0], PendingPayment)
    assert rows[0].sender_bic == "SBZAZAJJ"
    assert rows[0].beneficiary_bic == "CITIUS33"


def test_pending_payment_sender_is_none_when_account_unresolved(monkeypatch) -> None:
    """No sender is invented when the sending account matches no single bank."""

    def fake_query(
        conn: str, sql: str, params: Dict[str, Any], t: int
    ) -> List[Dict[str, Any]]:
        return [
            {
                "uetr": "ac61198a-ed96-43b8-91e2-63c625a253df",
                "beneficiary_bic": "CITIUS33",
                "sender_bic": None,
                "currency": "ZAR",
                "age_minutes": 1,
            }
        ]

    monkeypatch.setattr(pg_source, "_pg_query_sync", fake_query)
    rows = pg_source.PgSources(_settings()).get_pending_payments(10)
    assert rows[0].sender_bic is None
