"""NCD outbox unit tests and opt-in disposable PostgreSQL integration tests."""

import ast
import copy
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from korenet_infrastructure.persistence import ncd_dashboard_store as store
from korenet_infrastructure.persistence import ncd_event_outbox as outbox

TENANT = "f0e8f449-2a95-4b4d-b32f-00f133a64a24"
RECORD = {
    "ncd_id": "TEST-NCD-1",
    "instrument_kore_id": "TEST-KORE-1",
    "isin": "TEST-ISIN",
    "amount": "1.00",
    "currency": "ZAR",
    "correlationId": "test-correlation",
}


@pytest.fixture(autouse=True)
def configuration(monkeypatch):
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", TENANT)


class RecordingCursor:
    def __init__(self):
        self.calls = []

    def execute(self, statement, parameters):
        self.calls.append((statement, parameters))


def test_staging_preserves_source_and_redacts_event_payload():
    cursor = RecordingCursor()
    record = {**RECORD, "beneficiary_account_number": "TEST-PRIVATE"}
    original = copy.deepcopy(record)
    outbox.stage_change(cursor, "UPDATE", record)
    statement, parameters = cursor.calls[0]
    message_id, tenant, serialized = parameters
    payload = json.loads(serialized)
    assert record == original
    assert "VALUES (?, ?, ?)" in statement
    assert str(uuid.UUID(message_id)) == payload["messageId"]
    assert tenant == payload["tenantId"] == TENANT
    assert payload["correlationId"] == payload["causationId"] == "test-correlation"
    assert payload["eventType"] == "NCD.RegistryChanged"
    assert len(payload["snapshotSha256"]) == 64
    assert "TEST-PRIVATE" not in serialized
    assert "amount" not in payload


@pytest.mark.parametrize("setting", ["true", "false", "TRUE", " true "])
def test_configuration_is_explicit(monkeypatch, setting):
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", setting)
    assert outbox.enabled() is (setting.strip().lower() == "true")


def test_unconfigured_feature_preserves_existing_behavior(monkeypatch):
    monkeypatch.delenv("NCD_EVENT_OUTBOX_ENABLED")
    monkeypatch.delenv("NCD_EVENT_TENANT_ID")
    cursor = RecordingCursor()
    outbox.stage_change(cursor, "UPDATE", {})
    assert cursor.calls == []


@pytest.mark.parametrize("setting", ["yes", "1", "", "garbage"])
def test_invalid_configuration_fails(monkeypatch, setting):
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", setting)
    with pytest.raises(ValueError):
        outbox.enabled()


@pytest.mark.parametrize(
    "record",
    [
        {},
        {**RECORD, "tenant_id": str(uuid.UUID(int=1))},
        {**RECORD, "tenant_id": TENANT, "tenantId": str(uuid.UUID(int=1))},
        {**RECORD, "amount": float("nan")},
    ],
)
def test_invalid_staging_cannot_enqueue(record):
    cursor = RecordingCursor()
    with pytest.raises(ValueError):
        outbox.stage_change(cursor, "UPDATE", record)
    assert cursor.calls == []


def test_bulk_replacement_refuses_before_connect(monkeypatch):
    monkeypatch.setenv("NCD_PERSISTENCE_TEST_MODE", "true")
    monkeypatch.setattr(store, "_connect", lambda: pytest.fail("Unexpected connection"))
    with pytest.raises(RuntimeError, match="Bulk registry replacement"):
        store.save_registry([RECORD])


def test_portal_image_declares_managed_identity_dependency():
    root = Path(__file__).resolve().parents[1]
    requirements = (root / "services/ncd-portal/requirements.txt").read_text()
    assert "azure-identity>=1.17.0,<2" in requirements.splitlines()
    dockerfile = (root / "services/ncd-portal/Dockerfile").read_text()
    assert "COPY services/ncd-portal/requirements.txt" in dockerfile
    assert "COPY korenet_infrastructure/ /app/korenet_infrastructure/" in dockerfile


