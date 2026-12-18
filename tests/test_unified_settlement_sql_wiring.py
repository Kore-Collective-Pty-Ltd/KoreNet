"""Offline tests for the Azure SQL port of unified_settlement.korenet_wiring.

No live database: ``pyodbc_connect`` is replaced by an in-memory fake that
records every statement. Covers canonical SQL connection resolution, ignored
retired environment aliases, fail-closed missing configuration, and the T-SQL
emitted by the ledger, settlement-state store and core-ledger bank connector.
"""

from __future__ import annotations

import json

import pytest

import korenet_infrastructure.persistence.sync_ledger_schema as sls
from unified_settlement import korenet_wiring as kw

SQL_CS = (
    "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
    "Database=KoreNetProd;Encrypt=yes"
)
LEGACY_PG_CS = "Host=legacy.invalid;Username=u;Password=synthetic;Database=x"

_ENV_KEYS = (
    *sls._SQL_CONNSTRING_ENV_KEYS,
    "SQL_SERVER",
    "SQL_DATABASE",
    "LEDGER_DB_CONNECTION_STRING",
    "ConnectionStrings__KoreId",
    "KORENET_PG_CONNECTION_STRING",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


class FakeCursor:
    def __init__(self, conn: "FakeConn") -> None:
        self.conn = conn
        self.description = None
        self._rows: list[tuple] = []

    def execute(self, sql: str, *params):
        if len(params) == 1 and isinstance(params[0], (tuple, list)):
            params = tuple(params[0])
        self.conn.calls.append((" ".join(sql.split()), params))
        rows = self.conn.responder(sql, params)
        if rows is None:
            self.description, self._rows = None, []
            return self
        cols = list(rows[0].keys()) if rows else ["payload"]
        self.description = [(c,) for c in cols]
        self._rows = [tuple(r[c] for c in cols) for r in rows]
        return self

    def fetchall(self):
        return list(self._rows)

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def close(self) -> None:
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()


class FakeConn:
    def __init__(self, responder=None) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self.autocommit = False
        self.responder = responder or (lambda sql, params: None)

    def cursor(self) -> FakeCursor:
        return FakeCursor(self)

    def commit(self) -> None:
        pass

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        pass


@pytest.fixture
def fake_sql(monkeypatch: pytest.MonkeyPatch):
    holder: dict = {"conn": None, "responder": None, "dsns": []}

    def _connect(raw, **_kw):
        holder["dsns"].append(raw)
        holder["conn"] = FakeConn(holder["responder"])
        return holder["conn"]

    monkeypatch.setattr(sls, "pyodbc_connect", _connect)
    return holder


# --------------------------------------------------------------------------- #
#  DSN resolution                                                             #
# --------------------------------------------------------------------------- #


def test_no_configuration_resolves_empty():
    assert kw._sql_connection_string() == ""


def test_canonical_sql_env_is_used(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", SQL_CS)
    assert kw._sql_connection_string() == SQL_CS


def test_retired_ledger_override_does_not_shadow_canonical_sql(
    monkeypatch: pytest.MonkeyPatch,
):
    ledger_cs = SQL_CS.replace("KoreNetProd", "KoreLedger")
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", SQL_CS)
    monkeypatch.setenv("LEDGER_DB_CONNECTION_STRING", ledger_cs)
    assert kw._sql_connection_string() == SQL_CS


def test_stale_pg_value_never_shadows_sql(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("ConnectionStrings__KoreId", LEGACY_PG_CS)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", SQL_CS)
    assert kw._sql_connection_string() == SQL_CS


@pytest.mark.parametrize(
    "legacy",
    [
        SQL_CS,
        LEGACY_PG_CS,
        "postgresql://u@legacy.invalid/db",
        "Server=pgbouncer;Database=x",
        "Host=legacy",
    ],
)
def test_retired_env_is_never_used(monkeypatch: pytest.MonkeyPatch, legacy: str):
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", legacy)
    assert sls.resolve_sql_connection_string() == ""
    assert kw._sql_connection_string() == ""


def test_sql_fallback_uses_canonical_names(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("SQL_CONNECTION_STRING", SQL_CS)
    assert kw._sql_connection_string() == SQL_CS
    other = SQL_CS.replace("KoreNetProd", "Other")
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", other)
    assert kw._sql_connection_string() == other


def test_unresolved_connection_placeholder_fails_closed(
    monkeypatch: pytest.MonkeyPatch, fake_sql
):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "${SQL_CONNECTION_STRING}")
    assert kw._sql_connection_string() == ""
    with pytest.raises(kw.UnifiedSettlementPersistenceUnavailable):
        kw.build_engine()
    assert fake_sql["dsns"] == []


def test_legacy_pg_only_config_fails_closed(monkeypatch: pytest.MonkeyPatch, fake_sql):
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", LEGACY_PG_CS)
    assert kw._sql_connection_string() == ""
    with pytest.raises(kw.UnifiedSettlementPersistenceUnavailable):
        kw.SqlKoreLedger()
    with pytest.raises(kw.UnifiedSettlementPersistenceUnavailable):
        kw.build_engine()
    assert fake_sql["dsns"] == []


# --------------------------------------------------------------------------- #
#  KoreLedger                                                                 #
# --------------------------------------------------------------------------- #


def test_ledger_record_and_find_use_tsql(fake_sql):
    stored: list[str] = []

    def responder(sql, params):
        if "SELECT TOP (1) payload" in sql:
            return [{"payload": stored[-1]}] if stored else []
        if "INSERT INTO settlement.unified_settlement_ledger" in sql:
            stored.append(params[3])
        return None

    fake_sql["responder"] = responder
    ledger = kw.SqlKoreLedger(SQL_CS)
    assert ledger._dsn == SQL_CS
    ddl = [c[0] for c in fake_sql["conn"].calls]
    assert any("IF OBJECT_ID(N'settlement.unified_settlement_ledger'" in s for s in ddl)

    eid = ledger.record_entry({"PAYMENT_ID": "P-1", "AMOUNT": "1000000.01"})
    insert_sql, insert_params = fake_sql["conn"].calls[-1]
    assert "INSERT INTO settlement.unified_settlement_ledger" in insert_sql
    assert insert_params[:3] == (eid, eid, "P-1")
    assert json.loads(insert_params[3])["AMOUNT"] == "1000000.01"  # exact, as given

    found = ledger.find_entry({"PAYMENT_ID": "P-1"})
    assert found == {"PAYMENT_ID": "P-1", "AMOUNT": "1000000.01", "entry_id": eid}
    select_sql, select_params = fake_sql["conn"].calls[-1]
    assert select_sql.startswith(
        "SELECT TOP (1) payload FROM settlement.unified_settlement_ledger"
    )
    assert select_params == ("P-1",)


def test_ledger_write_failure_raises(fake_sql):
    def responder(sql, params):
        if "INSERT INTO settlement.unified_settlement_ledger" in sql:
            raise RuntimeError("boom")
        return None

    fake_sql["responder"] = responder
    ledger = kw.SqlKoreLedger(SQL_CS)
    with pytest.raises(RuntimeError, match="KoreLedger write failed"):
        ledger.record_entry({"PAYMENT_ID": "P-2"})


def test_ledger_unconfigured_fails_closed():
    with pytest.raises(kw.UnifiedSettlementPersistenceUnavailable):
        kw.SqlKoreLedger("")


# --------------------------------------------------------------------------- #
#  Settlement state store + bank connector                                    #
# --------------------------------------------------------------------------- #


def test_settlement_store_save_uses_merge(fake_sql, monkeypatch):
    store = kw.SqlSettlementStore(SQL_CS)
    assert store.durable
    monkeypatch.setattr(
        kw.SqlSettlementStore,
        "_snapshot",
        staticmethod(lambda engine: {"P-9": {"state": "SETTLED"}}),
    )
    store.save(object())
    sql, params = fake_sql["conn"].calls[-1]
    assert sql.startswith("MERGE settlement.unified_settlement_state WITH (HOLDLOCK)")
    payload = json.dumps({"state": "SETTLED"})
    assert params == ("P-9", payload, "P-9", payload)


def test_retired_store_aliases_are_not_exposed():
    assert not hasattr(kw, "PostgresKoreLedger")
    assert not hasattr(kw, "PostgresSettlementStore")


def test_connector_dispatches_and_idempotency_lookup(fake_sql):
    row = {
        "dispatch_id": "CLD-1",
        "payment_id": "P-5",
        "uetr": "u",
        "gateway": "g",
        "status": "BLOCKED_NO_EXTERNAL_RAIL",
        "payload": json.dumps({"reason": "x"}),
        "created_at": "2026-12-02T02:00:00.0000000Z",
        "updated_at": "2026-12-02T02:00:00.0000000Z",
    }

    def responder(sql, params):
        if sql.lstrip().startswith("SELECT TOP"):
            return [dict(row)]
        if sql.lstrip().startswith("UPDATE") and "OUTPUT INSERTED.payment_id" in sql:
            return [{"payment_id": params[-1]}]
        return None

    fake_sql["responder"] = responder
    conn = kw.CoreLedgerBankConnector(dsn=SQL_CS)
    assert conn.durable

    existing = conn._existing_dispatch("P-5")
    assert existing["status"] == "BLOCKED_NO_EXTERNAL_RAIL"
    assert existing["payload"] == {"reason": "x"}

    out = conn.dispatches(limit=5)
    sql, params = fake_sql["conn"].calls[-1]
    assert sql.startswith("SELECT TOP (?) dispatch_id")
    assert "created_at" in sql
    assert sql.endswith("ORDER BY created_at DESC")
    assert params == (5,)
    assert out["durable"] is True
    assert out["dispatches"][0]["created_at"] == row["created_at"]

    assert conn._insert_intent("P-6", "u6", {"accepted": True}) is True
    sql, params = fake_sql["conn"].calls[-1]
    assert sql.startswith("INSERT INTO settlement.coreledger_bank_dispatches")
    assert "DISPATCH_INTENT" in sql
    assert params[1:3] == ("P-6", "u6")

    conn._complete_dispatch("P-6", "u6", "gw", "DISPATCHED", {"accepted": True})
    sql, params = fake_sql["conn"].calls[-1]
    assert sql.startswith("UPDATE settlement.coreledger_bank_dispatches")
    assert params[:4] == (
        "u6",
        "gw",
        "DISPATCHED",
        json.dumps({"accepted": True}, default=str),
    )
    assert params[4] == "P-6"
    assert "WHERE payment_id = ? AND status = 'DISPATCH_INTENT'" in sql


def test_retry_claim_matches_only_blocked_no_rail_row(fake_sql):
    def responder(sql, params):
        if sql.lstrip().startswith("UPDATE") and params[-1] == "P-winner":
            return [{"payment_id": params[-1]}]
        return None

    fake_sql["responder"] = responder
    conn = kw.CoreLedgerBankConnector(dsn=SQL_CS)
    assert conn._claim_blocked_retry("P-winner", "u", "gw", {}) is True
    sql, params = fake_sql["conn"].calls[-1]
    assert "OUTPUT INSERTED.payment_id" in sql
    assert "WHERE payment_id = ? AND status = 'BLOCKED_NO_EXTERNAL_RAIL'" in sql
    assert params == ("u", "gw", "{}", "P-winner")
    assert conn._claim_blocked_retry("P-loser", "u", "gw", {}) is False


def test_connector_without_external_rail_stays_blocked(fake_sql, monkeypatch):
    """Fail-closed gate preserved: no armed rail -> BLOCKED, never dispatched."""
    monkeypatch.setattr(
        kw.RailDispatcherBankGateway, "enabled", staticmethod(lambda: False)
    )
    monkeypatch.setattr(
        kw.TrueLayerPayoutGateway, "enabled", staticmethod(lambda: False)
    )
    conn = kw.CoreLedgerBankConnector(dsn=SQL_CS)
    assert conn._external_gateway() is None
