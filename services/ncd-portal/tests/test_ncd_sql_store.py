import json
from decimal import Decimal

import pytest

from ncd_sql_store import NcdSqlStore, encode

TENANT = "e6d7a352-4977-4d63-a8c3-260f42e6600e"


class Connection:
    def __init__(self, previous=None):
        self.previous = previous
        self.row = None
        self.rowcount = 1
        self.statements = []
        self.committed = False
        self.rolled_back = False

    def cursor(self):
        return self

    def execute(self, sql, *params):
        self.statements.append((sql, params))
        self.row = self.previous if "SELECT Payload,Version" in sql else None
        return self

    def fetchone(self):
        return self.row

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        pass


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


def test_sql_claim_uses_lease_locking(monkeypatch):
    from korenet_infrastructure.persistence import ncd_event_outbox as outbox
    monkeypatch.setenv("NCD_SQL_WRITER_CONNECTION_STRING", "offline-test-only")
    connection = Connection()
    assert outbox._claim(lambda: connection, TENANT) is None
    statement = connection.statements[-1][0]
    assert "UPDLOCK,READPAST,ROWLOCK" in statement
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