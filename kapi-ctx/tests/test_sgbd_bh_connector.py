import base64
import hashlib
import json
import socket
import stat
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from korenet_infrastructure.banking_rails import sgbd_bh_connector as adapter


@pytest.fixture
def boundaries(monkeypatch):
    for field in adapter._FIELDS:
        monkeypatch.delenv(adapter._PREFIX + field, raising=False)
    events = Mock()
    monkeypatch.setattr(adapter, "_publish_event", events)
    connection = Mock()
    network = Mock(return_value=connection)
    monkeypatch.setattr(adapter.socket, "create_connection", network)
    deadline = Mock()
    timer = Mock(return_value=deadline)
    monkeypatch.setattr(adapter.threading, "Timer", timer)
    transport = Mock()
    transport.get_remote_server_key.return_value.asbytes.return_value = (
        b"offline-server-key"
    )
    transport.is_authenticated.return_value = True
    channel = transport.open_session.return_value
    sftp = Mock()
    sftp.stat.return_value.st_mode = stat.S_IFDIR | 0o500

    class AuthenticationException(Exception):
        pass

    paramiko = SimpleNamespace(
        Transport=Mock(return_value=transport),
        AuthenticationException=AuthenticationException,
        SFTPClient=Mock(return_value=sftp),
    )
    monkeypatch.setitem(sys.modules, "paramiko", paramiko)
    return SimpleNamespace(
        events=events,
        connection=connection,
        network=network,
        timer=timer,
        deadline=deadline,
        transport=transport,
        channel=channel,
        sftp=sftp,
        paramiko=paramiko,
    )


@pytest.fixture
def config():
    return {
        adapter._PREFIX + field: value
        for field, value in {
            "ENABLED": "true",
            "CHANNEL": "SFTP",
            "HOST": "private-host-marker",
            "PORT": "2222",
            "USERNAME": "private-user-marker",
            "PASSWORD": "private-password-marker",
            "HOST_KEY_SHA256": hashlib.sha256(b"offline-server-key").hexdigest(),
            "INBOUND_DIR": "/issued/in",
            "OUTBOUND_DIR": "/issued/out",
        }.items()
    }


@pytest.mark.parametrize(
    "settings,status",
    [
        ({}, "CONFIG_DISABLED"),
        ({"ENABLED": "false"}, "CONFIG_DISABLED"),
        ({"ENABLED": "true"}, "CONFIG_MISSING"),
        ({"ENABLED": "maybe"}, "CONFIG_INVALID"),
    ],
)
def test_ineligible_configuration_never_opens_socket(boundaries, settings, status):
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(
        {adapter._PREFIX + key: value for key, value in settings.items()}
    )
    assert connector._connectivity_status == status
    boundaries.network.assert_not_called()
    boundaries.paramiko.Transport.assert_not_called()


@pytest.mark.parametrize(
    "field,value,status",
    [
        ("CHANNEL", "HTTPS", "CHANNEL_UNSUPPORTED"),
        ("CHANNEL", "", "CONFIG_MISSING"),
        ("PORT", "", "CONFIG_MISSING"),
        ("PORT", "22.0", "CONFIG_INVALID"),
        ("PORT", "0", "CONFIG_INVALID"),
        ("PORT", "65536", "CONFIG_INVALID"),
        ("HOST_KEY_SHA256", "garbage", "CONFIG_INVALID"),
        ("HOST_KEY_SHA256", "SHA256:" + "a" * 43, "CONFIG_INVALID"),
        ("HOST", "host\nmarker", "CONFIG_INVALID"),
        ("PORT", 22, "CONFIG_INVALID"),
    ],
)
def test_invalid_settings_fail_before_network(boundaries, config, field, value, status):
    config[adapter._PREFIX + field] = value
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(config)
    assert connector._connectivity_status == status
    boundaries.network.assert_not_called()


