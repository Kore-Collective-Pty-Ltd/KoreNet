import hashlib
import os
import re
import sys
from contextlib import closing
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import pytest
from test_durable_outbox import Client as OutboxTestClient
from test_durable_outbox import setup as outbox_setup

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf.assurance import Case
from pcf.state_mssql import (
    MssqlCaseRegister,
    MssqlStateStore,
    StateConflict,
    encode,
    from_env,
)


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
        self.rows = []
        if "sys.check_constraints" in sql:
            self.rows = [
                (
                    "([Domain] IN ('TRANSACTION_TWIN','CASE_STATE','PAYMENT_COVERAGE','FAILED_RESPONSE_INCIDENT','LEDGER_OUTBOX','LEDGER_INBOX','LEDGER_BALANCE_OBSERVATION'))",
                )
            ]
        if self.fail and "INSERT pcf.StateHistory" in sql:
            raise RuntimeError("offline injected failure")
        return self

    def fetchone(self):
        return self.row

    def fetchall(self):
        return self.rows

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        pass


def save(connection, **overrides):
    options = dict(
        expected_version=0, operation_id="operation-1", correlation_id="correlation-1"
    )
    options.update(overrides)
    return MssqlStateStore(lambda: connection, "tenant-1", lambda *args: None).save(
        "TRANSACTION_TWIN",
        "original-id",
        {"amount": Decimal("1.000000000000000001")},
        **options,
    )


def test_state_exact_value_and_atomic_history():
    connection = Connection()
    assert save(connection) == 1
    assert connection.commits == 1
    assert "1.000000000000000001" in connection.statements[-1][1][-1]
    assert connection.statements[-1][1][:3] == (
        "tenant-1",
        "TRANSACTION_TWIN",
        "original-id",
    )


def test_operation_history_lookup_preserves_original_version_and_tenant_scope():
    payload = {"comparison": {"delta": "-20"}}
    body = encode(payload)
    connection = Connection(
        prior=("synthetic-cursor", 2, body, hashlib.sha256(body.encode()).hexdigest())
    )
    store = MssqlStateStore(lambda: connection, "synthetic-tenant", lambda *args: None)
    assert store.load_operation(
        "LEDGER_BALANCE_OBSERVATION", "synthetic-event", "synthetic-cursor"
    ) == (2, payload)
    sql, parameters = connection.statements[0]
    assert "TenantId=? AND Domain=? AND OperationId=?" in sql
    assert parameters == (
        "synthetic-tenant",
        "LEDGER_BALANCE_OBSERVATION",
        "synthetic-event",
    )
    assert connection.commits == 0


def test_operation_history_lookup_missing_is_not_an_outcome():
    store = MssqlStateStore(
        lambda: Connection(), "synthetic-tenant", lambda *args: None
    )
    assert (
        store.load_operation(
            "LEDGER_BALANCE_OBSERVATION", "synthetic-event", "synthetic-cursor"
        )
        is None
    )


def test_operation_history_lookup_rejects_wrong_cursor_and_corrupt_payload():
    body = encode({"comparison": None})
    connection = Connection(
        prior=("wrong-cursor", 1, body, hashlib.sha256(body.encode()).hexdigest())
    )
    store = MssqlStateStore(lambda: connection, "synthetic-tenant", lambda *args: None)
    with pytest.raises(StateConflict, match="another state record"):
        store.load_operation(
            "LEDGER_BALANCE_OBSERVATION", "synthetic-event", "synthetic-cursor"
        )
    connection.prior = ("synthetic-cursor", 1, body, "incorrect-hash")
    with pytest.raises(RuntimeError, match="payload integrity"):
        store.load_operation(
            "LEDGER_BALANCE_OBSERVATION", "synthetic-event", "synthetic-cursor"
        )


def test_balance_state_uses_existing_atomic_record_history_transaction():
    connection = Connection()
    store = MssqlStateStore(lambda: connection, "synthetic-tenant", lambda *args: None)
    assert (
        store.save(
            "LEDGER_BALANCE_OBSERVATION",
            "synthetic-cursor",
            {"comparison": None},
            expected_version=0,
            operation_id="synthetic-event",
            correlation_id="synthetic-correlation",
        )
        == 1
    )
    assert connection.commits == 1
    assert "INSERT pcf.StateHistory" in connection.statements[-1][0]


def test_outbox_state_uses_atomic_versioned_history_and_tenant_scope():
    connection = Connection()
    store = MssqlStateStore(lambda: connection, "synthetic-tenant", lambda *args: None)
    assert (
        store.save(
            "LEDGER_OUTBOX",
            "synthetic-message",
            {"status": "PENDING", "attempts": 0},
            expected_version=0,
            operation_id="synthetic-enqueue",
            correlation_id="synthetic-correlation",
        )
        == 1
    )
    assert connection.commits == 1
    assert connection.statements[-1][1][:3] == (
        "synthetic-tenant",
        "LEDGER_OUTBOX",
        "synthetic-message",
    )
    assert "INSERT pcf.StateHistory" in connection.statements[-1][0]


def test_schema_probe_accepts_migration_table_constraint_only_when_enforced():
    connection = Connection(current=("synthetic-database",))
    store = MssqlStateStore(
        lambda: connection,
        "synthetic-tenant",
        lambda *args: None,
        expected_database="synthetic-database",
    )
    store.assert_ready()
    query = next(
        sql for sql, _ in connection.statements if "sys.check_constraints" in sql
    )
    assert "cc.parent_column_id = 0" in query
    assert "CK_pcf_StateRecords_Domain" in query
    assert "cc.is_disabled = 0" in query and "cc.is_not_trusted = 0" in query