@pytest.mark.parametrize("persistence_test_mode", ["true", "false"])
def test_portal_cannot_enable_outbox_with_file_registry(
    monkeypatch, persistence_test_mode
):
    monkeypatch.delenv("NCD_SQL_WRITER_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("NCD_PERSISTENCE_TEST_MODE", persistence_test_mode)
    monkeypatch.setenv("NCD_EVENT_OUTBOX_ENABLED", "true")
    path = Path(__file__).resolve().parents[1] / "services/ncd-portal/app.py"
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    function = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_sql_registry_enabled"
    )
    namespace = {"os": os}
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), str(path), "exec"),
        namespace,
    )
    with pytest.raises(RuntimeError, match="authoritative MSSQL"):
        namespace["_sql_registry_enabled"]()


@pytest.mark.parametrize("limit", [0, 101, True, 1.5, "20"])
def test_relay_batch_is_bounded(limit):
    with pytest.raises(ValueError):
        outbox.relay_batch(None, None, None, limit=limit)


def test_relay_schedule_is_suspended_pinned_bounded_and_non_privileged():
    result = outbox.render_relay_job(
        image="korenetsacr.azurecr.io/korenet/ncd-portal@sha256:" + "a" * 64,
        namespace="default",
        service_account="test-ncd",
        database_secret="test-db",
        database_secret_key="connection",
        database="ncd_outbox_test",
        tenant=TENANT,
        servicebus_namespace="test-namespace.servicebus.windows.net",
    )
    assert result["spec"]["suspend"] is True
    assert result["spec"]["concurrencyPolicy"] == "Forbid"
    job = result["spec"]["jobTemplate"]["spec"]
    assert job["activeDeadlineSeconds"] < outbox.LEASE_SECONDS
    pod = job["template"]["spec"]
    assert pod["securityContext"]["runAsNonRoot"] is True
    container = pod["containers"][0]
    assert container["securityContext"]["readOnlyRootFilesystem"] is True
    assert container["securityContext"]["capabilities"]["drop"] == ["ALL"]
    assert "envFrom" not in container
    assert container["env"][-1]["valueFrom"]["secretKeyRef"] == {
        "name": "test-db",
        "key": "connection",
    }
    assert json.loads(json.dumps(result)) == result


@pytest.mark.parametrize(
    "field, value",
    [
        ("image", "korenetsacr.azurecr.io/korenet/ncd-portal:latest"),
        ("namespace", "wrong/namespace"),
        ("service_account", ""),
        ("database_secret_key", "a\nb"),
        ("tenant", "not-a-tenant"),
        ("servicebus_namespace", "https://example.invalid/"),
    ],
)
def test_relay_schedule_rejects_unsafe_configuration(field, value):
    settings = dict(
        image="korenetsacr.azurecr.io/korenet/ncd-portal@sha256:" + "a" * 64,
        namespace="default",
        service_account="test-ncd",
        database_secret="test-db",
        database_secret_key="connection",
        database="ncd_outbox_test",
        tenant=TENANT,
        servicebus_namespace="test-namespace.servicebus.windows.net",
    )
    settings[field] = value
    with pytest.raises(ValueError):
        outbox.render_relay_job(**settings)