@pytest.mark.parametrize("pin_format", ["hex", "base64", "base64-padded"])
def test_pin_precedes_auth_and_only_directory_reads(boundaries, config, pin_format):
    digest = hashlib.sha256(b"offline-server-key").digest()
    if pin_format != "hex":
        pin = base64.b64encode(digest).decode()
        config[adapter._PREFIX + "HOST_KEY_SHA256"] = "SHA256:" + (
            pin.rstrip("=") if pin_format == "base64" else pin
        )
    calls = Mock()
    calls.attach_mock(boundaries.transport, "ssh")
    calls.attach_mock(boundaries.sftp, "sftp")
    connector = adapter.SgbdBhConnector()
    assert connector.connect(config)
    names = [call[0] for call in calls.mock_calls]
    assert names.index("ssh.start_client") < names.index("ssh.get_remote_server_key")
    assert names.index("ssh.get_remote_server_key().asbytes") < names.index(
        "ssh.auth_password"
    )
    assert names.index("ssh.auth_password") < names.index("sftp.stat")
    boundaries.transport.auth_password.assert_called_once_with(
        "private-user-marker", "private-password-marker", fallback=False
    )
    assert boundaries.sftp.stat.call_args_list == [
        (("/issued/in",),),
        (("/issued/out",),),
    ]
    assert set(call[0] for call in boundaries.sftp.mock_calls) == {"stat", "close"}
    boundaries.transport.open_session.assert_called_once_with(timeout=10.0)
    boundaries.channel.settimeout.assert_called_once_with(10.0)
    assert names.index("ssh.open_session().settimeout") < names.index(
        "ssh.open_session().invoke_subsystem"
    )
    boundaries.paramiko.SFTPClient.assert_called_once_with(boundaries.channel)
    boundaries.timer.assert_called_once_with(10.0, boundaries.transport.close)
    boundaries.deadline.start.assert_called_once()
    boundaries.deadline.cancel.assert_called_once()
    boundaries.network.assert_called_once_with(
        ("private-host-marker", 2222), timeout=10.0
    )
    for resource in (
        boundaries.sftp,
        boundaries.channel,
        boundaries.transport,
        boundaries.connection,
    ):
        resource.close.assert_called_once()
    assert connector._connectivity_status == "CHANNEL_AUTH_VERIFIED_READ_ONLY"
    event = boundaries.events.call_args.args[0]
    assert event["financialReadinessAttested"] is False
    assert event["correlationId"] and event["causationId"] and event["timestampUtc"]
    assert not hasattr(connector, "initiate_payment")


def test_key_mismatch_blocks_auth(boundaries, config):
    config[adapter._PREFIX + "HOST_KEY_SHA256"] = "00" * 32
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(config)
    assert connector._connectivity_status == "HOST_KEY_MISMATCH"
    boundaries.transport.auth_password.assert_not_called()
    boundaries.paramiko.SFTPClient.assert_not_called()
    boundaries.transport.close.assert_called_once()
    boundaries.connection.close.assert_called_once()


@pytest.mark.parametrize("raises", [False, True])
def test_auth_refusal(boundaries, config, raises):
    if raises:
        boundaries.transport.auth_password.side_effect = (
            boundaries.paramiko.AuthenticationException("private-exception-marker")
        )
    else:
        boundaries.transport.is_authenticated.return_value = False
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(config)
    assert connector._connectivity_status == "AUTH_FAILED"
    boundaries.paramiko.SFTPClient.assert_not_called()
    boundaries.transport.close.assert_called_once()


@pytest.mark.parametrize(
    "stage", ["socket", "handshake", "sftp", "subsystem", "directory", "close"]
)
def test_failures_cleanup_and_redaction(boundaries, config, caplog, stage):
    failure = socket.timeout("private-exception-marker private-password-marker")
    if stage == "socket":
        boundaries.network.side_effect = failure
    elif stage == "handshake":
        boundaries.transport.start_client.side_effect = failure
    elif stage == "sftp":
        boundaries.paramiko.SFTPClient.side_effect = failure
    elif stage == "subsystem":
        boundaries.channel.invoke_subsystem.side_effect = failure
    elif stage == "directory":
        boundaries.sftp.stat.side_effect = failure
    else:
        boundaries.sftp.close.side_effect = failure
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(config)
    assert connector._connectivity_status == (
        "DIRECTORY_CHECK_FAILED"
        if stage == "directory"
        else "RESOURCE_CLEANUP_FAILED" if stage == "close" else "TRANSPORT_FAILED"
    )
    if stage != "socket":
        boundaries.connection.close.assert_called_once()
        boundaries.transport.close.assert_called_once()
        boundaries.deadline.cancel.assert_called_once()
    if stage in {"directory", "close"}:
        boundaries.sftp.close.assert_called_once()
    if stage in {"sftp", "subsystem", "directory", "close"}:
        boundaries.channel.close.assert_called_once()
    evidence = caplog.text + json.dumps(boundaries.events.call_args_list, default=str)
    for marker in (
        "private-exception-marker",
        "private-password-marker",
        "private-host-marker",
        "private-user-marker",
    ):
        assert marker not in evidence


