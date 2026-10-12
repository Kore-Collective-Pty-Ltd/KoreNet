from decimal import Decimal
import hashlib
import os
import sys
import re
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest

from copy import deepcopy

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf.assurance import Case
from pcf.state_mssql import MssqlCaseRegister, MssqlStateStore, StateConflict, encode, from_env


class Connection:
    def __init__(self, prior=None, current=None, fail=False):
        self.prior = prior
        self.current = current
        self.fail = fail
        self.statements = []
        self.commits = 0
        self.rollbacks = 0
        self.rowcount = 1
        self.row = None

    def cursor(self):
        return self

    def execute(self, sql, *parameters):
        self.statements.append((sql, parameters))
        self.row = self.prior if "SELECT RecordId" in sql else self.current
        if self.fail and "INSERT pcf.StateHistory" in sql:
            raise RuntimeError("offline injected failure")
        return self

    def fetchone(self):
        return self.row

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        pass


def save(connection, **overrides):
    options = dict(expected_version=0, operation_id="operation-1", correlation_id="correlation-1")
    options.update(overrides)
    return MssqlStateStore(lambda: connection, "tenant-1", lambda *args: None).save(
        "TRANSACTION_TWIN", "original-id", {"amount": Decimal("1.000000000000000001")}, **options
    )


def test_state_exact_value_and_atomic_history():
    connection = Connection()
    assert save(connection) == 1
    assert connection.commits == 1
    assert "1.000000000000000001" in connection.statements[-1][1][-1]
    assert connection.statements[-1][1][:3] == ("tenant-1", "TRANSACTION_TWIN", "original-id")


def test_state_stale_writer_rolls_back():
    connection = Connection(current=(3,))
    with pytest.raises(StateConflict):
        save(connection)
    assert connection.rollbacks == 1
    assert connection.commits == 0


def test_state_retry_is_idempotent():
    digest = hashlib.sha256(encode({"amount": Decimal("1.000000000000000001")}).encode()).hexdigest()
    connection = Connection(prior=("original-id", digest, 1))
    assert save(connection) == 1
    assert not any("INSERT" in sql for sql, _ in connection.statements)


def test_state_operation_collision_rejected():
    with pytest.raises(StateConflict):
        save(Connection(prior=("other-id", "different-hash", 1)))


def test_state_history_failure_rolls_back_state():
    connection = Connection(fail=True)
    with pytest.raises(RuntimeError):
        save(connection)
    assert connection.rollbacks == 1
    assert connection.commits == 0


class CaseStore:
    tenant_id = "test-tenant"

    def __init__(self):
        self.rows = {}
        self.history = []
        self.fail = False

    def load(self, domain, record_id):
        return deepcopy(self.rows.get((domain, record_id)))

    def records(self, domain):
        return [deepcopy(value) for (stored_domain, _), value in self.rows.items() if stored_domain == domain]

    def save(self, domain, record_id, payload, *, expected_version, operation_id, correlation_id):
        if self.fail:
            raise RuntimeError("database unavailable; outcome requires reconciliation")
        current = self.rows.get((domain, record_id))
        if (current[0] if current else 0) != expected_version:
            raise StateConflict("Stale PCF state version")
        version = expected_version + 1
        self.rows[(domain, record_id)] = (version, deepcopy(payload))
        self.history.append((domain, record_id, version, operation_id, correlation_id))
        return version


def test_case_restart_restores_original_identity_history_and_escalations():
    store = CaseStore()
    case = MssqlCaseRegister(store).open("payment-original", protected_entity="protected-original")
    original_id = case.case_id
    assert case.transition("EVIDENCE_CAPTURED", actor="actor-original", at="2026-10-12T00:00:00Z")
    case.escalate("HIGH", actor="actor-original", at="2026-10-12T00:01:00Z")
    restarted = MssqlCaseRegister(store)
    recovered = restarted.for_payment("payment-original")
    assert recovered.case_id == original_id
    assert recovered.as_dict() == case.as_dict()
    assert restarted.get(original_id).as_dict() == case.as_dict()
    assert recovered.history[0]["at"] == "2026-10-12T00:00:00Z"
    assert recovered.escalations[0]["at"] == "2026-10-12T00:01:00Z"