def test_outbox_reads_are_bounded_due_filtered_and_tenant_scoped():
    connection = Connection()
    store = MssqlStateStore(lambda: connection, "synthetic-tenant", lambda *args: None)
    assert store.outbox_items(limit=7, now=1000) == []
    statement, parameters = connection.statements[-1]
    assert "TOP (?)" in statement
    assert "records.TenantId=? AND records.Domain=?" in statement
    assert "$.leaseUntil" in statement and "$.nextAttemptAt" in statement
    assert parameters == (7, "synthetic-tenant", "LEDGER_OUTBOX", 1000, 1000)
    assert store.outbox_counts() == {}
    assert connection.statements[-1][1] == ("synthetic-tenant", "LEDGER_OUTBOX")


def test_state_stale_writer_rolls_back():
    connection = Connection(current=(3,))
    with pytest.raises(StateConflict):
        save(connection)
    assert connection.rollbacks == 1
    assert connection.commits == 0


def test_state_retry_is_idempotent():
    digest = hashlib.sha256(
        encode({"amount": Decimal("1.000000000000000001")}).encode()
    ).hexdigest()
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


def test_twin_unversioned_change_cannot_replace_persisted_evidence():
    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    state = OperationalState()
    state._store = CaseStore()
    original = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")
    state.save_twin(original, "original-correlation")
    with pytest.raises(StateConflict, match="evidence.*version"):
        state.save_twin(TransactionTwin("original-payment"), "stale-correlation")
    assert (
        state._store.load("TRANSACTION_TWIN", original.payment_key)[1]
        == original.as_dict()
    )


def test_twin_version_captured_before_computation_rejects_late_writer():
    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    state = OperationalState()
    state._store = CaseStore()
    baseline = state.twin_version("original-payment")
    winner = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")
    state.save_twin(winner, "winner-correlation", expected_version=baseline)
    with pytest.raises(StateConflict):
        state.save_twin(
            TransactionTwin("original-payment"),
            "loser-correlation",
            expected_version=baseline,
        )
    assert (
        state._store.load("TRANSACTION_TWIN", winner.payment_key)[1] == winner.as_dict()
    )


def test_twin_service_captures_baseline_before_collecting_evidence():
    from pcf.service import persist_transaction_twin
    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    state = OperationalState()
    state._store = CaseStore()
    winner = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")

    def collect(payment_key):
        state.save_twin(winner, "winner-correlation", expected_version=0)
        return {"kore_id": payment_key}, {}

    with pytest.raises(StateConflict):
        persist_transaction_twin(
            "original-payment", "stale-correlation", collect=collect, state=state
        )
    assert (
        state._store.load("TRANSACTION_TWIN", winner.payment_key)[1] == winner.as_dict()
    )
    assert state._store.errors == [("PCF_TWIN_SNAPSHOT_CONFLICT", "stale-correlation")]


@pytest.fixture
def http_twin(monkeypatch):
    from fastapi.testclient import TestClient
    from pcf import app, state_mssql
    from pcf.state_mssql import OperationalState

    state = OperationalState()
    state._store = CaseStore()
    errors = []
    monkeypatch.setattr(state_mssql, "STATE", state)
    monkeypatch.setattr(
        app.ledger_api.OUTBOX,
        "report_infrastructure_error",
        lambda code, correlation_id: errors.append((code, correlation_id)),
    )
    client = TestClient(app.app)
    yield client, state, errors
    client.close()


def test_http_twin_persists_changed_snapshot_with_baseline_before_collector(
    monkeypatch, http_twin
):
    from pcf import app
    from pcf.twin import TransactionTwin

    client, state, errors = http_twin
    original = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")
    state.save_twin(original, "original-correlation", expected_version=0)
    captured = []
    twin_version = state.twin_version

    def baseline(payment_key):
        version = twin_version(payment_key)
        captured.append(version)
        return version

    def collect(payment_key):
        assert captured == [1]
        return {"kore_id": payment_key}, {}

    monkeypatch.setattr(state, "twin_version", baseline)
    monkeypatch.setattr(app.source_factory, "collect", collect)
    response = client.get("/payments/original-payment/twin")
    assert response.status_code == 200
    assert response.json() != original.as_dict()
    assert state._store.load("TRANSACTION_TWIN", original.payment_key) == (
        2,
        response.json(),
    )
    assert len(state._store.history) == 2
    assert state._store.history[-1][-1]
    assert errors == state._store.errors == []


def test_http_twin_rejects_concurrent_stale_computation_without_overwriting(
    monkeypatch, http_twin
):
    from pcf import app
    from pcf.twin import TransactionTwin

    client, state, errors = http_twin
    winner = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")

    def collect(payment_key):
        state.save_twin(winner, "winner-correlation", expected_version=0)
        return {"kore_id": payment_key}, {}

    monkeypatch.setattr(app.source_factory, "collect", collect)
    response = client.get("/payments/original-payment/twin")
    assert response.status_code == 503
    assert response.json() == {"detail": "Operational twin persistence unavailable"}
    assert state._store.load("TRANSACTION_TWIN", winner.payment_key) == (
        1,
        winner.as_dict(),
    )
    assert len(state._store.history) == 1
    assert state._store.errors == [("PCF_TWIN_SNAPSHOT_CONFLICT", errors[0][1])]
    assert errors == [("PCF_TWIN_PERSISTENCE_UNAVAILABLE", errors[0][1])]


def test_http_twin_missing_payment_returns_404_without_persistence(
    monkeypatch, http_twin
):
    from pcf import app

    client, state, errors = http_twin
    monkeypatch.setattr(app.source_factory, "collect", lambda payment_key: ({}, {}))
    response = client.get("/payments/missing-payment/twin")
    assert response.status_code == 404
    assert response.json() == {"detail": "payment not found"}
    assert state._store.history == []
    assert errors == []