def test_non_directory_is_not_verified(boundaries, config):
    boundaries.sftp.stat.return_value.st_mode = stat.S_IFREG
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(config)
    assert connector._connectivity_status == "DIRECTORY_CHECK_FAILED"


def test_environment_config_and_event_failure_fail_closed(
    boundaries, config, monkeypatch, caplog
):
    for key, value in config.items():
        monkeypatch.setenv(key, value)
    boundaries.events.side_effect = RuntimeError("private-exception-marker")
    connector = adapter.SgbdBhConnector()
    assert not connector.connect({})
    assert connector._connectivity_status == "EVENT_DELIVERY_UNCONFIRMED"
    assert "private-exception-marker" not in caplog.text


def test_failed_audit_preserves_underlying_authentication_result(boundaries, config):
    boundaries.transport.is_authenticated.return_value = False
    boundaries.events.side_effect = RuntimeError("private-exception-marker")
    connector = adapter.SgbdBhConnector()

    assert not connector.connect(config)

    status = connector.readiness()
    assert status["status"] == "EVENT_DELIVERY_UNCONFIRMED"
    assert status["checkStatus"] == "AUTH_FAILED"
    assert status["auditDelivered"] is False
    assert status["connected"] is False
    assert status["financialReadinessAttested"] is False
    assert status["correlationId"]
    assert status["causationId"]
    assert status["timestampUtc"]
    assert "private-exception-marker" not in json.dumps(status)


@pytest.mark.parametrize("failure_stage", [None, "setup", "send"])
def test_real_publisher_boundary_is_redacted(
    boundaries, monkeypatch, caplog, failure_stage
):
    publisher = Mock()
    factory = Mock(return_value=publisher)
    create = Mock(return_value=object())
    monkeypatch.setitem(
        sys.modules, "benjii_eventbus", SimpleNamespace(ServiceBusEventBus=factory)
    )
    monkeypatch.setitem(
        sys.modules,
        "benjii_runtime_domain",
        SimpleNamespace(EventEnvelope=SimpleNamespace(create=create)),
    )
    monkeypatch.setenv(
        "SERVICE_BUS_NAMESPACE_FQDN", "offline-test.servicebus.windows.net"
    )
    if failure_stage == "setup":
        factory.side_effect = RuntimeError("private-exception-marker")
    elif failure_stage == "send":
        publisher.publish.side_effect = RuntimeError("private-exception-marker")
    boundaries.events.side_effect = original_publish_event
    connector = adapter.SgbdBhConnector()
    assert not connector.connect({adapter._PREFIX + "ENABLED": "true"})
    assert connector._connectivity_status == (
        "EVENT_DELIVERY_UNCONFIRMED" if failure_stage else "CONFIG_MISSING"
    )
    factory.assert_called_once_with("offline-test.servicebus.windows.net")
    if failure_stage == "setup":
        publisher.close.assert_not_called()
    else:
        publisher.close.assert_called_once()
        publisher.publish.assert_called_once_with(create.return_value)
    assert "private-exception-marker" not in caplog.text
    boundaries.network.assert_not_called()


def test_missing_paramiko_is_explicit(boundaries, config, monkeypatch):
    monkeypatch.setitem(sys.modules, "paramiko", None)
    connector = adapter.SgbdBhConnector()
    assert not connector.connect(config)
    assert connector._connectivity_status == "TRANSPORT_DEPENDENCY_MISSING"
    boundaries.network.assert_not_called()


original_publish_event = adapter._publish_event
