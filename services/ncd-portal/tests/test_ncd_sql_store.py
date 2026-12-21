import json
from decimal import Decimal

import pytest

from ncd_sql_store import NcdSqlStore, encode

TENANT = "e6d7a352-4977-4d63-a8c3-260f42e6600e"


@pytest.fixture(autouse=True)
def isolated_configuration(monkeypatch):
    monkeypatch.setenv("NCD_PERSISTENCE_TEST_MODE", "true")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "false")
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", TENANT)
    monkeypatch.delenv("NCD_SQL_WRITER_CONNECTION_STRING", raising=False)


class Connection:
    def __init__(self, previous=None, *, fail_on=None, affected_rows=1, collision=None, results=None):
        self.previous = previous
        self.fail_on = fail_on
        self.affected_rows = affected_rows
        self.collision = collision
        self.results = results or {}
        self.row = None
        self.rowcount = 1
        self.statements = []
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self

    def execute(self, sql, *params):
        self.statements.append((sql, params))
        if self.fail_on and self.fail_on in sql:
            raise RuntimeError("Injected SQL failure")
        self.row = self.previous if "SELECT Payload,Version" in sql else None
        if "SELECT RecordId FROM ncd.Identifiers" in sql:
            self.row = ("other-record",) if params[1] == self.collision else None
        if "SELECT COALESCE(MAX(Position)" in sql:
            self.row = (-1,)
        for prefix, result in self.results.items():
            if sql.startswith(prefix):
                self.row = result
        self.rowcount = self.affected_rows if sql.startswith(("INSERT ncd.Documents", "UPDATE ncd.Documents", "DELETE FROM ncd.Documents")) else 1
        return self

    def fetchone(self):
        return self.row

    def fetchall(self):
        return [self.row] if self.row is not None else []

    def commit(self):
        if self.fail_on == "COMMIT":
            raise RuntimeError("Injected SQL failure")
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_exact_serialization():
    assert json.loads(encode({"amount": Decimal("29900000.00000001")}))["amount"] == "29900000.00000001"


def test_insert_has_atomic_revision(monkeypatch):
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "false")
    connection = Connection()
    store = NcdSqlStore(lambda: connection, TENANT)
    assert store.insert_instrument({"ncd_id": "original", "instrument_kore_id": "original-kore"}, position=7) == 1
    assert connection.committed
    assert any("INSERT ncd.Revisions" in sql for sql, _ in connection.statements)
    assert all(TENANT in params for sql, params in connection.statements if params)


def test_update_rejects_concurrent_change():
    connection = Connection((json.dumps({"ncd_id": "original", "instrument_kore_id": "original-kore", "amount": "2"}), 2))
    store = NcdSqlStore(lambda: connection, TENANT)
    expected = {"ncd_id": "original", "instrument_kore_id": "original-kore", "amount": "1"}
    with pytest.raises(RuntimeError, match="concurrently"):
        store.update_instrument(expected, expected_instrument=expected, expected_ncd_id="original", expected_kore_id="original-kore", expected_isin="")
    assert connection.rolled_back and not connection.committed


def test_update_rejects_identity_mismatch():
    store = NcdSqlStore(lambda: None, TENANT)
    with pytest.raises(ValueError, match="identity mismatch"):
        store.update_instrument({}, expected_instrument={"ncd_id": "other"}, expected_ncd_id="original", expected_kore_id="kore", expected_isin="")


def test_bulk_replacement_forbidden():
    with pytest.raises(RuntimeError, match="bulk replacement"):
        NcdSqlStore(lambda: None, TENANT).save_registry([])


def test_outbox_is_in_same_sql_transaction(monkeypatch):
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", TENANT)
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    connection = Connection()
    NcdSqlStore(lambda: connection, TENANT).insert_instrument(
        {"ncd_id": "original", "instrument_kore_id": "original-kore"}, position=0)
    assert any("INSERT INTO ncd.EventOutbox" in sql for sql, _ in connection.statements)
    assert connection.committed