@pytest.mark.parametrize("exception_type", [RuntimeError, KeyError])
def test_http_twin_source_failure_returns_sanitized_503(
    monkeypatch, http_twin, exception_type
):
    from pcf import app

    client, state, errors = http_twin

    def collect(payment_key):
        raise exception_type("private source failure detail")

    monkeypatch.setattr(app.source_factory, "collect", collect)
    response = client.get("/payments/original-payment/twin")
    assert response.status_code == 503
    assert response.json() == {"detail": "Evidence source unavailable"}
    assert state._store.history == []
    assert errors == [("PCF_TWIN_SOURCE_UNAVAILABLE", errors[0][1])]


@pytest.mark.parametrize("failure_stage", ["baseline", "save"])
def test_http_twin_persistence_failure_returns_sanitized_503(
    monkeypatch, http_twin, failure_stage
):
    from pcf import app
    from pcf.twin import TransactionTwin

    client, state, errors = http_twin
    original = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")
    state.save_twin(original, "original-correlation", expected_version=0)
    collected = []

    def collect(payment_key):
        collected.append(payment_key)
        return {"kore_id": payment_key}, {}

    def baseline(payment_key):
        raise RuntimeError("private database failure detail")

    monkeypatch.setattr(app.source_factory, "collect", collect)
    if failure_stage == "baseline":
        monkeypatch.setattr(state, "twin_version", baseline)
    else:
        state._store.fail = True
    response = client.get("/payments/original-payment/twin")
    assert response.status_code == 503
    assert response.json() == {"detail": "Operational twin persistence unavailable"}
    assert collected == ([] if failure_stage == "baseline" else [original.payment_key])
    assert state._store.load("TRANSACTION_TWIN", original.payment_key) == (
        1,
        original.as_dict(),
    )
    assert len(state._store.history) == 1
    assert errors == [("PCF_TWIN_PERSISTENCE_UNAVAILABLE", errors[0][1])]


def test_twin_reload_and_versioned_change_do_not_rank_states_or_timestamps():
    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    store = CaseStore()
    state = OperationalState()
    state._store = store
    original = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")
    assert state.save_twin(original, "original-correlation", expected_version=0) == 1
    restarted = OperationalState()
    restarted._store = store
    assert restarted.twin_version(original.payment_key) == 1
    assert restarted.save_twin(original, "replay-correlation") == 1
    changed = TransactionTwin(original.payment_key, observed_state="UNKNOWN")
    assert restarted.save_twin(changed, "changed-correlation", expected_version=1) == 2
    assert store.load("TRANSACTION_TWIN", original.payment_key) == (
        2,
        changed.as_dict(),
    )
    assert len(store.history) == 2


def test_parallel_twin_writers_reject_loser_and_reload_winner():
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, Lock

    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    barrier, lock = Barrier(2), Lock()

    class ParallelStore(CaseStore):
        def save(self, *args, **kwargs):
            with lock:
                return super().save(*args, **kwargs)

    store = ParallelStore()

    def write(observed_state):
        state = OperationalState()
        state._store = store
        baseline = state.twin_version("same-payment")
        barrier.wait(timeout=5)
        current = TransactionTwin("same-payment", observed_state=observed_state)
        try:
            state.save_twin(current, observed_state, expected_version=baseline)
        except StateConflict:
            return None
        return current.as_dict()

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(write, ["UNKNOWN", "DELIVERY_FINAL"]))
    winners = [result for result in results if result is not None]
    assert len(winners) == len(store.history) == 1
    assert store.load("TRANSACTION_TWIN", "same-payment") == (1, winners[0])


class CaseStore:
    tenant_id = "test-tenant"

    def __init__(self):
        self.rows = {}
        self.history = []
        self.fail = False
        self.errors = []

    def report_error(self, code, correlation_id):
        self.errors.append((code, correlation_id))

    def load(self, domain, record_id):
        return deepcopy(self.rows.get((domain, record_id)))

    def records(self, domain):
        return [
            deepcopy(value)
            for (stored_domain, _), value in self.rows.items()
            if stored_domain == domain
        ]

    def save(
        self,
        domain,
        record_id,
        payload,
        *,
        expected_version,
        operation_id,
        correlation_id,
    ):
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
    case = MssqlCaseRegister(store).open(
        "payment-original", protected_entity="protected-original"
    )
    original_id = case.case_id
    assert case.transition(
        "EVIDENCE_CAPTURED", actor="actor-original", at="2026-10-12T00:00:00Z"
    )
    case.escalate("HIGH", actor="actor-original", at="2026-10-12T00:01:00Z")
    restarted = MssqlCaseRegister(store)
    recovered = restarted.for_payment("payment-original")
    assert recovered.case_id == original_id
    assert recovered.as_dict() == case.as_dict()
    assert restarted.get(original_id).as_dict() == case.as_dict()
    assert recovered.history[0]["at"] == "2026-10-12T00:00:00Z"
    assert recovered.escalations[0]["at"] == "2026-10-12T00:01:00Z"