def test_case_stale_transition_does_not_mutate_the_losing_snapshot():
    store = CaseStore()
    register = MssqlCaseRegister(store)
    winner = register.open("payment-original")
    loser = register.for_payment("payment-original")
    assert winner.transition("EVIDENCE_CAPTURED", actor="winner")
    with pytest.raises(StateConflict):
        loser.transition("BANK_NOTIFIED", actor="loser")
    assert loser.state == "CASE_OPENED"
    assert loser.history == []
    assert register.for_payment("payment-original").state == "EVIDENCE_CAPTURED"


def test_case_database_failure_does_not_mutate_state_or_fall_back_to_memory():
    store = CaseStore()
    register = MssqlCaseRegister(store)
    case = register.open("payment-original")
    store.fail = True
    with pytest.raises(RuntimeError, match="reconciliation"):
        case.transition("EVIDENCE_CAPTURED", actor="actor")
    assert case.state == "CASE_OPENED"
    assert case.history == []
    with pytest.raises(RuntimeError, match="reconciliation"):
        register.open("another-payment")
    assert store.load("CASE_STATE", "another-payment") is None


def test_case_concurrent_open_recovers_committed_original_id_without_retrying_write():
    existing = Case("CASE-original-imported-id", "payment-original", "protected-original",
                    opened_at="2026-10-11T23:00:00Z")

    class ConcurrentStore(CaseStore):
        writes = 0

        def save(self, domain, record_id, payload, **options):
            self.writes += 1
            self.rows[(domain, record_id)] = (1, existing.as_dict())
            raise StateConflict("Stale PCF state version")

    store = ConcurrentStore()
    recovered = MssqlCaseRegister(store).open("payment-original", protected_entity="protected-original")
    assert recovered.as_dict() == existing.as_dict()
    assert recovered.case_id == "CASE-original-imported-id"
    assert store.writes == 1


def test_case_open_rejects_protected_entity_reassignment():
    store = CaseStore()
    register = MssqlCaseRegister(store)
    original = register.open("payment-original", protected_entity="protected-original")
    with pytest.raises(StateConflict, match="protected entity"):
        register.open("payment-original", protected_entity="different-protected-entity")
    assert register.for_payment("payment-original").as_dict() == original.as_dict()


def test_operational_sql_readiness_verifies_database_and_both_schema_surfaces():
    connection = Connection(current=("state-test",))
    store = MssqlStateStore(lambda: connection, "tenant-1", lambda *args: None, expected_database="state-test")
    store.assert_ready()
    statements = [statement for statement, _ in connection.statements]
    assert statements == ["SELECT DB_NAME()",
                          "SELECT TOP (0) TenantId,Domain,RecordId,Version,Payload FROM pcf.StateRecords",
                          "SELECT TOP (0) TenantId,Domain,RecordId,Version,OperationId,CorrelationId,PayloadHash,Payload FROM pcf.StateHistory"]


def test_operational_sql_readiness_rejects_the_wrong_database_before_schema_reads():
    connection = Connection(current=("wrong-database",))
    store = MssqlStateStore(lambda: connection, "tenant-1", lambda *args: None, expected_database="state-test")
    with pytest.raises(RuntimeError, match="identity mismatch"):
        store.assert_ready()
    assert len(connection.statements) == 1


@pytest.mark.parametrize("row", [
    (1, '{"caseId":"original"}', None, None),
    (1, '{"caseId":"original"}', "incorrect-hash", '{"caseId":"original"}'),
    (1, '{"caseId":"altered"}', "incorrect-hash", '{"caseId":"original"}'),
])
def test_state_load_rejects_missing_or_changed_history_and_reports_failure(row):
    errors = []
    connection = Connection(current=row)
    store = MssqlStateStore(lambda: connection, "tenant-1", lambda *error: errors.append(error))
    with pytest.raises(RuntimeError, match="integrity mismatch"):
        store.load("CASE_STATE", "original-payment")
    assert errors[0][0] == "PCF_STATE_READ_FAILED"
    assert errors[0][1]
    assert connection.statements[0][1] == ("tenant-1", "CASE_STATE", "original-payment")