def test_sql_outbox_preserves_exact_decimal_snapshot(monkeypatch):
    import hashlib
    from copy import deepcopy

    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", TENANT)
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    record = {
        "ncd_id": "original",
        "instrument_kore_id": "original-kore",
        "amount": Decimal("29900000.00000001"),
        "isin": "original-isin",
        "cusip": "original-cusip",
        "cins": "original-cins",
        "uetr": "original-uetr",
    }
    original = deepcopy(record)
    connection = Connection()
    NcdSqlStore(lambda: connection, TENANT).insert_instrument(record, position=7)
    document = next(params[3] for sql, params in connection.statements if "INSERT ncd.Documents" in sql)
    event = next(json.loads(params[0][2]) for sql, params in connection.statements if "INSERT INTO ncd.EventOutbox" in sql)
    assert document == encode(original)
    assert event["snapshotSha256"] == hashlib.sha256(document.encode("utf-8")).hexdigest()
    assert record == original
    assert connection.committed and not connection.rolled_back


def test_sql_claim_uses_lease_locking(monkeypatch):
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    connection = Connection()
    assert outbox._claim(lambda: connection, TENANT) is None
    statement = connection.statements[-1][0]
    assert "UPDLOCK,READPAST,READCOMMITTEDLOCK" in statement
    assert "OUTPUT inserted.message_id" in statement
    assert connection.committed


def test_platform_put_uses_original_expected_document():
    from copy import deepcopy
    from ncd_platform import _SqlStore
    original = {"id": "original", "amount": "29900000.01"}

    class Database:
        def get(self, collection, identity):
            return deepcopy(original)

        def change(self, collection, identity, document, **kwargs):
            assert identity == "original"
            assert kwargs["expected"] == original
            assert kwargs["operation"] == "UPDATE"
            assert document["amount"] == "29900000.02"

    store = _SqlStore(Database())
    selected = store.get("instruments", "original")
    selected["amount"] = "29900000.02"
    store.put("instruments", selected)


def test_platform_sql_audit_chain_remains_verifiable():
    from ncd_platform import _SqlStore
    connection = Connection()
    database = NcdSqlStore(lambda: connection, TENANT)
    store = _SqlStore(database)
    entry = store.append_audit({"action": "test-only", "instrument_id": "original"})
    database.records = lambda collection: [entry]
    assert store.verify_audit_chain() == (True, None)
    assert entry["seq"] == 0
    assert connection.committed


def test_reconciliation_detects_original_value_changes():
    store = NcdSqlStore(lambda: None, TENANT)
    store.load_registry = lambda: [{"ncd_id": "original", "amount": "29900000.01"}]
    assert store.reconcile_registry([{"ncd_id": "original", "amount": "29900000.01"}])["matched"]
    assert store.reconcile_registry([{"ncd_id": "original", "amount": "29900000.02"}])["changed"] == ["original"]


def test_reconciliation_rejects_duplicate_source_identity():
    store = NcdSqlStore(lambda: None, TENANT)
    with pytest.raises(ValueError, match="duplicate"):
        store.reconcile_registry([{"ncd_id": "original"}, {"ncd_id": "original"}])


def test_restore_revision_reuses_single_row_protection():
    store = NcdSqlStore(lambda: None, TENANT)
    current = {"ncd_id": "original", "instrument_kore_id": "original-kore", "isin": "original-isin"}
    original = {**current, "amount": "29900000.01"}
    store.get_instrument_revision = lambda identity, revision: {"instrument": original}

    def update(document, **options):
        assert document == original
        assert options["expected_instrument"] == current
        assert options["expected_kore_id"] == "original-kore"
        return 1

    store.update_instrument = update
    assert store.restore_revision("original", "revision-1", expected_instrument=current, actor="test-human") == 1


@pytest.mark.parametrize("operation", ["INSERT", "UPDATE", "DELETE"])
@pytest.mark.parametrize("fail_on", ["ncd.Documents", "INSERT ncd.Revisions", "INSERT INTO ncd.EventOutbox"])
def test_sql_failure_rolls_back_entire_change(monkeypatch, operation, fail_on):
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    original = {"ncd_id": "original", "instrument_kore_id": "original-kore", "amount": "29900000.00000001"}
    previous = None if operation == "INSERT" else (encode(original), 2)
    connection = Connection(previous, fail_on=fail_on)
    with pytest.raises(RuntimeError, match="Injected SQL failure"):
        NcdSqlStore(lambda: connection, TENANT).change(
            "dashboard", "original", original, expected=original, operation=operation)
    assert connection.rolled_back and not connection.committed and connection.closed


