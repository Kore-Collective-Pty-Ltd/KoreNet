import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

module_spec = importlib.util.spec_from_file_location(
    "bank_credentials_under_test",
    Path(__file__).resolve().parents[1] / "tools" / "load_bank_credentials.py",
)
loader = importlib.util.module_from_spec(module_spec)
sys.modules[module_spec.name] = loader
module_spec.loader.exec_module(loader)


def test_sgb_descriptor_resolves_real_disabled_adapter(monkeypatch, capsys):
    from korenet_infrastructure.banking_rails import sgbd_bh_connector

    spec = loader.BANKS["sgbd_bh"]
    monkeypatch.setattr(
        loader,
        "ensure_env",
        Mock(return_value=[loader.LoadResult("offline-test", None, True, True)]),
    )
    for field in sgbd_bh_connector._FIELDS:
        monkeypatch.delenv(sgbd_bh_connector._PREFIX + field, raising=False)
    publisher = Mock()
    network = Mock(side_effect=AssertionError("unexpected bank connection"))
    monkeypatch.setattr(sgbd_bh_connector, "_publish_event", publisher)
    monkeypatch.setattr(sgbd_bh_connector.socket, "create_connection", network)

    assert loader._self_test(spec.key, vault="unused-test-vault") == 1

    network.assert_not_called()
    publisher.assert_called_once()
    assert publisher.call_args.args[0]["status"] == "CONFIG_DISABLED"
    assert "status=CONFIG_DISABLED" in capsys.readouterr().out


@pytest.fixture(autouse=True)
def publisher_boundary(monkeypatch):
    publisher = Mock()
    monkeypatch.setattr(loader, "_publish_self_test_event", publisher)
    return publisher


@pytest.fixture
def self_test_mocks(monkeypatch):
    spec = loader.BANKS["sgbd_bh"]
    results = [
        loader.LoadResult(credential.env_var, None, credential.required, True)
        for credential in spec.credentials
    ]
    ensure_env = Mock(return_value=results)
    importer = Mock()
    monkeypatch.setattr(loader, "ensure_env", ensure_env)
    monkeypatch.setattr(loader, "__import__", importer, raising=False)
    monkeypatch.setattr(
        loader, "_get_secret", Mock(side_effect=AssertionError("secret access"))
    )
    return spec, ensure_env, importer


def read_diagnostic(capsys, code, stage, topic="korenet-infrastructure-errors"):
    captured = capsys.readouterr()
    assert "private-exception-marker" not in captured.out + captured.err
    assert "READY" not in captured.out + captured.err
    event = json.loads(captured.err)
    assert event["error"]["code"] == code
    assert event["context"]["stage"] == stage
    assert event["context"]["bank"] == "sgbd_bh"
    assert event["topic"] == topic
    assert event["correlationId"] == event["causationId"]
    assert event["severity"] == "HIGH"
    assert event["timestampUtc"]
    return event


@pytest.mark.parametrize(
    "missing_name",
    [
        "korenet_infrastructure.banking_rails.sgbd_bh_connector",
        "korenet_infrastructure.banking_rails",
    ],
)
def test_missing_connector_is_explicit_and_redacted(
    self_test_mocks, capsys, missing_name
):
    spec, ensure_env, importer = self_test_mocks
    importer.side_effect = ModuleNotFoundError(
        "private-exception-marker", name=missing_name
    )
    assert loader._self_test(spec.key, vault="unused-test-vault") == 2
    ensure_env.assert_called_once_with(spec.key, vault="unused-test-vault")
    importer.assert_called_once_with(
        spec.connector_module, fromlist=[spec.connector_class]
    )
    read_diagnostic(capsys, "CONNECTOR_UNAVAILABLE", "import")


@pytest.mark.parametrize(
    "failure,code",
    [
        (
            ModuleNotFoundError(
                "private-exception-marker", name="transport_dependency"
            ),
            "CONNECTOR_DEPENDENCY_MISSING",
        ),
        (ModuleNotFoundError("private-exception-marker"), "CONNECTOR_IMPORT_FAILED"),
        (RuntimeError("private-exception-marker"), "CONNECTOR_IMPORT_FAILED"),
    ],
)
def test_import_failure_is_not_missing_connector(
    self_test_mocks, capsys, failure, code
):
    spec, _, importer = self_test_mocks
    importer.side_effect = failure
    assert loader._self_test(spec.key) == 2
    read_diagnostic(capsys, code, "import")


def test_missing_class_is_import_failure(self_test_mocks, capsys):
    spec, _, importer = self_test_mocks
    importer.return_value = SimpleNamespace()
    assert loader._self_test(spec.key) == 2
    read_diagnostic(capsys, "CONNECTOR_IMPORT_FAILED", "import")


@pytest.mark.parametrize("connected,expected", [(True, 0), (False, 1)])
def test_valid_connector_path_is_preserved(self_test_mocks, connected, expected):
    spec, _, importer = self_test_mocks
    connector = Mock(_connectivity_status="TEST_ONLY")
    connector.connect.return_value = connected
    factory = Mock(return_value=connector)
    importer.return_value = SimpleNamespace(**{spec.connector_class: factory})
    assert loader._self_test(spec.key) == expected
    factory.assert_called_once_with()
    connector.connect.assert_called_once_with({})