def test_state_load_preserves_original_payload_after_verifying_history_hash():
    payload = '{"caseId":"original","amount":"1.000000000000000001"}'
    connection = Connection(current=(3, payload, hashlib.sha256(payload.encode()).hexdigest(), payload))
    store = MssqlStateStore(lambda: connection, "tenant-1", lambda *args: None)
    version, decoded = store.load("CASE_STATE", "original-payment")
    assert version == 3
    assert decoded == {"caseId": "original", "amount": "1.000000000000000001"}


def test_production_state_factory_rejects_the_in_memory_test_mode(monkeypatch):
    monkeypatch.setenv("PCF_STATE_TEST_MODE", "true")
    with pytest.raises(RuntimeError, match="test-mode case storage"):
        from_env(lambda *args: None)


def test_production_manifest_requires_distinct_sql_writers_and_state_tenant():
    import yaml

    manifest = Path(__file__).parents[1] / "k8s.yaml"
    documents = list(yaml.safe_load_all(manifest.read_text(encoding="utf-8")))
    deployment = next(document for document in documents if document and document.get("kind") == "Deployment")
    container = next(item for item in deployment["spec"]["template"]["spec"]["containers"] if item["name"] == "pcf")
    environment = container["env"]
    assert len({item["name"] for item in environment}) == len(environment)
    by_name = {item["name"]: item for item in environment}
    for name in ("PCF_STATE_SQL_WRITER_CONNECTION_STRING", "PCF_STATE_TENANT_ID", "PCF_LEDGER_SQL_WRITER_CONNECTION_STRING"):
        reference = by_name[name]["valueFrom"]["secretKeyRef"]
        assert reference["name"] == "korenet-secrets" and reference["key"] == name
        assert reference.get("optional") is not True
    assert by_name["PCF_STATE_SQL_DATABASE"]["value"] == "KoreNetProd"
    assert all(set(item) <= {"name", "value", "valueFrom"} for item in environment)


@pytest.fixture(scope="module")
def isolated_sql_dsn():
    dsn = os.environ.get("PCF_STATE_TEST_SQL_DSN")
    if not dsn:
        pytest.skip("Disposable SQL Server state test configuration is not supplied")
    import pyodbc

    server = re.search(r"(?:^|;)Server=127\.0\.0\.1,(\d+);", dsn, re.IGNORECASE)
    if not server or int(server.group(1)) == 1433 or dsn.lower().count("server=") != 1:
        raise RuntimeError("State integration SQL must use a disposable loopback port")
    if "database=pcf_state_test;" not in dsn.lower() or dsn.lower().count("database=") != 1:
        raise RuntimeError("State integration SQL requires the disposable pcf_state_test database")
    master_dsn = re.sub(r"Database=pcf_state_test;", "Database=master;", dsn, flags=re.IGNORECASE)
    created = False
    with closing(pyodbc.connect(master_dsn, autocommit=True, timeout=3)) as admin:
        admin.timeout = 10
        try:
            if admin.cursor().execute("SELECT DB_ID(N'pcf_state_test')").fetchone()[0] is not None:
                raise RuntimeError("Refusing to replace an existing SQL state integration database")
            admin.cursor().execute("CREATE DATABASE pcf_state_test")
            created = True
            migration = Path(__file__).parents[1] / "pcf" / "migrations" / "20261012_operational_state_v1.sql"
            with closing(pyodbc.connect(dsn, autocommit=True, timeout=3)) as connection:
                connection.cursor().execute(migration.read_text(encoding="utf-8"))
            yield dsn
        finally:
            if created:
                admin.cursor().execute("ALTER DATABASE pcf_state_test SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
                admin.cursor().execute("DROP DATABASE pcf_state_test")


def real_state_store(dsn, tenant, errors):
    import pyodbc

    return MssqlStateStore(lambda: pyodbc.connect(dsn, autocommit=False, timeout=3), tenant,
                           lambda *error: errors.append(error), expected_database="pcf_state_test")


def test_sql_case_restart_recovers_payload_and_atomic_history(isolated_sql_dsn):
    import pyodbc

    tenant = str(uuid4())
    store = real_state_store(isolated_sql_dsn, tenant, [])
    store.assert_ready()
    case = MssqlCaseRegister(store).open("original-payment", protected_entity="original-protected-entity")
    original_id = case.case_id
    assert case.transition("EVIDENCE_CAPTURED", actor="original-actor", at="2026-10-12T00:00:00Z")
    case.escalate("HIGH", actor="original-actor", at="2026-10-12T00:01:00Z")
    recovered = MssqlCaseRegister(real_state_store(isolated_sql_dsn, tenant, [])).for_payment("original-payment")
    assert recovered.case_id == original_id
    assert recovered.as_dict() == case.as_dict()
    with closing(pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)) as connection:
        versions = connection.cursor().execute(
            "SELECT Version FROM pcf.StateHistory WHERE TenantId=? AND Domain=? AND RecordId=? ORDER BY Version",
            tenant, "CASE_STATE", "original-payment",
        ).fetchall()
    assert [row[0] for row in versions] == [1, 2, 3]