def test_assurance_closed_case_reload_never_reopens():
    store = CaseStore()
    case = MssqlCaseRegister(store).open("original-payment")
    assert case.transition("CASE_CLOSED", actor="original-reviewer")
    closed = deepcopy(case.as_dict())
    restarted = MssqlCaseRegister(store)
    recovered = restarted.open("original-payment")
    assert recovered.as_dict() == closed
    assert recovered.transition("INVESTIGATING", actor="late-reviewer") is False
    assert restarted.for_payment("original-payment").as_dict() == closed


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
    existing = Case(
        "CASE-original-imported-id",
        "payment-original",
        "protected-original",
        opened_at="2026-10-11T23:00:00Z",
    )

    class ConcurrentStore(CaseStore):
        writes = 0

        def save(self, domain, record_id, payload, **options):
            self.writes += 1
            self.rows[(domain, record_id)] = (1, existing.as_dict())
            raise StateConflict("Stale PCF state version")

    store = ConcurrentStore()
    recovered = MssqlCaseRegister(store).open(
        "payment-original", protected_entity="protected-original"
    )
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
    store = MssqlStateStore(
        lambda: connection,
        "tenant-1",
        lambda *args: None,
        expected_database="state-test",
    )
    store.assert_ready()
    statements = [statement for statement, _ in connection.statements]
    assert statements == [
        "SELECT DB_NAME()",
        "SELECT TOP (0) TenantId,Domain,RecordId,Version,Payload FROM pcf.StateRecords",
        "SELECT TOP (0) TenantId,Domain,RecordId,Version,OperationId,CorrelationId,PayloadHash,Payload FROM pcf.StateHistory",
        statements[-1],
    ]
    assert "sys.check_constraints" in statements[-1]


def test_operational_sql_readiness_rejects_state_schema_without_v14_domains():
    connection = Connection(current=("state-test",))
    original_execute = connection.execute

    def execute(sql, *parameters):
        result = original_execute(sql, *parameters)
        if "sys.check_constraints" in sql:
            connection.rows = [("([Domain] IN ('TRANSACTION_TWIN','CASE_STATE'))",)]
        return result

    connection.execute = execute
    store = MssqlStateStore(
        lambda: connection,
        "tenant-1",
        lambda *args: None,
        expected_database="state-test",
    )
    with pytest.raises(RuntimeError, match="required operational/outbox state domains"):
        store.assert_ready()


def test_operational_sql_readiness_rejects_the_wrong_database_before_schema_reads():
    connection = Connection(current=("wrong-database",))
    store = MssqlStateStore(
        lambda: connection,
        "tenant-1",
        lambda *args: None,
        expected_database="state-test",
    )
    with pytest.raises(RuntimeError, match="identity mismatch"):
        store.assert_ready()
    assert len(connection.statements) == 1


@pytest.mark.parametrize(
    "row",
    [
        (1, '{"caseId":"original"}', None, None),
        (1, '{"caseId":"original"}', "incorrect-hash", '{"caseId":"original"}'),
        (1, '{"caseId":"altered"}', "incorrect-hash", '{"caseId":"original"}'),
    ],
)
def test_state_load_rejects_missing_or_changed_history_and_reports_failure(row):
    errors = []
    connection = Connection(current=row)
    store = MssqlStateStore(
        lambda: connection, "tenant-1", lambda *error: errors.append(error)
    )
    with pytest.raises(RuntimeError, match="integrity mismatch"):
        store.load("CASE_STATE", "original-payment")
    assert errors[0][0] == "PCF_STATE_READ_FAILED"
    assert errors[0][1]
    assert connection.statements[0][1] == ("tenant-1", "CASE_STATE", "original-payment")


def test_state_load_preserves_original_payload_after_verifying_history_hash():
    payload = '{"caseId":"original","amount":"1.000000000000000001"}'
    connection = Connection(
        current=(3, payload, hashlib.sha256(payload.encode()).hexdigest(), payload)
    )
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
    deployment = next(
        document
        for document in documents
        if document and document.get("kind") == "Deployment"
    )
    container = next(
        item
        for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == "pcf"
    )
    environment = container["env"]
    assert len({item["name"] for item in environment}) == len(environment)
    by_name = {item["name"]: item for item in environment}
    for name in (
        "PCF_STATE_SQL_WRITER_CONNECTION_STRING",
        "PCF_STATE_TENANT_ID",
        "PCF_LEDGER_SQL_WRITER_CONNECTION_STRING",
    ):
        reference = by_name[name]["valueFrom"]["secretKeyRef"]
        assert reference["name"] == "korenet-secrets" and reference["key"] == name
        assert reference.get("optional") is not True
    assert by_name["PCF_STATE_SQL_DATABASE"]["value"] == "KoreNetProd"
    assert all(set(item) <= {"name", "value", "valueFrom"} for item in environment)


def _sql_test_database(dsn):
    parts = {}
    for item in dsn.split(";"):
        if not item.strip():
            continue
        key, separator, value = item.partition("=")
        key = key.strip().lower()
        if not separator or key in parts:
            raise RuntimeError("Ambiguous state integration SQL configuration")
        parts[key] = value.strip()
    server = parts.get("server", "")
    database = parts.get("database", "")
    if re.fullmatch(
        r"tcp:[a-z0-9-]+\.database\.windows\.net,1433", server, re.IGNORECASE
    ):
        # Disposable Azure SQL test database: Entra token auth only, no password path.
        allowed = {
            "driver",
            "server",
            "database",
            "encrypt",
            "trustservercertificate",
            "connection timeout",
        }
        if (
            set(parts) - allowed
            or parts.get("encrypt", "").lower() != "yes"
            or not re.fullmatch(r"PcfStateTest_[a-f0-9]{8,32}", database)
        ):
            raise RuntimeError(
                "Azure SQL state tests require a disposable PcfStateTest_<hex> database with token auth"
            )
    else:
        port = re.fullmatch(r"127\.0\.0\.1,(\d+)", server)
        allowed = {
            "driver",
            "server",
            "database",
            "uid",
            "pwd",
            "encrypt",
            "trustservercertificate",
        }
        if (
            set(parts) - allowed
            or not port
            or not 0 < int(port.group(1)) <= 65535
            or int(port.group(1)) == 1433
        ):
            raise RuntimeError(
                "State integration SQL must use a disposable loopback port"
            )
        if database != "pcf_state_test":
            raise RuntimeError(
                "State integration SQL requires the disposable pcf_state_test database"
            )
    return database