@pytest.mark.parametrize("operation", ["INSERT", "UPDATE", "DELETE"])
@pytest.mark.parametrize("affected_rows", [0, 2])
def test_unexpected_row_count_rolls_back_before_revision(monkeypatch, operation, affected_rows):
    original = {"ncd_id": "original", "instrument_kore_id": "original-kore"}
    previous = None if operation == "INSERT" else (encode(original), 2)
    connection = Connection(previous, affected_rows=affected_rows)
    with pytest.raises(RuntimeError, match="unexpected row count"):
        NcdSqlStore(lambda: connection, TENANT).change(
            "dashboard", "original", original, expected=original, operation=operation)
    assert connection.rolled_back and not connection.committed and connection.closed
    assert not any("INSERT ncd.Revisions" in sql for sql, _ in connection.statements)


def test_sql_outbox_rejects_different_configured_tenant(monkeypatch):
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", "f0e8f449-2a95-4b4d-b32f-00f133a64a24")
    connection = Connection()
    with pytest.raises(ValueError, match="tenant mismatch"):
        NcdSqlStore(lambda: connection, TENANT).insert_instrument(
            {"ncd_id": "original", "instrument_kore_id": "original-kore"}, position=0)
    assert not connection.committed
    assert not any("INSERT INTO ncd.EventOutbox" in sql for sql, _ in connection.statements)


def test_global_registry_save_preserves_existing_api():
    original = {"original-isin": {"amount": "29900000.00000001"}}
    changed = {**original, "existing-isin": {"amount": "1.00"}}
    connection = Connection((encode(original), 2))
    store = NcdSqlStore(lambda: connection, TENANT)
    store.load_global_isin_registry = lambda: original
    assert store.save_global_isin_registry(changed) == 1
    assert connection.committed and not connection.rolled_back


def test_global_registry_save_rejects_change_since_read():
    selected = {"original-isin": {"amount": "1.00"}}
    current = {"original-isin": {"amount": "2.00"}}
    connection = Connection((encode(current), 2))
    store = NcdSqlStore(lambda: connection, TENANT)
    store.load_global_isin_registry = lambda: selected
    with pytest.raises(RuntimeError, match="concurrently"):
        store.save_global_isin_registry({"original-isin": {"amount": "3.00"}})
    assert connection.rolled_back and not connection.committed