@pytest.fixture
def broker_sdk(monkeypatch):
    observed = {"created": [], "closed": [], "messages": [], "reject": False}

    class Resource:
        def __init__(self, name):
            self.name = name
            observed["created"].append(name)

        def __enter__(self):
            return self

        def __exit__(self, *_):
            observed["closed"].append(self.name)

    class Sender(Resource):
        def send_messages(self, message, *, timeout):
            observed["messages"].append(message)
            assert timeout == 10
            if observed["reject"]:
                raise TimeoutError("TEST-ONLY broker rejection")

    class Client(Resource):
        def __init__(self, namespace, credential, *, retry_total):
            assert namespace == "test-ncd.servicebus.windows.net"
            assert credential.name == "credential"
            assert retry_total == 2
            super().__init__("client")

        def get_topic_sender(self, *, topic_name, socket_timeout):
            observed["topic"] = topic_name
            assert socket_timeout == 5
            return Sender("sender")

    def message(body, **metadata):
        return {"body": json.loads(body), **metadata}

    monkeypatch.setitem(
        sys.modules,
        "azure.identity",
        SimpleNamespace(
            DefaultAzureCredential=lambda: Resource("credential"),
        ),
    )
    monkeypatch.setitem(
        sys.modules,
        "azure.servicebus",
        SimpleNamespace(
            ServiceBusClient=Client,
            ServiceBusMessage=message,
        ),
    )
    monkeypatch.setenv(
        "NCD_EVENT_SERVICEBUS_NAMESPACE", "test-ncd.servicebus.windows.net"
    )
    return observed


@pytest.mark.parametrize("reject", [False, True])
def test_sdk_send_requires_broker_acknowledgment_and_closes_resources(
    broker_sdk, reject
):
    cursor = RecordingCursor()
    outbox.stage_change(cursor, "UPDATE", RECORD)
    payload = json.loads(cursor.calls[0][1][2])
    broker_sdk["reject"] = reject
    if reject:
        with pytest.raises(TimeoutError):
            outbox._send(outbox.TOPIC, payload)
    else:
        assert outbox._send(outbox.TOPIC, payload) is True
    message = broker_sdk["messages"][0]
    assert message["body"] == payload
    assert message["message_id"] == payload["messageId"]
    assert message["correlation_id"] == payload["correlationId"]
    assert message["subject"] == payload["eventType"]
    assert broker_sdk["topic"] == outbox.TOPIC
    assert broker_sdk["closed"] == ["sender", "client", "credential"]


@pytest.mark.parametrize(
    "namespace",
    [
        "https://test-ncd.servicebus.windows.net",
        "test ncd.servicebus.windows.net",
        "test-ncd.servicebus.windows.net/",
        "test-ncd.example.invalid",
        "",
    ],
)
def test_sdk_rejects_invalid_namespace_before_credentials(
    monkeypatch, broker_sdk, namespace
):
    monkeypatch.setenv("NCD_EVENT_SERVICEBUS_NAMESPACE", namespace)
    with pytest.raises(ValueError):
        outbox._send(outbox.TOPIC, {})
    assert broker_sdk["created"] == []


@pytest.mark.parametrize(
    "field, value",
    [
        ("messageId", ""),
        ("messageId", "x" * 129),
        ("correlationId", {}),
        ("correlationId", " "),
        ("eventType", None),
        ("extra", float("nan")),
    ],
)
def test_sdk_rejects_malformed_envelope_before_credentials(broker_sdk, field, value):
    payload = {
        "messageId": "test-message",
        "correlationId": "test-correlation",
        "eventType": "NCD.RegistryChanged",
    }
    payload[field] = value
    with pytest.raises(ValueError):
        outbox._send(outbox.TOPIC, payload)
    assert broker_sdk["created"] == []


def test_sdk_restricts_topics_and_preserves_error_causation(broker_sdk):
    event = {
        "causationId": "test-message",
        "correlationId": "test-correlation",
        "eventType": "NCD.OutboxDeliveryFailed",
    }
    with pytest.raises(ValueError, match="Unsupported"):
        outbox._send("unapproved-topic", event)
    assert broker_sdk["created"] == []
    assert outbox._send("korenet-infrastructure-errors", event) is True
    assert broker_sdk["messages"][0]["message_id"] == "test-message"