def test_sql_stale_case_write_preserves_committed_state(isolated_sql_dsn):
    errors = []
    store = real_state_store(isolated_sql_dsn, str(uuid4()), errors)
    register = MssqlCaseRegister(store)
    winner = register.open("original-payment")
    loser = register.for_payment("original-payment")
    assert winner.transition("EVIDENCE_CAPTURED", actor="winner")
    with pytest.raises(StateConflict):
        loser.transition("BANK_NOTIFIED", actor="loser")
    assert loser.state == "CASE_OPENED"
    assert register.for_payment("original-payment").as_dict() == winner.as_dict()
    assert errors[0][0] == "PCF_STATE_WRITE_FAILED"


def test_sql_state_isolated_by_tenant_and_operation_replay(isolated_sql_dsn):
    first = real_state_store(isolated_sql_dsn, str(uuid4()), [])
    second = real_state_store(isolated_sql_dsn, str(uuid4()), [])
    payload = {"originalIdentifier": "unchanged", "exactValue": Decimal("1.000000000000000001")}
    options = {"expected_version": 0, "operation_id": "original-operation", "correlation_id": "original-correlation"}
    assert first.save("TRANSACTION_TWIN", "original-id", payload, **options) == 1
    assert first.save("TRANSACTION_TWIN", "original-id", payload, **options) == 1
    assert second.load("TRANSACTION_TWIN", "original-id") is None
    assert first.load("TRANSACTION_TWIN", "original-id")[1]["exactValue"] == "1.000000000000000001"
    with pytest.raises(StateConflict):
        first.save("TRANSACTION_TWIN", "other-id", payload, **options)


def test_sql_concurrent_case_open_returns_one_committed_identifier(isolated_sql_dsn):
    from concurrent.futures import ThreadPoolExecutor
    import threading

    barrier = threading.Barrier(2)
    local = threading.local()
    base = real_state_store(isolated_sql_dsn, str(uuid4()), [])

    class ConcurrentSqlStore(MssqlStateStore):
        def load(self, domain, record_id):
            result = super().load(domain, record_id)
            if not getattr(local, "initial_read_complete", False):
                local.initial_read_complete = True
                barrier.wait(timeout=10)
            return result

    store = ConcurrentSqlStore(base.connect, base.tenant_id, base.report_error, expected_database="pcf_state_test")
    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(lambda: MssqlCaseRegister(store).open("same-payment", protected_entity="same-entity"))
                   for _ in range(2)]
        cases = [future.result(timeout=20) for future in futures]
    assert cases[0].as_dict() == cases[1].as_dict()
    assert len(store.records("CASE_STATE")) == 1