def test_portal_packages_sql_server_driver():
    from pathlib import Path
    from packaging.requirements import Requirement

    portal = Path(__file__).resolve().parents[1]
    requirements = [Requirement(line) for line in (portal / "requirements.txt").read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    assert any(requirement.name == "pyodbc" for requirement in requirements)
    dockerfile = (portal / "Dockerfile").read_text(encoding="utf-8-sig")
    assert "FROM python:3.11-slim-bookworm" in dockerfile
    assert "msodbcsql18" in dockerfile
    assert "unixodbc" in dockerfile
    assert "ACCEPT_EULA=Y" in dockerfile


@pytest.mark.parametrize("amount", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_non_finite_decimal_cannot_be_persisted(amount):
    with pytest.raises(ValueError, match="finite"):
        encode({"amount": amount})


@pytest.mark.parametrize("amount", [Decimal("NaN"), Decimal("Infinity"), Decimal("-Infinity")])
def test_non_finite_decimal_cannot_be_staged(monkeypatch, amount):
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    connection = Connection()
    with pytest.raises(ValueError, match="finite"):
        outbox.stage_change(connection, "INSERT", {
            "ncd_id": "original", "instrument_kore_id": "original-kore", "amount": amount,
        })
    assert connection.statements == []


@pytest.mark.parametrize("field", ["instrument_kore_id", "isin", "cusip", "cins", "uetr"])
def test_each_identifier_collision_rolls_back_before_writes(field):
    record = {"ncd_id": "original", "instrument_kore_id": "original-kore", field: "existing-value"}
    connection = Connection(collision=field)
    with pytest.raises(RuntimeError, match="identifier collision"):
        NcdSqlStore(lambda: connection, TENANT).insert_instrument(record, position=0)
    assert connection.rolled_back and not connection.committed
    assert not any(sql.startswith(("INSERT", "UPDATE", "DELETE")) for sql, _ in connection.statements)
    assert any("UPDLOCK,HOLDLOCK" in sql and params[1:3] == (field, "existing-value") for sql, params in connection.statements)


@pytest.mark.parametrize("operation", ["UPDATE", "DELETE"])
def test_successful_change_keeps_exact_original_revision_and_event(monkeypatch, operation):
    from copy import deepcopy
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    original = {
        "ncd_id": "original", "instrument_kore_id": "original-kore",
        "isin": "original-isin", "cusip": "original-cusip", "cins": "original-cins",
        "uetr": "original-uetr", "amount": "29900000.00000001",
        "beneficiary_account_number": "test-only-account",
        "correlationId": "01b262aa-cb69-44e9-a114-efcc6412c47b",
    }
    changed = deepcopy(original)
    if operation == "UPDATE":
        changed["status"] = "edited"
    connection = Connection((encode(original), 4))
    opened = []

    def connect():
        opened.append(connection)
        return connection

    assert NcdSqlStore(connect, TENANT).change(
        "dashboard", "original", changed, expected=original, operation=operation,
        revision_id="existing-revision", actor="test-human") == 1
    assert opened == [connection]
    revision = next(params for sql, params in connection.statements if "INSERT ncd.Revisions" in sql)
    assert revision[3:8] == ("existing-revision", 5, operation, "test-human", encode(original))
    assert revision[8:] == (encode(changed), original["correlationId"])
    event = next(json.loads(params[0][2]) for sql, params in connection.statements if "INSERT INTO ncd.EventOutbox" in sql)
    assert event["operation"] == operation
    assert event["tenantId"] == TENANT
    assert event["correlationId"] == original["correlationId"]
    assert "beneficiary_account_number" not in event
    identifiers = [params[1:] for sql, params in connection.statements if "INSERT ncd.Identifiers" in sql]
    assert identifiers == ([] if operation == "DELETE" else [
        (field, original[field], "original") for field in ("instrument_kore_id", "isin", "cusip", "cins", "uetr")])
    assert connection.committed and not connection.rolled_back and connection.closed


def test_commit_failure_rolls_back_and_closes(monkeypatch):
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    connection = Connection(fail_on="COMMIT")
    with pytest.raises(RuntimeError, match="Injected SQL failure"):
        NcdSqlStore(lambda: connection, TENANT).insert_instrument(
            {"ncd_id": "original", "instrument_kore_id": "original-kore"}, position=0)
    assert any("INSERT INTO ncd.EventOutbox" in sql for sql, _ in connection.statements)
    assert connection.rolled_back and not connection.committed and connection.closed


def test_sql_inbox_duplicate_is_not_processed(monkeypatch):
    import hashlib
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    payload = {"tenantId": TENANT, "eventType": "NCD.RegistryChanged", "messageId": TENANT}
    digest = hashlib.sha256(encode(payload).encode("utf-8")).hexdigest()
    connection = Connection(results={"SELECT payload_sha256": (digest,)})
    assert outbox.consume_once(lambda: connection, "test-consumer", payload,
                               lambda *_: pytest.fail("Duplicate handler called")) is False
    assert connection.rolled_back and not connection.committed and connection.closed
    assert any("UPDLOCK,HOLDLOCK" in sql for sql, _ in connection.statements)


def test_sql_inbox_changed_duplicate_rejected(monkeypatch):
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    connection = Connection(results={"SELECT payload_sha256": ("different-content",)})
    payload = {"tenantId": TENANT, "eventType": "NCD.RegistryChanged", "messageId": TENANT}
    with pytest.raises(ValueError, match="different content"):
        outbox.consume_once(lambda: connection, "test-consumer", payload,
                            lambda *_: pytest.fail("Changed duplicate handler called"))
    assert connection.rolled_back and not connection.committed and connection.closed


def test_sql_inbox_handler_failure_rolls_back(monkeypatch):
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    connection = Connection()
    payload = {"tenantId": TENANT, "eventType": "NCD.RegistryChanged", "messageId": TENANT}

    def handler(cursor, event):
        assert cursor is connection and event == payload
        raise RuntimeError("Handler failed")

    with pytest.raises(RuntimeError, match="Handler failed"):
        outbox.consume_once(lambda: connection, "test-consumer", payload, handler)
    assert connection.rolled_back and not connection.committed and connection.closed


def test_sql_stale_outbox_lease_cannot_be_acknowledged(monkeypatch):
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    connection = Connection()
    with pytest.raises(RuntimeError, match="lease lost"):
        outbox._finish(lambda: connection, TENANT, "test-message", "stale-token", 1)
    statement, params = connection.statements[-1]
    assert "lease_token=? AND status='LEASED' AND lease_until>SYSUTCDATETIME()" in statement
    assert params[0][-3:] == ("test-message", TENANT, "stale-token")
    assert connection.closed


def test_update_preserves_custom_audit_operation(monkeypatch):
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    original = {"ncd_id": "original", "instrument_kore_id": "original-kore", "isin": "original-isin"}
    changed = {**original, "delivery_status": "recorded"}
    connection = Connection((encode(original), 2))
    assert NcdSqlStore(lambda: connection, TENANT).update_instrument(
        changed, expected_instrument=original, expected_ncd_id="original",
        expected_kore_id="original-kore", expected_isin="original-isin",
        operation="DELIVERY_RECORDED", actor="test-human") == 1
    revision = next(params for sql, params in connection.statements if "INSERT ncd.Revisions" in sql)
    assert revision[5:8] == ("DELIVERY_RECORDED", "test-human", encode(original))
    event = next(json.loads(params[0][2]) for sql, params in connection.statements if "INSERT INTO ncd.EventOutbox" in sql)
    assert event["operation"] == "UPDATE"


def test_restore_revision_runs_atomic_update(monkeypatch):
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    current = {"ncd_id": "original", "instrument_kore_id": "original-kore", "isin": "original-isin", "amount": "2.00"}
    prior = {**current, "amount": "1.00000001"}
    connection = Connection((encode(current), 2))
    store = NcdSqlStore(lambda: connection, TENANT)
    store.get_instrument_revision = lambda *_: {"instrument": prior}
    assert store.restore_revision("original", "existing-revision", expected_instrument=current, actor="test-human") == 1
    revision = next(params for sql, params in connection.statements if "INSERT ncd.Revisions" in sql)
    assert revision[7:9] == (encode(current), encode(prior))
    assert any("INSERT INTO ncd.EventOutbox" in sql for sql, _ in connection.statements)
    assert connection.committed and not connection.rolled_back


@pytest.mark.parametrize("method,args,options", [
    ("load_registry", (), {}),
    ("append_audit", ({"action": "test-only"},), {}),
    ("iter_audit", (), {"limit": None}),
    ("save_global_isin_registry", ({"original-isin": {}},), {}),
])
def test_dashboard_dispatches_to_sql_without_postgres(monkeypatch, method, args, options):
    from types import SimpleNamespace
    import ncd_sql_store
    from korenet_infrastructure.persistence import ncd_dashboard_store as dashboard

    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    monkeypatch.setenv("NCD_PERSISTENCE_TEST_MODE", "false")
    calls = []

    def operation(*received_args, **received_options):
        calls.append((received_args, received_options))
        return "sql-result"

    monkeypatch.setattr(ncd_sql_store, "from_env", lambda: SimpleNamespace(**{method: operation}))
    monkeypatch.setattr(dashboard, "_connect", lambda: pytest.fail("Postgres fallback called"))
    assert dashboard.pg_enabled() is True
    assert getattr(dashboard, method)(*args, **options) == "sql-result"
    assert calls == [(args, options)]


def test_audit_append_uses_locked_position_and_exact_payload():
    record = {"audit_id": "existing-audit", "amount": Decimal("1.00000001"), "correlationId": "test-correlation"}
    connection = Connection(results={"SELECT COALESCE(MAX(Position)": (7,)})
    assert NcdSqlStore(lambda: connection, TENANT).append_audit(record) == 1
    assert "UPDLOCK,HOLDLOCK" in connection.statements[1][0]
    statement, params = connection.statements[-1]
    assert "'audit'" in statement
    assert params == (TENANT, "existing-audit", encode(record), 8)
    assert connection.committed and connection.closed


@pytest.mark.parametrize("limit", [None, 1])
def test_audit_iteration_orders_by_original_position(limit):
    record = {"audit_id": "existing-audit", "amount": "1.00000001"}
    connection = Connection(results={"SELECT Payload": (encode(record),), "SELECT TOP": (encode(record),)})
    assert NcdSqlStore(lambda: connection, TENANT).iter_audit(limit) == [record]
    statement, params = connection.statements[-1]
    assert "ORDER BY Position DESC" in statement
    assert ("TOP (?)" in statement) is (limit is not None)
    assert params == ((TENANT,) if limit is None else (limit, TENANT))