_AZURE_DSN = (
    "Driver={ODBC Driver 17 for SQL Server};Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
    "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30"
)


@pytest.mark.parametrize(
    "suffix",
    [
        ";UID=operator",
        ";PWD=not-a-credential",
        ";Data Source=remote",
        ";Server=remote",
        ";Database=KoreNetProd",
        ";AttachDBFileName=C:\\existing.mdf",
        ";DSN=another-server",
        ";Trusted_Connection=yes",
        ";Authentication=SqlPassword",
    ],
)
def test_azure_fixture_rejects_authentication_and_target_overrides(suffix):
    dsn = f"{_AZURE_DSN};Database=PcfStateTest_{uuid4().hex}"
    with pytest.raises(RuntimeError):
        _sql_test_database(dsn + suffix)


@pytest.mark.parametrize(
    "database", ["master", "KoreNetProd", "pcf_state_test", "PcfStateTest_other"]
)
def test_azure_fixture_rejects_non_disposable_database(database):
    with pytest.raises(RuntimeError, match="disposable"):
        _sql_test_database(f"{_AZURE_DSN};Database={database}")


def test_azure_fixture_requires_encryption():
    with pytest.raises(RuntimeError, match="disposable"):
        _sql_test_database(
            _AZURE_DSN.replace("Encrypt=yes", "Encrypt=no")
            + f";Database=PcfStateTest_{uuid4().hex}"
        )


def test_azure_fixture_accepts_only_unique_token_auth_database():
    database = "PcfStateTest_" + uuid4().hex
    assert _sql_test_database(f"{_AZURE_DSN};Database={database}") == database


@pytest.fixture(scope="module")
def isolated_sql_dsn():
    from korenet_infrastructure.testing import azure_sql

    dsn = os.environ.get("PCF_STATE_TEST_SQL_DSN")
    if not dsn:
        if not azure_sql.enabled():
            pytest.skip(
                "Disposable SQL Server state test configuration is not supplied"
            )
        from _pytest.monkeypatch import MonkeyPatch

        # Module-scoped: the store opens pyodbc itself, so patch for the module's lifetime.
        patch = MonkeyPatch()
        try:
            with azure_sql.disposable_database("PcfStateTest", patch) as db:
                for name in (
                    "20261012_operational_state_v1.sql",
                    "20261223_failed_response_state_domains.sql",
                    "20261224_ledger_outbox_state_domain.sql",
                    "20261224_ledger_pipeline_inbox.sql",
                    "20261224_ledger_state_observations.sql",
                ):
                    db.execute_file(
                        Path(__file__).parents[1] / "pcf" / "migrations" / name
                    )
                _sql_test_database(db.dsn)
                yield db.dsn
        finally:
            patch.undo()
        return
    import pyodbc

    database = _sql_test_database(dsn)
    master_dsn = re.sub(r"(?i)(^|;)\s*Database\s*=[^;]+", r"\1Database=master", dsn)
    created = False
    with closing(pyodbc.connect(master_dsn, autocommit=True, timeout=3)) as admin:
        admin.timeout = 10
        try:
            if (
                admin.cursor().execute("SELECT DB_ID(?)", database).fetchone()[0]
                is not None
            ):
                raise RuntimeError(
                    "Refusing to replace an existing SQL state integration database"
                )
            admin.cursor().execute(f"CREATE DATABASE [{database}]")
            created = True
            with closing(pyodbc.connect(dsn, autocommit=True, timeout=3)) as connection:
                for name in (
                    "20261012_operational_state_v1.sql",
                    "20261223_failed_response_state_domains.sql",
                    "20261224_ledger_outbox_state_domain.sql",
                    "20261224_ledger_pipeline_inbox.sql",
                    "20261224_ledger_state_observations.sql",
                ):
                    migration = Path(__file__).parents[1] / "pcf" / "migrations" / name
                    connection.cursor().execute(migration.read_text(encoding="utf-8"))
            yield dsn
        finally:
            if created:
                admin.timeout = 60
                admin.cursor().execute(
                    f"ALTER DATABASE [{database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
                    f"DROP DATABASE [{database}];"
                )


def real_state_store(dsn, tenant, errors):
    import pyodbc

    return MssqlStateStore(
        lambda: pyodbc.connect(dsn, autocommit=False, timeout=3),
        tenant,
        lambda *error: errors.append(error),
        expected_database=_sql_test_database(dsn),
    )


def test_sql_balance_observation_restart_recovers_original_comparison(isolated_sql_dsn):
    from pcf import ledger_live as ll
    from pcf.durable_outbox import DurableBalanceObservations
    from test_ledger_live import ev

    tenant = str(uuid4())
    store = real_state_store(isolated_sql_dsn, tenant, [])
    store.assert_ready()
    events = [
        ev(
            ll.EvidenceType.CAMT053_STATEMENT,
            ll.LedgerEventType.ENTRY_POSTED,
            source="wi-sbza",
            inst="SBZAZAJJ",
            tenant_id=tenant,
            account_id="synthetic-sql-account",
            booked_balance=value,
            currency="USD",
        )
        for value in ("100", "80", "90")
    ]
    first = DurableBalanceObservations(lambda: store)
    assert first.observe(events[0]) is None
    original = first.observe(events[1])
    assert original["delta"] == "-20.0000"
    second = DurableBalanceObservations(
        lambda: real_state_store(isolated_sql_dsn, tenant, [])
    )
    assert second.observe(events[2])["delta"] == "10.0000"
    assert second.observe(events[1]) == original
    rows = store.record_items(DurableBalanceObservations.DOMAIN)
    assert len(rows) == 1 and rows[0][1] == 3
    assert rows[0][2]["event"]["ledger_event_id"] == events[2].ledger_event_id