@pytest.mark.parametrize("stage,expected", [("initialize", 2), ("connect", 1)])
def test_client_failures_are_redacted(self_test_mocks, capsys, stage, expected):
    spec, _, importer = self_test_mocks
    connector = Mock()
    factory = Mock(return_value=connector)
    failure = RuntimeError("private-exception-marker")
    if stage == "initialize":
        factory.side_effect = failure
    else:
        connector.connect.side_effect = failure
    importer.return_value = SimpleNamespace(**{spec.connector_class: factory})
    assert loader._self_test(spec.key) == expected
    code = (
        "CONNECTOR_INITIALIZATION_FAILED"
        if stage == "initialize"
        else "CONNECTOR_CONNECT_FAILED"
    )
    read_diagnostic(capsys, code, stage)
    if stage == "initialize":
        connector.connect.assert_not_called()


def test_missing_required_credentials_prevent_import(
    self_test_mocks, capsys, publisher_boundary
):
    spec, ensure_env, importer = self_test_mocks
    ensure_env.return_value[0].present = False
    assert loader._self_test(spec.key) == 1
    importer.assert_not_called()
    event = read_diagnostic(
        capsys, "AUTH_CREDENTIALS_MISSING", "eligibility", "korenet-vault-errors"
    )
    publisher_boundary.assert_called_once_with(event)


def test_missing_optional_credentials_do_not_block(self_test_mocks):
    spec, ensure_env, importer = self_test_mocks
    for result in ensure_env.return_value:
        if not result.required:
            result.present = False
    connector = Mock(_connectivity_status="TEST_ONLY")
    connector.connect.return_value = True
    importer.return_value = SimpleNamespace(
        **{spec.connector_class: Mock(return_value=connector)}
    )
    assert loader._self_test(spec.key) == 0
    connector.connect.assert_called_once_with({})


def test_main_propagates_missing_connector_failure(
    self_test_mocks, capsys, publisher_boundary
):
    spec, ensure_env, importer = self_test_mocks
    importer.side_effect = ModuleNotFoundError(
        "private-exception-marker", name=spec.connector_module
    )
    assert loader.main(["--bank", spec.key, "--self-test"]) == 2
    ensure_env.assert_called_once_with(spec.key, vault=loader.DEFAULT_VAULT)
    event = read_diagnostic(capsys, "CONNECTOR_UNAVAILABLE", "import")
    publisher_boundary.assert_called_once_with(event)


@pytest.mark.parametrize("failure_stage", [None, "setup", "send"])
@pytest.mark.parametrize("missing_credentials", [False, True])
def test_shared_publisher_delivery_preserves_redacted_failure(
    self_test_mocks,
    publisher_boundary,
    monkeypatch,
    capsys,
    failure_stage,
    missing_credentials,
):
    spec, ensure_env, importer = self_test_mocks
    if missing_credentials:
        ensure_env.return_value[0].present = False
    else:
        importer.side_effect = ModuleNotFoundError(
            "private-exception-marker", name=spec.connector_module
        )
    publisher = Mock()
    factory = Mock(return_value=publisher)
    envelope = object()
    create_envelope = Mock(return_value=envelope)
    if failure_stage == "setup":
        factory.side_effect = RuntimeError("private-exception-marker")
    elif failure_stage == "send":
        publisher.publish.side_effect = RuntimeError("private-exception-marker")
    monkeypatch.setitem(
        sys.modules, "benjii_eventbus", SimpleNamespace(ServiceBusEventBus=factory)
    )
    monkeypatch.setitem(
        sys.modules,
        "benjii_runtime_domain",
        SimpleNamespace(EventEnvelope=SimpleNamespace(create=create_envelope)),
    )
    monkeypatch.setenv(
        "SERVICE_BUS_NAMESPACE_FQDN", "offline-test.servicebus.windows.net"
    )
    publisher_boundary.side_effect = original_publish_self_test_event

    assert loader._self_test(spec.key) == (1 if missing_credentials else 2)

    captured = capsys.readouterr()
    assert "private-exception-marker" not in captured.out + captured.err
    assert "delivered" not in captured.out + captured.err
    events = [json.loads(line) for line in captured.err.splitlines()]
    original = events[0]
    assert original["error"]["code"] == (
        "AUTH_CREDENTIALS_MISSING" if missing_credentials else "CONNECTOR_UNAVAILABLE"
    )
    assert original["topic"] == (
        "korenet-vault-errors"
        if missing_credentials
        else "korenet-infrastructure-errors"
    )
    publisher_boundary.assert_called_once_with(original)
    factory.assert_called_once_with("offline-test.servicebus.windows.net")
    create_envelope.assert_called_once_with(
        topic=original["topic"],
        event_type=original["eventType"],
        payload=original,
        correlation_id=original["correlationId"],
        causation_id=original["causationId"],
        source=original["source"],
        severity="HIGH",
    )
    if failure_stage == "setup":
        publisher.publish.assert_not_called()
        publisher.close.assert_not_called()
    else:
        publisher.publish.assert_called_once_with(envelope)
        publisher.close.assert_called_once_with()
    assert len(events) == (2 if failure_stage else 1)
    if failure_stage:
        delivery_failure = events[1]
        assert delivery_failure["error"]["code"] == "SELF_TEST_ERROR_DELIVERY_FAILED"
        assert delivery_failure["correlationId"] == original["correlationId"]
        assert delivery_failure["causationId"] == original["causationId"]
        assert delivery_failure["topic"] == original["topic"]
        assert (
            delivery_failure["context"]["originalErrorCode"]
            == original["error"]["code"]
        )


original_publish_self_test_event = loader._publish_self_test_event