@pytest.fixture
def database(monkeypatch):
    dsn = os.environ.get("NCD_OUTBOX_TEST_DSN")
    if not dsn:
        pytest.skip("Set NCD_OUTBOX_TEST_DSN to an isolated local SQL Server instance")
    import pyodbc

    assert "127.0.0.1" in dsn or "localhost" in dsn.lower()
    assert "ncd_outbox_test" in dsn
    admin = pyodbc.connect(dsn, autocommit=True, timeout=30)
    admin.timeout = 60
    monkeypatch.delenv("NCD_SQL_WRITER_CONNECTION_STRING", raising=False)
    monkeypatch.setenv("NCD_PERSISTENCE_TEST_MODE", "true")

    # Bounded login/query timeouts make a lock wait fail loudly instead of hanging CI.
    def connect():
        connection = pyodbc.connect(dsn, timeout=30)
        connection.timeout = 60
        return connection

    monkeypatch.setattr(store, "_connect", connect)
    monkeypatch.setattr(store, "_SCHEMA_READY", False)
    connection = connect()
    try:
        cursor = connection.cursor()
        store.ensure_schema(cursor)
        connection.commit()
    finally:
        connection.close()
    outbox.provision(connect)

    def query(statement, parameters=None):
        connection = connect()
        try:
            cursor = connection.cursor()
            cursor.execute(statement, parameters or ())
            rows = (
                [tuple(row) for row in cursor.fetchall()] if cursor.description else []
            )
            connection.commit()
            return rows
        finally:
            connection.close()

    try:
        yield connect, query
    finally:
        cursor = admin.cursor()
        for table in (
            "ncd_event_outbox",
            "ncd_event_inbox",
            "ncd_instrument_revisions",
            "ncd_instrument_registry",
            "persistence_schema_migrations",
            "test_projection",
        ):
            cursor.execute(
                f"IF OBJECT_ID(N'dbo.{table}', 'U') IS NOT NULL DROP TABLE dbo.{table}"
            )
        # Under unixODBC connection pooling a "closed" connection keeps its
        # session, so release the DROP locks explicitly before returning it.
        cursor.execute("IF @@TRANCOUNT > 0 COMMIT")
        admin.close()


def update(record):
    return store.update_instrument(
        {**record, "notes": "edited"},
        expected_instrument=record,
        expected_ncd_id=record["ncd_id"],
        expected_kore_id=record["instrument_kore_id"],
        expected_isin=record["isin"],
        revision_id="TEST-REVISION",
    )


def test_sql_mutations_atomically_stage_change_notifications(database):
    _, query = database
    # Each mutation must make its outbox notification visible on commit.
    # Time-based ordering is ambiguous when SQL Server assigns equal timestamps.
    def operations():
        return query(
            "SELECT JSON_VALUE(payload, '$.operation') FROM ncd_event_outbox "
            "ORDER BY JSON_VALUE(payload, '$.operation')"
        )

    assert store.insert_instrument(RECORD, position=0) == 1
    assert operations() == [("INSERT",)]
    assert update(RECORD) == 1
    assert operations() == [("INSERT",), ("UPDATE",)]
    changed = {**RECORD, "notes": "edited"}
    assert (
        store.delete_instrument(
            expected_instrument=changed,
            expected_ncd_id=RECORD["ncd_id"],
            expected_kore_id=RECORD["instrument_kore_id"],
            expected_isin=RECORD["isin"],
        )
        == 1
    )
    assert query("SELECT count(*) FROM ncd_instrument_registry") == [(0,)]
    assert operations() == [("DELETE",), ("INSERT",), ("UPDATE",)]


@pytest.mark.parametrize("operation", ["INSERT", "UPDATE", "DELETE"])
def test_sql_outbox_failure_rolls_back_instrument_and_revision(database, operation):
    _, query = database
    if operation != "INSERT":
        store.insert_instrument(RECORD, position=0)
    query("DROP TABLE ncd_event_outbox")
    import pyodbc

    with pytest.raises(pyodbc.ProgrammingError):
        if operation == "INSERT":
            store.insert_instrument(RECORD, position=0)
        elif operation == "UPDATE":
            update(RECORD)
        else:
            store.delete_instrument(
                expected_instrument=RECORD,
                expected_ncd_id=RECORD["ncd_id"],
                expected_kore_id=RECORD["instrument_kore_id"],
                expected_isin=RECORD["isin"],
            )
    rows = query("SELECT instrument FROM ncd_instrument_registry")
    assert [json.loads(row[0]) for row in rows] == (
        [] if operation == "INSERT" else [RECORD]
    )
    assert query("SELECT count(*) FROM ncd_instrument_revisions") == [(0,)]