def test_sql_case_restart_recovers_payload_and_atomic_history(isolated_sql_dsn):
    import pyodbc

    tenant = str(uuid4())
    store = real_state_store(isolated_sql_dsn, tenant, [])
    store.assert_ready()
    case = MssqlCaseRegister(store).open(
        "original-payment", protected_entity="original-protected-entity"
    )
    original_id = case.case_id
    assert case.transition(
        "EVIDENCE_CAPTURED", actor="original-actor", at="2026-10-12T00:00:00Z"
    )
    case.escalate("HIGH", actor="original-actor", at="2026-10-12T00:01:00Z")
    recovered = MssqlCaseRegister(
        real_state_store(isolated_sql_dsn, tenant, [])
    ).for_payment("original-payment")
    assert recovered.case_id == original_id
    assert recovered.as_dict() == case.as_dict()
    with closing(
        pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)
    ) as connection:
        versions = (
            connection.cursor()
            .execute(
                "SELECT Version FROM pcf.StateHistory WHERE TenantId=? AND Domain=? AND RecordId=? ORDER BY Version",
                tenant,
                "CASE_STATE",
                "original-payment",
            )
            .fetchall()
        )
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
    payload = {
        "originalIdentifier": "unchanged",
        "exactValue": Decimal("1.000000000000000001"),
    }
    options = {
        "expected_version": 0,
        "operation_id": "original-operation",
        "correlation_id": "original-correlation",
    }
    assert first.save("TRANSACTION_TWIN", "original-id", payload, **options) == 1
    assert first.save("TRANSACTION_TWIN", "original-id", payload, **options) == 1
    assert second.load("TRANSACTION_TWIN", "original-id") is None
    assert (
        first.load("TRANSACTION_TWIN", "original-id")[1]["exactValue"]
        == "1.000000000000000001"
    )
    with pytest.raises(StateConflict):
        first.save("TRANSACTION_TWIN", "other-id", payload, **options)


def test_sql_concurrent_case_open_returns_one_committed_identifier(isolated_sql_dsn):
    import threading
    from concurrent.futures import ThreadPoolExecutor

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

    store = ConcurrentSqlStore(
        base.connect,
        base.tenant_id,
        base.report_error,
        expected_database=base.expected_database,
    )
    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [
            workers.submit(
                lambda: MssqlCaseRegister(store).open(
                    "same-payment", protected_entity="same-entity"
                )
            )
            for _ in range(2)
        ]
        cases = [future.result(timeout=20) for future in futures]
    assert cases[0].as_dict() == cases[1].as_dict()
    assert len(store.records("CASE_STATE")) == 1


def test_sql_twin_restart_and_concurrent_updates_preserve_winner(isolated_sql_dsn):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    tenant = str(uuid4())
    initial = OperationalState()
    initial._store = real_state_store(isolated_sql_dsn, tenant, [])
    original = TransactionTwin("original-payment")
    assert initial.save_twin(original, "initial-correlation", expected_version=0) == 1
    barrier = Barrier(2)

    def update(owner):
        state = OperationalState()
        state._store = real_state_store(isolated_sql_dsn, tenant, [])
        baseline = state.twin_version(original.payment_key)
        current = TransactionTwin(original.payment_key, current_owner=owner)
        barrier.wait(timeout=10)
        try:
            state.save_twin(current, owner, expected_version=baseline)
        except StateConflict:
            return None
        return current.as_dict()

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(update, ["first-observer", "second-observer"]))
    winners = [result for result in results if result is not None]
    assert len(winners) == 1
    restarted = OperationalState()
    restarted._store = real_state_store(isolated_sql_dsn, tenant, [])
    assert restarted._store.load("TRANSACTION_TWIN", original.payment_key) == (
        2,
        winners[0],
    )
    with pytest.raises(StateConflict, match="evidence.*version"):
        restarted.save_twin(original, "unversioned-correlation")


def test_sql_assurance_closed_case_restart_is_terminal(isolated_sql_dsn):
    tenant = str(uuid4())
    case = MssqlCaseRegister(real_state_store(isolated_sql_dsn, tenant, [])).open(
        "original-payment"
    )
    assert case.transition("CASE_CLOSED", actor="original-reviewer")
    closed = case.as_dict()
    recovered = MssqlCaseRegister(real_state_store(isolated_sql_dsn, tenant, [])).open(
        "original-payment"
    )
    assert recovered.as_dict() == closed
    assert recovered.transition("INVESTIGATING", actor="late-reviewer") is False


def test_sql_readiness_checks_identity_missing_schema_and_repeatable_migration(
    isolated_sql_dsn,
):
    import pyodbc

    store = real_state_store(isolated_sql_dsn, str(uuid4()), [])
    store.assert_ready()
    store.expected_database = "different-disposable-database"
    with pytest.raises(RuntimeError, match="identity mismatch"):
        store.assert_ready()
    master_dsn = re.sub(
        r"(?i)(^|;)\s*Database\s*=[^;]+", r"\1Database=master", isolated_sql_dsn
    )
    missing = MssqlStateStore(
        lambda: pyodbc.connect(master_dsn, autocommit=False, timeout=3),
        store.tenant_id,
        lambda *error: None,
        expected_database="master",
    )
    with pytest.raises(pyodbc.Error, match="StateRecords"):
        missing.assert_ready()
    migration = (
        Path(__file__).parents[1]
        / "pcf"
        / "migrations"
        / "20261012_operational_state_v1.sql"
    )
    with closing(
        pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)
    ) as connection:
        connection.cursor().execute(migration.read_text(encoding="utf-8"))
    real_state_store(isolated_sql_dsn, store.tenant_id, []).assert_ready()


