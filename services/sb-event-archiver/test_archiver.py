import importlib.util
import sys
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, Mock

import pytest


@pytest.fixture
def archiver(monkeypatch):
    servicebus = ModuleType("azure.servicebus")
    for name in ("AutoLockRenewer", "ServiceBusClient", "ServiceBusMessage"):
        setattr(servicebus, name, Mock())
    amqp = ModuleType("azure.servicebus.amqp")
    amqp.AmqpMessageBodyType = SimpleNamespace(DATA="data")
    servicebus.ServiceBusReceiveMode = SimpleNamespace(PEEK_LOCK="peek-lock")
    servicebus.ServiceBusSubQueue = SimpleNamespace(DEAD_LETTER="dlq")
    identity = ModuleType("azure.identity")
    identity.DefaultAzureCredential = Mock()
    identity.DefaultAzureCredential.return_value.get_token.return_value.token = (
        "offline-test-token"
    )
    identity.ManagedIdentityCredential = Mock()
    monkeypatch.setitem(sys.modules, "azure", ModuleType("azure"))
    monkeypatch.setitem(sys.modules, "azure.servicebus", servicebus)
    monkeypatch.setitem(sys.modules, "azure.servicebus.amqp", amqp)
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    pyodbc = ModuleType("pyodbc")
    pyodbc.connect = Mock()
    monkeypatch.setitem(sys.modules, "pyodbc", pyodbc)
    monkeypatch.setenv("SQL_SERVER", "tcp:sql.example.test,1433")
    monkeypatch.setenv("SQL_DATABASE", "archive")
    monkeypatch.setenv("ARCHIVE_TENANT_ID", "c44685be-fd01-4433-a3b6-c46d3e11b82c")
    monkeypatch.setenv("SERVICE_BUS_NAMESPACE_FQDN", "example.servicebus.windows.net")
    monkeypatch.delenv("SQL_PASSWORD", raising=False)
    monkeypatch.delenv("SQL_USER", raising=False)
    monkeypatch.delenv("SQL_AUTHENTICATION", raising=False)
    spec = importlib.util.spec_from_file_location(
        "lane9_archiver", Path(__file__).with_name("archiver.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def message(**changes):
    values = dict(
        body_type="data",
        body=[b"\x00\xff", b"{}"],
        sequence_number=42,
        enqueued_time_utc=datetime(2026, 10, 11, 12, 34, 56, 123456, timezone.utc),
        message_id="event-1",
        subject=None,
        correlation_id="corr-1",
        content_type="application/json",
        application_properties={b"same-key": b"opaque", "same-key": "different"},
    )
    return SimpleNamespace(**(values | changes))


def database(archiver):
    connection = Mock()
    cursor = connection.cursor.return_value
    cursor.fetchone.side_effect = [("DISABLED",)]
    archiver.pyodbc.connect.return_value = connection
    return connection, cursor


def stored_row(archiver, row, sequence=42):
    return (sequence,) + tuple(row[5:13])


def test_exact_body_timestamp_and_typed_properties(archiver):
    row = archiver._rows([message()], "topic", "subscription")[0]
    assert row[6] == "2026-10-11T12:34:56.123456+00:00"
    assert row[8] == '{"type":"str","value":"corr-1"}'
    assert row[11] == b"\x00\xff{}"
    assert '"type":"bytes"' in row[10]
    assert '"type":"str"' in row[10]


def test_commit_precedes_complete(archiver):
    connection, cursor = database(archiver)
    cursor.fetchall.side_effect = [[], [(42,)]]
    receiver = Mock()
    timeline = Mock()
    timeline.attach_mock(connection.commit, "commit")
    timeline.attach_mock(receiver.complete_message, "complete")
    assert archiver._process_batch(receiver, [message()], "topic", "sub", Mock()) == 1
    assert [call[0] for call in timeline.mock_calls] == ["commit", "complete"]
    inserts = [
        call
        for call in cursor.execute.call_args_list
        if "INSERT INTO railsync.sb_event_archive" in call.args[0]
    ]
    assert inserts, "batch insert not executed"
    assert "OUTPUT inserted.sequence_number" in inserts[0].args[0]
    assert "NOT EXISTS" in inserts[0].args[0]
    assert "2026-10-11T12:34:56.123456+00:00" in inserts[0].args[1:]
    receiver.abandon_message.assert_not_called()


def test_exact_duplicate_commits_without_insert(archiver):
    row = archiver._rows([message()], "topic", "sub")[0]
    connection, cursor = database(archiver)
    cursor.fetchall.side_effect = [[stored_row(archiver, row)]]
    archiver._archive_batch([message()], "topic", "sub")
    connection.commit.assert_called_once()
    inserts = [
        call
        for call in cursor.execute.call_args_list
        if "INSERT INTO railsync.sb_event_archive" in call.args[0]
    ]
    assert not inserts, "exact duplicate must not re-insert"


def test_identical_key_twice_in_batch_collapses(archiver):
    connection, cursor = database(archiver)
    cursor.fetchall.side_effect = [[], [(42,)]]
    assert (
        archiver._process_batch(Mock(), [message(), message()], "topic", "sub", Mock())
        == 2
    )


def test_same_batch_key_with_different_evidence_conflicts(archiver):
    other = message()
    other.body = [b"different-body"]
    connection, cursor = database(archiver)
    cursor.fetchall.side_effect = [[]]
    receiver = Mock()
    archiver._report_error = Mock()
    assert (
        archiver._process_batch(receiver, [message(), other], "topic", "sub", Mock())
        == 0
    )
    connection.rollback.assert_called_once()
    receiver.complete_message.assert_not_called()
    assert archiver._report_error.call_args.args[1] == "ARCHIVER_EVIDENCE_CONFLICT"


@pytest.mark.parametrize("index", range(8))
def test_any_conflicting_evidence_is_not_acknowledged(archiver, index):
    evidence = list(archiver._rows([message()], "topic", "sub")[0][5:13])
    evidence[index] = b"other" if index == 6 else "other"
    connection, cursor = database(archiver)
    cursor.fetchall.side_effect = [[(42,) + tuple(evidence)]]
    receiver = Mock()
    archiver._report_error = Mock()
    assert archiver._process_batch(receiver, [message()], "topic", "sub", Mock()) == 0
    receiver.complete_message.assert_not_called()
    receiver.abandon_message.assert_called_once()
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    assert archiver._report_error.call_args.args[1] == "ARCHIVER_EVIDENCE_CONFLICT"


def test_commit_failure_abandons(archiver):
    connection, cursor = database(archiver)
    connection.commit.side_effect = RuntimeError("ambiguous commit")
    receiver = Mock()
    archiver._report_error = Mock()
    archiver._process_batch(receiver, [message()], "topic", "sub", Mock())
    receiver.complete_message.assert_not_called()
    receiver.abandon_message.assert_called_once()
    connection.rollback.assert_called_once()


def test_complete_failure_does_not_abandon_already_completed(archiver):
    archiver._archive_batch = Mock()
    archiver._report_error = Mock()
    receiver = Mock()
    first, second = message(), message(sequence_number=43)
    receiver.complete_message.side_effect = [None, RuntimeError("lock lost")]
    assert (
        archiver._process_batch(receiver, [first, second], "topic", "sub", Mock()) == 1
    )
    receiver.abandon_message.assert_called_once_with(second)


def test_abandon_failure_is_visible(archiver):
    archiver._archive_batch = Mock(side_effect=RuntimeError("offline"))
    archiver._report_error = Mock()
    receiver = Mock()
    receiver.abandon_message.side_effect = RuntimeError("lock expired")
    archiver._process_batch(receiver, [message()], "topic", "sub", Mock())
    assert [call.args[1] for call in archiver._report_error.call_args_list] == [
        "ARCHIVER_ABANDON_FAILED",
        "ARCHIVER_WRITE_FAILED",
    ]


def test_tenant_namespace_and_dlq_are_part_of_key(archiver, monkeypatch):
    original = archiver._rows([message()], "topic", "sub")[0]
    monkeypatch.setenv("ARCHIVE_TENANT_ID", "00000000-0000-0000-0000-000000000001")
    monkeypatch.setenv("SERVICE_BUS_NAMESPACE_FQDN", "other.servicebus.windows.net")
    changed = archiver._rows([message()], "topic", "sub|DLQ")[0]
    assert original[:4] != changed[:4]
    assert "tenant_id = ? AND namespace_fqdn = ?" in archiver.SELECT_SQL
    assert (
        "UPDLOCK"
        not in archiver.SELECT_SQL + archiver.PROBE_SQL + archiver.BATCH_INSERT_HEAD
    )


@pytest.mark.parametrize(
    "properties",
    [
        {"tenantId": "00000000-0000-0000-0000-000000000001"},
        {b"tenant_id": b"not-a-tenant"},
        {
            "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
            b"tenantId": b"00000000-0000-0000-0000-000000000001",
        },
    ],
)
def test_cross_tenant_or_conflicting_tenant_tags_rejected(archiver, properties):
    with pytest.raises(ValueError):
        archiver._archive_batch(
            [message(application_properties=properties)], "topic", "sub"
        )
    archiver.pyodbc.connect.assert_not_called()


@pytest.mark.parametrize(
    "properties", [{b"tenantId": None}, {"tenantId": None}, {b"tenant_id": b""}, {}]
)
def test_absent_or_null_tenant_tag_is_not_a_claim(archiver, properties):
    rows = archiver._rows([message(application_properties=properties)], "topic", "sub")
    assert len(rows) == 1


def test_matching_tenant_tag_is_archived_exactly(archiver):
    properties = {b"tenantId": b"C44685BE-FD01-4433-A3B6-C46D3E11B82C"}
    row = archiver._rows([message(application_properties=properties)], "topic", "sub")[
        0
    ]
    assert row[10] == archiver._json(archiver._typed(properties))


@pytest.mark.parametrize(
    "changes",
    [
        {"body_type": "value"},
        {"sequence_number": None},
        {"sequence_number": True},
        {"enqueued_time_utc": datetime(2026, 10, 11)},
    ],
)
def test_invalid_evidence_fails_before_connection(archiver, changes):
    with pytest.raises(ValueError):
        archiver._archive_batch([message(**changes)], "topic", "sub")
    archiver.pyodbc.connect.assert_not_called()


def test_sql_configuration_is_encrypted_and_escaped(archiver, monkeypatch):
    monkeypatch.setenv("SQL_AUTHENTICATION", "SqlPassword")
    monkeypatch.setenv("SQL_USER", "test-user")
    monkeypatch.setenv("SQL_PASSWORD", "a};Encrypt=no;{")
    dsn = archiver._sql_dsn()
    assert "Driver={ODBC Driver 18 for SQL Server}" in dsn
    assert "Encrypt={yes};TrustServerCertificate={no}" in dsn
    assert "PWD={a}};Encrypt=no;{}" in dsn


def test_workload_identity_token_binding(archiver):
    import struct

    archiver._connect_sql()
    archiver.sql_credential.get_token.assert_called_once_with(
        "https://database.windows.net/.default"
    )
    call = archiver.pyodbc.connect.call_args
    assert "Authentication=" not in call.args[0]
    assert "UID=" not in call.args[0] and "PWD=" not in call.args[0]
    assert call.kwargs["autocommit"] is False
    assert call.kwargs["timeout"] == archiver.SQL_CONNECT_TIMEOUT
    packed = call.kwargs["attrs_before"][1256]
    assert struct.unpack("<I", packed[:4])[0] == len(packed[4:])
    assert packed[4:].decode("utf-16-le") == "offline-test-token"


def test_token_failure_never_connects_or_acknowledges(archiver):
    archiver.sql_credential.get_token.side_effect = RuntimeError("identity unavailable")
    archiver._report_error = Mock()
    receiver = Mock()
    archiver._process_batch(receiver, [message()], "topic", "sub", Mock())
    archiver.pyodbc.connect.assert_not_called()
    receiver.complete_message.assert_not_called()
    receiver.abandon_message.assert_called_once()


def test_postgres_environment_is_not_a_fallback(archiver, monkeypatch):
    monkeypatch.delenv("SQL_SERVER")
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://unused")
    with pytest.raises(RuntimeError, match="SQL_SERVER"):
        archiver._sql_dsn()


@pytest.mark.parametrize(
    "target", ["topic", ":sub", "topic:", "topic:sub|typo", "topic:sub:other"]
)
def test_bad_target_rejected(archiver, target):
    with pytest.raises(ValueError):
        archiver._target(target)


def test_receiver_is_peek_locked_without_prefetch(archiver):
    client = MagicMock()
    client.__enter__.return_value = client
    receiver = client.get_subscription_receiver.return_value.__enter__.return_value
    receiver.receive_messages.side_effect = KeyboardInterrupt
    archiver._sb_client = Mock(return_value=client)
    archiver.AutoLockRenewer = MagicMock()
    with pytest.raises(KeyboardInterrupt):
        archiver._consume("topic:sub|DLQ")
    options = client.get_subscription_receiver.call_args.kwargs
    assert options["receive_mode"] == "peek-lock"
    assert options["prefetch_count"] == 0
    assert options["sub_queue"] == "dlq"
    assert (
        options["auto_lock_renewer"]
        is archiver.AutoLockRenewer.return_value.__enter__.return_value
    )
    archiver.AutoLockRenewer.assert_called_once_with(max_lock_renewal_duration=300)
    receiver.receive_messages.assert_called_once_with(
        max_message_count=archiver.WRITE_CHUNK, max_wait_time=10
    )


@pytest.mark.parametrize("target", ["", ":name", "queue|typo", "bad:queue"])
def test_bad_queue_target_rejected(archiver, target):
    with pytest.raises(ValueError):
        archiver._queue_target(target)


def test_queue_receiver_is_peek_locked_without_prefetch(archiver):
    client = MagicMock()
    client.__enter__.return_value = client
    receiver = client.get_queue_receiver.return_value.__enter__.return_value
    receiver.receive_messages.side_effect = KeyboardInterrupt
    archiver._sb_client = Mock(return_value=client)
    archiver.AutoLockRenewer = MagicMock()
    with pytest.raises(KeyboardInterrupt):
        archiver._consume_queue("operations|DLQ")
    options = client.get_queue_receiver.call_args.kwargs
    assert options["queue_name"] == "operations"
    assert options["receive_mode"] == "peek-lock"
    assert options["prefetch_count"] == 0
    assert options["sub_queue"] == "dlq"
    assert (
        options["auto_lock_renewer"]
        is archiver.AutoLockRenewer.return_value.__enter__.return_value
    )
    receiver.receive_messages.assert_called_once_with(
        max_message_count=archiver.WRITE_CHUNK, max_wait_time=10
    )


@pytest.mark.parametrize("target", ["", ":name", "queue|typo", "bad:queue"])
def test_bad_queue_target_rejected(archiver, target):
    with pytest.raises(ValueError):
        archiver._queue_target(target)


def test_queue_receiver_is_peek_locked_without_prefetch(archiver):
    client = MagicMock()
    client.__enter__.return_value = client
    receiver = client.get_queue_receiver.return_value.__enter__.return_value
    receiver.receive_messages.side_effect = KeyboardInterrupt
    archiver._sb_client = Mock(return_value=client)
    archiver.AutoLockRenewer = MagicMock()
    with pytest.raises(KeyboardInterrupt):
        archiver._consume_queue("operations|DLQ")
    options = client.get_queue_receiver.call_args.kwargs
    assert options["queue_name"] == "operations"
    assert options["receive_mode"] == "peek-lock"
    assert options["prefetch_count"] == 0
    assert options["sub_queue"] == "dlq"
    assert (
        options["auto_lock_renewer"]
        is archiver.AutoLockRenewer.return_value.__enter__.return_value
    )
    receiver.receive_messages.assert_called_once_with(
        max_message_count=archiver.WRITE_CHUNK, max_wait_time=10
    )


def test_later_batch_conflict_rolls_back_without_any_ack(archiver):
    first, second = message(), message(sequence_number=43)
    connection, cursor = database(archiver)
    evidence = list(archiver._rows([second], "topic", "sub")[0][5:13])
    evidence[-1] = "conflicting-hash"
    cursor.fetchall.side_effect = [[(43,) + tuple(evidence)]]
    receiver = Mock()
    archiver._report_error = Mock()
    assert (
        archiver._process_batch(receiver, [first, second], "topic", "sub", Mock()) == 0
    )
    connection.rollback.assert_called_once()
    connection.commit.assert_not_called()
    receiver.complete_message.assert_not_called()
    assert receiver.abandon_message.call_count == 2


def test_diagnostic_failures_do_not_republish_recursively(archiver, caplog):
    sb = Mock()
    archiver._report_error(
        sb,
        "ARCHIVER_WRITE_FAILED",
        message(application_properties={b"archiverDiagnostic": True}),
    )
    sb.get_topic_sender.assert_not_called()
    assert "ARCHIVER_WRITE_FAILED" in caplog.text
    assert "corr-1" in caplog.text


@pytest.mark.parametrize("durability", [("FORCED",), None, ("UNKNOWN",)])
def test_forced_or_unknown_durability_never_acknowledged(archiver, durability):
    connection, cursor = database(archiver)
    cursor.fetchone.side_effect = [durability]
    receiver = Mock()
    archiver._report_error = Mock()
    assert archiver._process_batch(receiver, [message()], "topic", "sub", Mock()) == 0
    connection.commit.assert_not_called()
    connection.rollback.assert_called_once()
    receiver.complete_message.assert_not_called()
    receiver.abandon_message.assert_called_once()


def test_connection_is_reused_across_batches(archiver):
    connection, cursor = database(archiver)
    cursor.fetchone.side_effect = [("DISABLED",), ("DISABLED",)]
    cursor.fetchall.side_effect = [[], [(42,)], [], [(42,)]]
    archiver._archive_batch([message()], "topic", "sub")
    archiver._archive_batch([message()], "topic", "sub")
    archiver.pyodbc.connect.assert_called_once()
    assert connection.commit.call_count == 2
    connection.close.assert_not_called()


def test_failed_batch_discards_connection_so_next_reconnects(archiver):
    first, cursor = database(archiver)
    cursor.execute.side_effect = archiver.pyodbc.connect.side_effect or RuntimeError(
        "pipe broken"
    )
    with pytest.raises(RuntimeError):
        archiver._archive_batch([message()], "topic", "sub")
    second = Mock()
    archiver.pyodbc.connect.return_value = second
    second_cursor = second.cursor.return_value
    second_cursor.fetchone.side_effect = [("DISABLED",)]
    second_cursor.fetchall.side_effect = [[], [(42,)]]
    archiver._archive_batch([message()], "topic", "sub")
    assert archiver.pyodbc.connect.call_count == 2
    first.close.assert_called_once()


def test_local_python_sources_compile():
    for name in ("archiver.py", "test_archiver.py"):
        path = Path(__file__).with_name(name)
        compile(path.read_text(encoding="utf-8"), str(path), "exec")


def test_deployment_yaml_and_dependency_contract():
    import yaml

    directory = Path(__file__).parent
    deployments = [
        item
        for item in yaml.safe_load_all((directory / "k8s-archiver.yaml").read_text())
        if item
    ]
    assert len(deployments) == 9
    for deployment in deployments:
        container = deployment["spec"]["template"]["spec"]["containers"][0]
        assert container["envFrom"][0]["configMapRef"] == {
            "name": "sb-event-archiver-sql"
        }
        assert not any("PG_CONNECTION" in entry["name"] for entry in container["env"])
    requirements = (directory / "requirements.txt").read_text()
    assert "pyodbc" in requirements and "psycopg" not in requirements
    dockerfile = (directory / "Dockerfile").read_text()
    assert "msodbcsql18" in dockerfile and "USER 10001" in dockerfile
    schema = (directory / "schema.sql").read_text()
    assert "PRIMARY KEY NONCLUSTERED" in schema
    assert "datetimeoffset(7)" in schema and "varbinary(max)" in schema
    assert "ON CONFLICT" not in schema
