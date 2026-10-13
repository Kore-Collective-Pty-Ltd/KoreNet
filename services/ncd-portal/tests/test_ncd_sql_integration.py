"""Opt-in real MSSQL tests; only disposable Windows integrated-auth LocalDB."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
from threading import Barrier, Event
from types import SimpleNamespace
from uuid import uuid4

import pytest

from ncd_sql_store import NcdSqlStore, encode
from korenet_infrastructure.persistence import ncd_dashboard_store as dashboard
from korenet_infrastructure.persistence import ncd_event_outbox as outbox

TENANT = "e6d7a352-4977-4d63-a8c3-260f42e6600e"
OTHER_TENANT = "f0e8f449-2a95-4b4d-b32f-00f133a64a24"
CORRELATION = "6b3430c7-14bf-413e-a1b6-d13a148d2a9a"
TABLES = ("Documents", "Identifiers", "Revisions", "EventOutbox", "EventInbox")
pytestmark = pytest.mark.skipif(
    os.environ.get("NCD_REAL_SQL_TESTS") != "true",
    reason="Set NCD_REAL_SQL_TESTS=true to authorize disposable local SQL databases",
)


@pytest.fixture(scope="module")
def local_engine():
    import pyodbc

    if os.name != "nt":
        pytest.fail("These integration tests require Windows LocalDB")
    pyodbc.pooling = False
    driver = "ODBC Driver 17 for SQL Server"
    if driver not in pyodbc.drivers():
        pytest.fail("Installed ODBC Driver 17 for SQL Server is required")
    base = (
        "DRIVER={ODBC Driver 17 for SQL Server};"
        r"SERVER=(localdb)\MSSQLLocalDB;Trusted_Connection=yes;"
    )
    try:
        admin = pyodbc.connect(base + "DATABASE=master;", autocommit=True, timeout=5)
    except pyodbc.Error:
        pytest.fail("LocalDB integrated-auth connection failed", pytrace=False)
    try:
        cursor = admin.execute(
            "SELECT CAST(SERVERPROPERTY('IsLocalDB') AS int), "
            "CAST(SERVERPROPERTY('ProductVersion') AS varchar(32)), "
            "CAST(SERVERPROPERTY('Edition') AS varchar(128))"
        )
        identity = cursor.fetchone()
        cursor.close()
        assert identity[0] == 1, "Refusing DDL on a non-LocalDB engine"
        print(f"realSQL engine={identity[1]} edition={identity[2]} correlationId={CORRELATION}")
        yield pyodbc, admin, base
    finally:
        admin.close()


@pytest.fixture
def sql(local_engine, monkeypatch):
    pyodbc, admin, base = local_engine
    database = "ncd_it_" + uuid4().hex
    assert database.startswith("ncd_it_") and len(database) == 39
    admin.execute(f"CREATE DATABASE [{database}]").close()
    dsn = base + f"DATABASE={database};"

    def connect():
        connection = pyodbc.connect(dsn, autocommit=False, timeout=5)
        connection.timeout = 10
        return connection

    @contextmanager
    def session():
        connection = connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def rows(statement, *parameters):
        with session() as connection:
            return [tuple(row) for row in connection.execute(statement, *parameters).fetchall()]

    def execute(statement, *parameters):
        with session() as connection:
            cursor = connection.execute(statement, *parameters)
            while cursor.nextset():
                pass

    try:
        migration = Path(__file__).resolve().parents[1] / "migrations/20261012_ncd_sql_v1.sql"
        execute(migration.read_text(encoding="utf-8-sig"))
        monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", dsn)
        monkeypatch.setenv("NCD_EVENT_TENANT_ID", TENANT)
        monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
        monkeypatch.setenv("NCD_PERSISTENCE_TEST_MODE", "false")
        monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
        yield SimpleNamespace(
            store=NcdSqlStore(connect, TENANT), connect=connect, rows=rows,
            execute=execute, error=pyodbc.Error, database=database, admin=admin,
        )
    finally:
        cleanup = pyodbc.connect(base + "DATABASE=master;", autocommit=True, timeout=5)
        cleanup.timeout = 15
        try:
            cleanup.execute(f"DROP DATABASE [{database}]").close()
            assert cleanup.execute("SELECT DB_ID(?)", database).fetchone()[0] is None
        finally:
            cleanup.close()
        print(f"realSQL disposed={database} correlationId={CORRELATION}")


def instrument(identity="original", **changes):
    return {
        "ncd_id": identity, "instrument_kore_id": "test-kore-" + identity,
        "isin": "test-isin-" + identity, "cusip": "test-cusip-" + identity,
        "cins": "test-cins-" + identity, "uetr": str(uuid4()),
        "amount": "29900000.00000001", "correlationId": CORRELATION,
        **changes,
    }


def update(store, document, expected, **options):
    return store.update_instrument(
        document, expected_instrument=expected, expected_ncd_id=expected["ncd_id"],
        expected_kore_id=expected["instrument_kore_id"], expected_isin=expected["isin"],
        **options,
    )


def snapshot(sql):
    return {
        table: sorted(json.loads("".join(
            row[0] for row in sql.rows(f"SELECT COALESCE((SELECT * FROM ncd.{table} FOR JSON PATH, INCLUDE_NULL_VALUES),N'[]')")
        )), key=repr)
        for table in TABLES
    }


def concurrent(*operations):
    barrier = Barrier(len(operations))

    def run(operation):
        barrier.wait(timeout=10)
        try:
            return operation()
        except Exception as error:
            return error

    with ThreadPoolExecutor(max_workers=len(operations)) as executor:
        futures = [executor.submit(run, operation) for operation in operations]
        return [future.result(timeout=25) for future in futures]


def test_real_schema_and_atomic_insert_update(sql):
    original = instrument(amount=Decimal("29900000.00000001"))
    expected = json.loads(encode(original))
    assert sql.store.insert_instrument(original, position=7) == 1
    assert dashboard.load_registry() == [expected]
    changed = {**expected, "status": "test-edited"}
    assert update(sql.store, changed, expected, revision_id="revision-2", actor="test-human") == 1
    assert sql.rows("SELECT Payload,Version,Position FROM ncd.Documents") == [(encode(changed), 2, 7)]
    revisions = sql.rows("SELECT Version,PreviousPayload,Payload,CorrelationId FROM ncd.Revisions ORDER BY Version")
    assert revisions == [(1, None, encode(original), CORRELATION), (2, encode(original), encode(changed), CORRELATION)]
    events = [json.loads(row[0]) for row in sql.rows("SELECT payload FROM ncd.EventOutbox ORDER BY created_at,message_id")]
    assert [event["operation"] for event in events] == ["INSERT", "UPDATE"]
    assert [event["snapshotSha256"] for event in events] == [
        hashlib.sha256(encode(document).encode()).hexdigest() for document in (original, changed)
    ]
    assert sql.rows("SELECT COUNT(*) FROM ncd.Identifiers") == [(5,)]
    assert sql.rows("SELECT DB_NAME()") == [(sql.database,)]


def test_real_revision_and_queue_timestamp_reads(sql):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    update(sql.store, {**original, "status": "test-edited"}, original, revision_id="timestamp-read")
    revision = sql.store.get_instrument_revision("original", "timestamp-read")
    assert revision["instrument"] == original
    assert sql.store.list_instrument_revisions("original")[0]["recorded_at"] == revision["recorded_at"]
    assert "+00:00" in revision["recorded_at"] or revision["recorded_at"].endswith("Z")
    status = outbox.queue_status(sql.connect)
    assert status["counts"]["PENDING"] == 2
    assert "+00:00" in status["oldestCreatedAt"]["PENDING"] or status["oldestCreatedAt"]["PENDING"].endswith("Z")


@pytest.mark.parametrize("operation", ["INSERT", "UPDATE", "DELETE"])
@pytest.mark.parametrize("table", ["Documents", "Revisions", "EventOutbox"])
def test_real_server_failure_rolls_back_all_tables(sql, operation, table):
    original = instrument()
    if operation != "INSERT":
        sql.store.insert_instrument(original, position=0)
    before = snapshot(sql)
    sql.execute(
        f"CREATE TRIGGER ncd.RejectTestChange ON ncd.{table} AFTER INSERT,UPDATE,DELETE "
        "AS BEGIN SET NOCOUNT ON; THROW 51000, 'Isolated integration failure', 1; END"
    )
    with pytest.raises(sql.error, match="Isolated integration failure"):
        sql.store.change(
            "dashboard", original["ncd_id"], {**original, "status": "test-change"},
            expected=original, operation=operation,
        )
    assert snapshot(sql) == before


def test_real_stale_cas_and_revision_restore(sql):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    changed = {**original, "amount": "2.00000001"}
    update(sql.store, changed, original, revision_id="restore-source", actor="test-human")
    before = snapshot(sql)
    with pytest.raises(RuntimeError, match="concurrently"):
        update(sql.store, {**original, "amount": "3.00"}, original)
    assert snapshot(sql) == before
    revisions = sql.store.list_instrument_revisions("original")
    assert len(revisions) == 1 and revisions[0]["instrument"] == original
    assert sql.store.restore_revision(
        "original", "restore-source", expected_instrument=changed, actor="test-human"
    ) == 1
    assert sql.store.load_registry() == [original]
    assert sql.rows("SELECT Version FROM ncd.Documents") == [(3,)]
    assert sql.rows("SELECT PreviousPayload,Payload FROM ncd.Revisions WHERE Version=3") == [(encode(changed), encode(original))]
    assert sql.rows("SELECT COUNT(*) FROM ncd.EventOutbox") == [(3,)]
    before = snapshot(sql)
    with pytest.raises(RuntimeError, match="concurrently"):
        sql.store.restore_revision("original", "restore-source", expected_instrument=changed, actor="test-human")
    assert snapshot(sql) == before


@pytest.mark.parametrize("field", ["ncd_id", "instrument_kore_id", "isin", "cusip", "cins", "uetr"])
def test_real_identifier_collision(sql, field):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    before = snapshot(sql)
    duplicate = instrument("other", **{field: original[field]})
    with pytest.raises(RuntimeError, match="identifier collision"):
        sql.store.insert_instrument(duplicate, position=1)
    assert snapshot(sql) == before


def test_real_tenant_and_binary_key_isolation(sql):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    monkey_tenant = NcdSqlStore(sql.connect, OTHER_TENANT)
    assert monkey_tenant.load_registry() == []
    assert monkey_tenant.get_instrument_revision("original", "unavailable") is None
    case_distinct = instrument("ORIGINAL")
    case_distinct["isin"] = original["isin"].upper()
    sql.store.insert_instrument(case_distinct, position=1)
    assert sql.store.load_registry() == [original, case_distinct]


def test_real_delete_retains_revision_and_removes_identifiers(sql):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    sql.store.delete_instrument(
        expected_instrument=original, expected_ncd_id="original",
        expected_kore_id=original["instrument_kore_id"], expected_isin=original["isin"],
    )
    assert sql.store.load_registry() == []
    assert sql.rows("SELECT COUNT(*) FROM ncd.Identifiers") == [(0,)]
    assert sql.rows("SELECT Operation,PreviousPayload FROM ncd.Revisions WHERE Version=2") == [("DELETE", encode(original))]
    assert outbox.queue_status(sql.connect)["counts"]["PENDING"] == 2


def test_real_concurrent_cas_has_one_winner(sql):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    results = concurrent(*[
        lambda status=status: update(sql.store, {**original, "status": status}, original)
        for status in ("test-a", "test-b")
    ])
    assert results.count(1) == 1
    failures = [result for result in results if isinstance(result, Exception)]
    assert len(failures) == 1 and isinstance(failures[0], RuntimeError)
    assert "concurrently" in str(failures[0])
    assert sql.rows("SELECT Version FROM ncd.Documents") == [(2,)]
    assert sql.rows("SELECT COUNT(*) FROM ncd.Revisions") == [(2,)]
    assert sql.rows("SELECT COUNT(*) FROM ncd.EventOutbox") == [(2,)]


@pytest.mark.parametrize("field", ["ncd_id", "isin"])
def test_real_concurrent_collision_has_no_partial_loser(sql, field):
    first = instrument("first")
    second = instrument("second", **{field: first[field]})
    results = concurrent(
        lambda: sql.store.insert_instrument(first, position=0),
        lambda: sql.store.insert_instrument(second, position=1),
    )
    assert results.count(1) == 1
    failures = [result for result in results if isinstance(result, Exception)]
    assert len(failures) == 1
    assert isinstance(failures[0], RuntimeError) and "identifier collision" in str(failures[0])
    assert sql.rows("SELECT COUNT(*) FROM ncd.Documents") == [(1,)]
    assert sql.rows("SELECT COUNT(*) FROM ncd.Identifiers") == [(5,)]
    assert sql.rows("SELECT COUNT(*) FROM ncd.Revisions") == [(1,)]
    assert sql.rows("SELECT COUNT(*) FROM ncd.EventOutbox") == [(1,)]


def test_real_writer_waits_for_locked_row_then_rejects_stale_cas(sql):
    original = instrument()
    sql.store.insert_instrument(original, position=0)
    started = Event()
    blocker = sql.connect()
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        blocker.execute("UPDATE ncd.Documents SET Payload=?,Version=2 WHERE TenantId=? AND Collection='dashboard' AND RecordId=?",
                        encode({**original, "status": "test-blocker"}), TENANT, "original")

        def contender():
            started.set()
            return update(sql.store, {**original, "status": "test-contender"}, original)

        future = executor.submit(contender)
        assert started.wait(timeout=5)
        with pytest.raises(TimeoutError):
            future.result(timeout=0.25)
        blocker.commit()
        with pytest.raises(RuntimeError, match="concurrently"):
            future.result(timeout=15)
        assert sql.store.load_registry()[0]["status"] == "test-blocker"
        assert sql.rows("SELECT COUNT(*) FROM ncd.Revisions") == [(1,)]
    finally:
        blocker.rollback()
        blocker.close()
        executor.shutdown(wait=True)


def test_real_concurrent_audit_positions(sql):
    results = concurrent(*[
        lambda identity=identity: dashboard.append_audit({"audit_id": identity, "correlationId": CORRELATION})
        for identity in ("test-a", "test-b")
    ])
    assert results == [1, 1]
    assert sql.rows("SELECT Position FROM ncd.Documents WHERE Collection='audit' ORDER BY Position") == [(0,), (1,)]
    assert len(dashboard.iter_audit(limit=None)) == 2


def test_real_global_registry_and_empty_schema_fail_closed(sql):
    original = {"test-isin": {"amount": "1.00000001"}}
    changed = {"test-isin": {"amount": "2.00000001"}}
    dashboard.save_global_isin_registry(original)
    dashboard.save_global_isin_registry(changed, expected_payload=original)
    assert dashboard.load_global_isin_registry() == changed
    with pytest.raises(RuntimeError, match="concurrently"):
        dashboard.save_global_isin_registry(original, expected_payload=original)
    sql.execute("DROP TABLE ncd.Documents")
    with pytest.raises(sql.error):
        dashboard.load_registry()
    assert sql.rows("SELECT OBJECT_ID('ncd.Documents')") == [(None,)]


@pytest.mark.parametrize("rcsi", [False, True])
def test_real_concurrent_outbox_claims_and_stale_lease(sql, rcsi):
    if rcsi:
        sql.admin.execute(f"ALTER DATABASE [{sql.database}] SET READ_COMMITTED_SNAPSHOT ON").close()
    sql.store.insert_instrument(instrument("first"), position=0)
    sql.store.insert_instrument(instrument("second"), position=1)
    claims = concurrent(lambda: outbox._claim(sql.connect, TENANT), lambda: outbox._claim(sql.connect, TENANT))
    assert all(isinstance(claim, tuple) for claim in claims), [type(claim).__name__ for claim in claims]
    assert len({claim[0] for claim in claims}) == 2
    assert all(claim[2] == 1 for claim in claims)
    assert outbox._claim(sql.connect, TENANT) is None
    message_id, payload, attempts, token = claims[0]
    with pytest.raises(RuntimeError, match="lease lost"):
        outbox._finish(sql.connect, TENANT, message_id, str(uuid4()), attempts)
    sql.execute("UPDATE ncd.EventOutbox SET lease_until=DATEADD(second,-1,SYSUTCDATETIME()) WHERE message_id=?", message_id)
    replacement = outbox._claim(sql.connect, TENANT)
    assert replacement[0] == message_id and replacement[2] == 2 and replacement[3] != token
    with pytest.raises(RuntimeError, match="lease lost"):
        outbox._finish(sql.connect, TENANT, message_id, token, attempts)
    assert outbox._finish(sql.connect, TENANT, message_id, replacement[3], 2) == "DISPATCHED"
    assert outbox.queue_status(sql.connect)["counts"] == {"PENDING": 0, "LEASED": 1, "DISPATCHED": 1, "DEAD": 0}


def test_real_inbox_deduplication_content_conflict_and_rollback(sql):
    sql.store.insert_instrument(instrument(), position=0)
    payload = outbox._claim(sql.connect, TENANT)[1]

    def handler(cursor, event):
        cursor.execute("INSERT ncd.Documents (TenantId,Collection,RecordId,Payload,Version) VALUES (?,'test-effect',?,?,1)",
                       TENANT, event["messageId"], encode({"processed": True}))

    results = concurrent(*[
        lambda: outbox.consume_once(sql.connect, "test-consumer", payload, handler)
        for _ in range(2)
    ])
    assert sorted(results) == [False, True]
    assert sql.rows("SELECT COUNT(*) FROM ncd.EventInbox") == [(1,)]
    assert sql.rows("SELECT COUNT(*) FROM ncd.Documents WHERE Collection='test-effect'") == [(1,)]
    with pytest.raises(ValueError, match="different content"):
        outbox.consume_once(sql.connect, "test-consumer", {**payload, "operation": "DELETE"}, handler)
    failed_payload = {**payload, "messageId": str(uuid4())}
    before = snapshot(sql)

    def failed_handler(cursor, event):
        handler(cursor, event)
        raise RuntimeError("Isolated handler failure")

    with pytest.raises(RuntimeError, match="Isolated handler failure"):
        outbox.consume_once(sql.connect, "test-consumer", failed_payload, failed_handler)
    assert snapshot(sql) == before


def test_real_exhausted_lease_and_retry(sql):
    sql.store.insert_instrument(instrument(), position=0)
    message_id, payload, attempts, token = outbox._claim(sql.connect, TENANT)
    assert outbox._finish(sql.connect, TENANT, message_id, token, attempts, "TestFailure") == "PENDING"
    assert outbox._claim(sql.connect, TENANT) is None
    sql.execute("UPDATE ncd.EventOutbox SET status='LEASED',attempts=?,lease_token=?,lease_until=DATEADD(second,-1,SYSUTCDATETIME()) WHERE message_id=?",
                outbox.MAX_ATTEMPTS, str(uuid4()), message_id)
    assert outbox._expire_exhausted(sql.connect, TENANT) == [payload]
    assert sql.rows("SELECT status,last_error_type,lease_token FROM ncd.EventOutbox") == [("DEAD", "LeaseExpired", None)]