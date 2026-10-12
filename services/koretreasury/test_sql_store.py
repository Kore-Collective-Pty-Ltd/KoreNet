from contextlib import closing
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import os
from threading import Barrier
from uuid import uuid4

import pytest

from domain import CashAccount, TreasuryError
from money import Money
from store import ConcurrencyError, EventStore


@pytest.fixture(autouse=True)
def isolated_configuration(monkeypatch):
    for key in ("KORETREASURY_SQL_CONNECTION_STRING", "KORENET_SQL_CONNECTION_STRING", "KORENET_PG_CONNECTION_STRING"):
        monkeypatch.delenv(key, raising=False)


def test_legacy_configuration_cannot_silently_fall_back_to_memory(monkeypatch):
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "legacy-test-setting")
    with pytest.raises(TreasuryError, match="SQL Server configuration required"):
        EventStore()


def test_failed_sql_initialization_never_becomes_a_memory_store(monkeypatch):
    monkeypatch.setenv("KORETREASURY_SQL_CONNECTION_STRING", "nonsecret-test-setting")

    def unavailable(_store):
        raise RuntimeError("unavailable")

    monkeypatch.setattr(EventStore, "_connect_sql", unavailable)
    with pytest.raises(TreasuryError, match="configured treasury persistence is unavailable"):
        EventStore()


def test_cross_stream_append_is_rejected():
    account, event = CashAccount.open(name="Test", currency="USD", correlation_id="test")
    store = EventStore()
    with pytest.raises(TreasuryError, match="stream identity"):
        store.append("another-stream", 0, [event])
    assert store.load(account.aggregate_id) == []


def test_sql_readiness_failure_is_sanitized(monkeypatch):
    store = EventStore()
    store._sql_dsn = "nonsecret-test-setting"

    def unavailable():
        raise RuntimeError("sensitive diagnostic must not appear in readiness")

    monkeypatch.setattr(store, "_connect_sql", unavailable)
    result = store.persistence_health("readiness-test")
    assert result["ready"] is False
    assert result["reason"] == "SQL persistence unavailable"
    assert "sensitive" not in str(result)


@pytest.fixture
def sql_database(monkeypatch):
    if os.getenv("KORENET_RUN_LOCALDB_TESTS") != "true":
        pytest.skip("Enable isolated SQL Server LocalDB tests explicitly")
    import pyodbc

    driver = "ODBC Driver 17 for SQL Server"
    database = "KoreTreasurySqlStoreTest"
    master_dsn = f"DRIVER={{{driver}}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;"
    created = False
    with closing(pyodbc.connect(master_dsn, autocommit=True)) as master:
        if master.execute("SELECT DB_ID(?)", (database,)).fetchone()[0] is not None:
            pytest.fail("Disposable test database already exists; refusing to reuse it")
        master.execute("CREATE DATABASE [KoreTreasurySqlStoreTest]")
        created = True
        try:
            dsn = f"DRIVER={{{driver}}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE={database};Trusted_Connection=yes;"
            migration = (Path(__file__).parent / "sql" / "001_treasury_events.sql").read_text()
            with closing(pyodbc.connect(dsn, autocommit=True)) as conn:
                conn.execute(migration)
                conn.execute(migration)
            monkeypatch.setenv("KORETREASURY_SQL_CONNECTION_STRING", dsn)
            yield dsn
        finally:
            if created:
                master.execute("ALTER DATABASE [KoreTreasurySqlStoreTest] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
                master.execute("DROP DATABASE [KoreTreasurySqlStoreTest]")


def test_sql_restart_replay_preserves_money_and_concurrency(sql_database):
    account, opened = CashAccount.open(name="Test", currency="USD", correlation_id="sql-test")
    credited = account.credit(amount=Money.of("123.45", "USD"), correlation_id="sql-test")
    first = EventStore()
    assert first.persistence_health("sql-test") == {
        "ready": True, "provider": "sqlserver", "durability": "persistent"
    }
    first.append(account.aggregate_id, 0, [opened, credited])
    restarted = EventStore()
    assert restarted.load(account.aggregate_id) == [opened, credited]
    rebuilt = CashAccount.rehydrate(account.aggregate_id, restarted.load(account.aggregate_id))
    assert rebuilt.balance == Money.of("123.45", "USD")
    assert restarted.all_ids() == [account.aggregate_id]
    with pytest.raises(ConcurrencyError):
        restarted.append(account.aggregate_id, 0, [opened])
    assert first.load(account.aggregate_id) == [opened, credited]


def test_failed_batch_rolls_back_all_events(sql_database):
    account, opened = CashAccount.open(name="Test", currency="USD", correlation_id="sql-test")
    store = EventStore()
    with pytest.raises(TreasuryError, match="failed to persist"):
        store.append(account.aggregate_id, 0, [opened, opened])
    assert store.load(account.aggregate_id) == []
    assert store.all_ids() == []


def test_sql_range_lock_rejects_one_of_two_independent_writers(sql_database):
    account, opened = CashAccount.open(name="Test", currency="USD", correlation_id="sql-test")
    first = EventStore()
    second = EventStore()
    barrier = Barrier(2)

    def append_with_expected_zero(store, event):
        barrier.wait(timeout=10)
        try:
            store._persist_sql(account.aggregate_id, 0, [event])
            return "committed"
        except ConcurrencyError:
            return "conflict"

    with ThreadPoolExecutor(max_workers=2) as writers:
        outcomes = [
            writers.submit(append_with_expected_zero, first, opened),
            writers.submit(append_with_expected_zero, second, replace(opened, event_id=str(uuid4()))),
        ]
        assert sorted(result.result(timeout=30) for result in outcomes) == ["committed", "conflict"]
    assert len(EventStore().load(account.aggregate_id)) == 1


def test_container_and_manifest_use_sql_only():
    import yaml

    root = Path(__file__).parent
    documents = list(yaml.safe_load_all((root / "k8s.yaml").read_text()))
    environment = documents[0]["spec"]["template"]["spec"]["containers"][0]["env"]
    sql = next(item for item in environment if item["name"] == "KORETREASURY_SQL_CONNECTION_STRING")
    assert sql["valueFrom"]["secretKeyRef"]["key"] == "sqlConnectionString"
    assert sql["valueFrom"]["secretKeyRef"]["optional"] is False
    assert not any("_PG_" in item["name"] or "POSTGRES" in item["name"] for item in environment)
    requirements = (root / "requirements.txt").read_text()
    assert "pyodbc==" in requirements
    assert "psycopg" not in requirements
    image = (root / "Dockerfile").read_text()
    assert "msodbcsql18" in image
    assert "slim-bookworm" in image


def test_schema_rollback_preserves_populated_history(sql_database):
    import pyodbc

    account, opened = CashAccount.open(name="Test", currency="USD", correlation_id="sql-test")
    store = EventStore()
    store.append(account.aggregate_id, 0, [opened])
    rollback = (Path(__file__).parent / "sql" / "rollback" / "001_treasury_events.sql").read_text()
    with closing(pyodbc.connect(sql_database, autocommit=True)) as conn:
        with pytest.raises(pyodbc.Error, match="51301"):
            conn.execute(rollback)
        conn.execute("IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION")
        assert conn.execute("SELECT COUNT(*) FROM dbo.treasury_events").fetchone()[0] == 1
        conn.execute("DELETE FROM dbo.treasury_events")
        conn.execute(rollback)
        conn.execute(rollback)
        assert conn.execute("SELECT OBJECT_ID(N'dbo.treasury_events', N'U')").fetchone()[0] is None