def test_sql_history_failure_rolls_back_update_and_insert(isolated_sql_dsn):
    import pyodbc

    errors = []
    store = real_state_store(isolated_sql_dsn, str(uuid4()), errors)
    options = dict(
        expected_version=0,
        operation_id="initial",
        correlation_id="6b3430c7-14bf-413e-a1b6-d13a148d2a9a",
    )
    store.save("TRANSACTION_TWIN", "existing", {"evidence": "original"}, **options)
    with closing(
        pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)
    ) as connection:
        connection.cursor().execute(
            "CREATE TRIGGER pcf.RejectTestHistory ON pcf.StateHistory AFTER INSERT AS "
            "BEGIN; THROW 51000, 'Injected test history failure', 1; END;"
        )
        try:
            for record_id, expected_version in [("existing", 1), ("new", 0)]:
                with pytest.raises(pyodbc.Error, match="Injected test history failure"):
                    store.save(
                        "TRANSACTION_TWIN",
                        record_id,
                        {"evidence": "changed"},
                        **{
                            **options,
                            "expected_version": expected_version,
                            "operation_id": record_id,
                        },
                    )
                assert store.load("TRANSACTION_TWIN", "existing") == (
                    1,
                    {"evidence": "original"},
                )
                assert store.load("TRANSACTION_TWIN", "new") is None
                assert (
                    connection.cursor()
                    .execute(
                        "SELECT COUNT(*) FROM pcf.StateHistory WHERE TenantId=?",
                        store.tenant_id,
                    )
                    .fetchone()[0]
                    == 1
                )
        finally:
            connection.cursor().execute("DROP TRIGGER pcf.RejectTestHistory")
    assert errors == [("PCF_STATE_WRITE_FAILED", options["correlation_id"])] * 2


def test_sql_outbox_recreation_preserves_delivery_dedup_and_tenant_scope(
    isolated_sql_dsn, outbox_setup
):
    _, _, _, create = outbox_setup
    tenant = str(uuid4())
    outbox = create(real_state_store(isolated_sql_dsn, tenant, []))
    outbox.assert_durable_ready()
    identity = outbox.enqueue(
        "ledger.entry.detected",
        {"synthetic": True},
        idempotency_key="synthetic-entry",
        correlation_id="synthetic-correlation",
    )
    restored = create(real_state_store(isolated_sql_dsn, tenant, []))
    assert restored.pending()[0]["messageId"] == identity
    assert create(real_state_store(isolated_sql_dsn, str(uuid4()), [])).pending() == []
    restored._client = OutboxTestClient()
    assert restored.flush()["delivered"] == 1
    restarted = create(real_state_store(isolated_sql_dsn, tenant, []))
    assert restarted.stats()["byStatus"] == {"DELIVERED": 1}
    assert (
        restarted.enqueue(
            "ledger.entry.detected",
            {"synthetic": True},
            idempotency_key="synthetic-entry",
            correlation_id="synthetic-correlation",
        )
        is None
    )


def test_sql_outbox_claim_version_and_expired_lease_recovery(
    isolated_sql_dsn, outbox_setup
):
    _, now, _, create = outbox_setup
    tenant = str(uuid4())
    store = real_state_store(isolated_sql_dsn, tenant, [])
    outbox = create(store)
    identity = outbox.enqueue(
        "ledger.entry.detected",
        {"synthetic": True},
        idempotency_key="synthetic-lease",
        correlation_id="synthetic-correlation",
    )
    version, original = store.load("LEDGER_OUTBOX", identity)
    claimed = deepcopy(original)
    claimed.update(status="IN_FLIGHT", attempts=1, leaseUntil=now[0] + 60)
    outbox._save(claimed, version)
    stale = create(real_state_store(isolated_sql_dsn, tenant, []))
    with pytest.raises(StateConflict):
        stale._save(original, version)
    stale._client = OutboxTestClient()
    assert stale.flush()["delivered"] == 0
    now[0] += 61
    assert stale.flush()["delivered"] == 1
    assert stale._client.messages[0][1].metadata["message_id"] == identity


def test_sql_history_integrity_and_tenant_case_boundaries(isolated_sql_dsn):
    import pyodbc

    tenant = "Tenant-" + uuid4().hex
    errors = []
    store = real_state_store(isolated_sql_dsn, tenant, errors)
    other = real_state_store(isolated_sql_dsn, tenant.lower(), [])
    payload = {"evidence": "original", "exact": "1.000000000000000001"}
    options = dict(
        expected_version=0,
        operation_id="replay",
        correlation_id="6b3430c7-14bf-413e-a1b6-d13a148d2a9a",
    )
    store.save("TRANSACTION_TWIN", "same-id", payload, **options)
    other.save("TRANSACTION_TWIN", "same-id", {"evidence": "other-tenant"}, **options)
    assert store.save("TRANSACTION_TWIN", "same-id", payload, **options) == 1
    with pytest.raises(StateConflict, match="Operation ID"):
        store.save("TRANSACTION_TWIN", "same-id", {"evidence": "altered"}, **options)
    with closing(
        pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)
    ) as connection:
        original_hash = (
            connection.cursor()
            .execute(
                "SELECT PayloadHash FROM pcf.StateHistory WHERE TenantId=?", tenant
            )
            .fetchone()[0]
        )
        connection.cursor().execute(
            "UPDATE pcf.StateHistory SET PayloadHash=? WHERE TenantId=?",
            "0" * 64,
            tenant,
        )
        try:
            with pytest.raises(RuntimeError, match="integrity mismatch"):
                store.load("TRANSACTION_TWIN", "same-id")
            with pytest.raises(RuntimeError, match="integrity mismatch"):
                store.records("TRANSACTION_TWIN")
            assert other.load("TRANSACTION_TWIN", "same-id") == (
                1,
                {"evidence": "other-tenant"},
            )
        finally:
            connection.cursor().execute(
                "UPDATE pcf.StateHistory SET PayloadHash=? WHERE TenantId=?",
                original_hash,
                tenant,
            )
        assert (
            connection.cursor()
            .execute("SELECT COUNT(*) FROM pcf.StateHistory WHERE TenantId=?", tenant)
            .fetchone()[0]
            == 1
        )
    assert store.load("TRANSACTION_TWIN", "same-id") == (1, payload)
    assert [error[0] for error in errors] == [
        "PCF_STATE_WRITE_FAILED",
        "PCF_STATE_READ_FAILED",
        "PCF_STATE_READ_FAILED",
    ]