def test_sql_concurrent_claims_do_not_share_a_lease(database):
    connect, _ = database
    store.insert_instrument(RECORD, position=0)
    with ThreadPoolExecutor(max_workers=2) as pool:
        claims = list(pool.map(lambda _: outbox._claim(connect, TENANT), range(2)))
    assert sum(claim is not None for claim in claims) == 1


def test_sql_retry_preserves_message_id_and_does_not_repeat_registry_write(database):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    before = query("SELECT instrument, updated_at FROM ncd_instrument_registry")
    seen, alerts = [], []

    def rejected(payload):
        seen.append(payload["messageId"])
        raise TimeoutError("TEST-PRIVATE-ERROR")

    assert outbox.relay_batch(connect, rejected, alerts.append)["pending"] == 1
    assert "TEST-PRIVATE-ERROR" not in json.dumps(alerts)
    query("UPDATE ncd_event_outbox SET available_at = SYSUTCDATETIME()")

    def acknowledged(payload):
        seen.append(payload["messageId"])
        return True

    assert outbox.relay_batch(connect, acknowledged, alerts.append)["dispatched"] == 1
    assert len(seen) == 2 and seen[0] == seen[1]
    assert query("SELECT instrument, updated_at FROM ncd_instrument_registry") == before
    assert query("SELECT status, attempts FROM ncd_event_outbox") == [("DISPATCHED", 2)]
    assert outbox.relay_batch(connect, acknowledged, alerts.append)["dispatched"] == 0


def test_sql_expired_lease_can_retry_but_stale_worker_cannot_ack(database):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    first = outbox._claim(connect, TENANT)
    query(
        "UPDATE ncd_event_outbox SET lease_until = DATEADD(second, -1, SYSUTCDATETIME())"
    )
    second = outbox._claim(connect, TENANT)
    assert first[0] == second[0] and first[3] != second[3]
    with pytest.raises(RuntimeError, match="lease lost"):
        outbox._finish(connect, TENANT, first[0], first[3], first[2])
    outbox._finish(connect, TENANT, second[0], second[3], second[2])


def test_sql_repeated_crash_exhaustion_becomes_visible_dead_letter(database):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    for _ in range(outbox.MAX_ATTEMPTS):
        assert outbox._claim(connect, TENANT) is not None
        query(
            "UPDATE ncd_event_outbox SET lease_until = DATEADD(second, -1, SYSUTCDATETIME())"
        )
    alerts = []
    result = outbox.relay_batch(
        connect, lambda _: pytest.fail("Budget exhausted"), alerts.append
    )
    assert result == {"dispatched": 0, "pending": 0, "dead": 1}
    assert alerts[0]["exceptionType"] == "LeaseExpired"
    assert query("SELECT status FROM ncd_event_outbox") == [("DEAD",)]


def test_sql_tenant_cannot_claim_another_tenants_event(database, monkeypatch):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", str(uuid.UUID(int=2)))
    assert outbox.relay_batch(
        connect, lambda _: pytest.fail("Wrong tenant"), lambda _: None
    ) == {
        "dispatched": 0,
        "pending": 0,
        "dead": 0,
    }
    assert query("SELECT status, attempts FROM ncd_event_outbox") == [("PENDING", 0)]


def test_sql_inbox_deduplicates_and_rejects_changed_content(database):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    payload = json.loads(query("SELECT payload FROM ncd_event_outbox")[0][0])
    calls = []
    handler = lambda cursor, event: calls.append(event["messageId"])
    assert outbox.consume_once(connect, "test-consumer", payload, handler) is True
    assert outbox.consume_once(connect, "test-consumer", payload, handler) is False
    with pytest.raises(ValueError, match="different content"):
        outbox.consume_once(
            connect, "test-consumer", {**payload, "operation": "DELETE"}, handler
        )
    assert calls == [payload["messageId"]]
    assert outbox.consume_once(connect, "different-consumer", payload, handler) is True


def test_sql_inbox_rolls_back_dedup_record_and_handler_writes_together(database):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    payload = json.loads(query("SELECT payload FROM ncd_event_outbox")[0][0])
    query("CREATE TABLE test_projection (message_id UNIQUEIDENTIFIER PRIMARY KEY)")

    def fails_after_write(cursor, event):
        cursor.execute("INSERT INTO test_projection VALUES (?)", (event["messageId"],))
        raise RuntimeError("Test consumer failure")

    with pytest.raises(RuntimeError, match="Test consumer failure"):
        outbox.consume_once(connect, "test-consumer", payload, fails_after_write)
    assert query("SELECT count(*) FROM ncd_event_inbox") == [(0,)]
    assert query("SELECT count(*) FROM test_projection") == [(0,)]
    assert (
        outbox.consume_once(connect, "test-consumer", payload, lambda *_: None) is True
    )


def test_sql_routing_failure_is_visible_without_losing_retry(database, caplog):
    connect, query = database
    store.insert_instrument(RECORD, position=0)

    def unavailable(_):
        raise ConnectionError("TEST-SECRET-MUST-NOT-LEAK")

    with pytest.raises(RuntimeError, match="alert routing failed"):
        outbox.relay_batch(connect, unavailable, unavailable)
    assert query("SELECT status, attempts FROM ncd_event_outbox") == [("PENDING", 1)]
    assert "NCD.OutboxErrorRoutingFailed" in caplog.text
    assert "TEST-SECRET-MUST-NOT-LEAK" not in caplog.text


def test_sql_queue_status_is_read_only_and_tenant_scoped(database, monkeypatch):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    before = query("SELECT payload, status, attempts FROM ncd_event_outbox")
    status = outbox.queue_status(connect)
    assert status["counts"] == {"PENDING": 1, "LEASED": 0, "DISPATCHED": 0, "DEAD": 0}
    assert status["consumerDeliveryVerified"] is False
    assert status["deliveryScope"] == "BROKER_ACKNOWLEDGMENT_ONLY"
    assert query("SELECT payload, status, attempts FROM ncd_event_outbox") == before
    monkeypatch.setenv("NCD_EVENT_TENANT_ID", str(uuid.UUID(int=2)))
    assert outbox.queue_status(connect)["counts"]["PENDING"] == 0


def test_sql_negative_ack_eventually_dead_letters(database):
    connect, query = database
    store.insert_instrument(RECORD, position=0)
    alerts = []
    for attempt in range(outbox.MAX_ATTEMPTS):
        result = outbox.relay_batch(connect, lambda _: False, alerts.append)
        assert result["dead" if attempt == outbox.MAX_ATTEMPTS - 1 else "pending"] == 1
        query("UPDATE ncd_event_outbox SET available_at = SYSUTCDATETIME()")
    assert query("SELECT status, attempts FROM ncd_event_outbox") == [("DEAD", 5)]
    assert len(alerts) == outbox.MAX_ATTEMPTS


def test_invalid_render_does_not_connect_or_publish(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["ncd_event_outbox", "--render-job"])
    monkeypatch.delenv("NCD_OUTBOX_IMAGE", raising=False)
    monkeypatch.setattr(
        store, "_connect", lambda: pytest.fail("Unexpected database call")
    )
    monkeypatch.setattr(
        outbox, "_send", lambda *_: pytest.fail("Unexpected network call")
    )
    assert outbox.main() == 1
    assert capsys.readouterr().out == ""