def test_sql_http_twin_rejects_stale_collection_and_persists_versioned_change(
    isolated_sql_dsn, monkeypatch
):
    from fastapi.testclient import TestClient
    from pcf import app, state_mssql
    from pcf.state_mssql import OperationalState
    from pcf.twin import TransactionTwin

    tenant = str(uuid4())
    errors = []
    state = OperationalState()
    state._store = real_state_store(isolated_sql_dsn, tenant, errors)
    monkeypatch.setattr(state_mssql, "STATE", state)
    route_errors = []
    monkeypatch.setattr(
        app.ledger_api.OUTBOX,
        "report_infrastructure_error",
        lambda *error: route_errors.append(error),
    )
    winner = TransactionTwin("original-payment", observed_state="DELIVERY_FINAL")

    def collect(payment_key):
        state.save_twin(winner, "winner-correlation", expected_version=0)
        return {"kore_id": payment_key}, {}

    monkeypatch.setattr(app.source_factory, "collect", collect)
    with closing(TestClient(app.app)) as client:
        stale = client.get("/payments/original-payment/twin")
        assert stale.status_code == 503
        assert stale.json() == {"detail": "Operational twin persistence unavailable"}
        assert state.store().load("TRANSACTION_TWIN", winner.payment_key) == (
            1,
            winner.as_dict(),
        )
        monkeypatch.setattr(
            app.source_factory, "collect", lambda key: ({"kore_id": key}, {})
        )
        changed = client.get("/payments/original-payment/twin")
        assert changed.status_code == 200
        assert changed.json() != winner.as_dict()
    restarted = real_state_store(isolated_sql_dsn, tenant, [])
    assert restarted.load("TRANSACTION_TWIN", winner.payment_key) == (2, changed.json())
    assert errors == [("PCF_TWIN_SNAPSHOT_CONFLICT", route_errors[0][1])]
    assert route_errors == [("PCF_TWIN_PERSISTENCE_UNAVAILABLE", route_errors[0][1])]


def test_sql_dedicated_writer_uses_append_only_history_permissions(isolated_sql_dsn):
    import pyodbc

    principal = "pcf_disposable_state_writer"
    tenant = str(uuid4())
    errors = []

    class WriterConnection:
        def __init__(self):
            self.connection = pyodbc.connect(
                isolated_sql_dsn, autocommit=False, timeout=3
            )
            self.connection.cursor().execute(
                "EXECUTE AS USER=N'pcf_disposable_state_writer'"
            )

        def __getattr__(self, name):
            return getattr(self.connection, name)

        def close(self):
            try:
                self.connection.rollback()
                self.connection.cursor().execute("REVERT")
            finally:
                self.connection.close()

    with closing(pyodbc.connect(isolated_sql_dsn, autocommit=True, timeout=3)) as admin:
        admin.cursor().execute(
            "CREATE USER [pcf_disposable_state_writer] WITHOUT LOGIN; "
            "GRANT SELECT,INSERT,UPDATE ON OBJECT::pcf.StateRecords TO [pcf_disposable_state_writer]; "
            "GRANT SELECT,INSERT ON OBJECT::pcf.StateHistory TO [pcf_disposable_state_writer];"
        )
        try:
            store = MssqlStateStore(
                WriterConnection,
                tenant,
                lambda *error: errors.append(error),
                expected_database=_sql_test_database(isolated_sql_dsn),
            )
            store.assert_ready()
            assert (
                store.save(
                    "CASE_STATE",
                    "permission-test",
                    {"paymentKey": "permission-test", "state": "OPEN"},
                    expected_version=0,
                    operation_id="create",
                    correlation_id="permission-test",
                )
                == 1
            )
            assert (
                store.save(
                    "CASE_STATE",
                    "permission-test",
                    {"paymentKey": "permission-test", "state": "CLOSED"},
                    expected_version=1,
                    operation_id="close",
                    correlation_id="permission-test",
                )
                == 2
            )
            assert store.load("CASE_STATE", "permission-test")[1]["state"] == "CLOSED"
            assert len(store.records("CASE_STATE")) == 1
            for statement in (
                "UPDATE pcf.StateHistory SET Payload=Payload WHERE TenantId=?",
                "DELETE FROM pcf.StateHistory WHERE TenantId=?",
                "DELETE FROM pcf.StateRecords WHERE TenantId=?",
            ):
                with closing(WriterConnection()) as writer:
                    with pytest.raises(pyodbc.Error):
                        writer.cursor().execute(statement, tenant)
                    writer.rollback()
            versions = (
                admin.cursor()
                .execute(
                    "SELECT Version FROM pcf.StateHistory WHERE TenantId=? ORDER BY Version",
                    tenant,
                )
                .fetchall()
            )
            assert [row[0] for row in versions] == [1, 2]
            assert errors == []
        finally:
            admin.cursor().execute("DROP USER [pcf_disposable_state_writer]")
