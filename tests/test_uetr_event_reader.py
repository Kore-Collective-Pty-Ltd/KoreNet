"""uetr-event-reader: decrypts ULL bodies, fails closed, never asserts finality."""

import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "services" / "uetr-event-reader")
)

from fastapi.testclient import TestClient  # noqa: E402
from uetr_event_reader.app import (  # noqa: E402
    TOPIC,
    UetrEventObserver,
    UetrEventReader,
    create_app,
)

from korenet_infrastructure.middleware import event_bus_connector as ebc  # noqa: E402
import uetr_event_reader.app as reader_app  # noqa: E402

TEST_KEY = "unit-test-only-key"
DOTNET_CIPHERTEXT = (
    "c5G/KXn9jifclutqCksD7RUoWWgqsK2UCFz1tyaq7vgrmuF+kuszXXe0WJlvU1w5"
    "lhaZd2wSUDlGokM11HhRViJhnvC/Yl7ASnoqZ649TT4="
)


class FakeConnector:
    def __init__(self, ok=True):
        self.ok = ok
        self.calls = []

    def subscribe(self, topic, subscription, handler):
        self.calls.append((topic, subscription, handler))
        return self.ok

    def get_status(self):
        return {"active_receivers": {f"{t}/{s}": self.ok for t, s, _ in self.calls}}


def test_dotnet_encrypted_body_is_observed_not_final(monkeypatch):
    monkeypatch.setenv("MESSAGING_ENCRYPTION_KEY", TEST_KEY)
    payload = ebc._decode_message_body(DOTNET_CIPHERTEXT)
    obs = UetrEventObserver().record(payload)
    assert obs["uetr"] == "eb6305c9-1f7f-49de-aed0-16487c27b42d"
    assert obs["eventType"] == "ull.uetr.search"
    assert obs["finality"] == "NOT_ASSESSED"
    assert "not evidence of settlement" in obs["disclaimer"]


def test_observer_is_idempotent_on_event_id():
    observer = UetrEventObserver()
    event = {"EventId": "e-1", "EventType": "x", "CorrelationId": "c-1"}
    observer.record(event)
    again = observer.record(event)
    snap = observer.snapshot()
    assert again["duplicate"] is True
    assert snap["received"] == 1 and snap["duplicates"] == 1
    assert observer.last["correlationId"] == "c-1"
    # /status must not expose payment identifiers
    assert "last" not in snap
    assert "c-1" not in str(snap) and "e-1" not in str(snap)


def test_reader_fails_closed_without_key(monkeypatch):
    monkeypatch.delenv("MESSAGING_ENCRYPTION_KEY", raising=False)
    factory_calls = []
    reader = UetrEventReader(
        UetrEventObserver(), lambda: factory_calls.append(1) or FakeConnector()
    )
    assert reader.start() == "MISSING_MESSAGING_ENCRYPTION_KEY"
    assert factory_calls == []
    assert reader.ready() is False


@pytest.mark.parametrize("ok,state", [(True, "RECEIVING"), (False, "SUBSCRIBE_FAILED")])
def test_reader_subscribes_on_dedicated_subscription(monkeypatch, ok, state):
    monkeypatch.setenv("MESSAGING_ENCRYPTION_KEY", TEST_KEY)
    connector = FakeConnector(ok)
    reader = UetrEventReader(
        UetrEventObserver(), lambda: connector, lambda t, s: True
    )
    assert reader.start() == state
    assert connector.calls[0][:2] == (TOPIC, "uetr-event-reader")
    assert reader.ready() is ok


def test_reader_not_ready_when_subscription_unverified(monkeypatch):
    monkeypatch.setenv("MESSAGING_ENCRYPTION_KEY", TEST_KEY)
    connector = FakeConnector(True)
    reader = UetrEventReader(
        UetrEventObserver(), lambda: connector, lambda t, s: False
    )
    assert reader.start() == "SUBSCRIPTION_UNVERIFIED"
    assert connector.calls == []
    assert reader.ready() is False


def test_readyz_is_503_without_key(monkeypatch):
    monkeypatch.delenv("MESSAGING_ENCRYPTION_KEY", raising=False)
    app = create_app(UetrEventReader(UetrEventObserver(), FakeConnector))
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        ready = client.get("/readyz")
        assert ready.status_code == 503
        assert ready.json()["state"] == "MISSING_MESSAGING_ENCRYPTION_KEY"
        assert "not evidence" in client.get("/status").json()["disclaimer"]

class _AuthDenied(Exception):
    pass


class _AuthDeniedAdmin:
    @classmethod
    def from_connection_string(cls, _conn):
        return cls()

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def get_subscription(self, _topic, _subscription):
        raise _AuthDenied("Unauthorized: Manage claim required")


def _stub_azure(monkeypatch):
    import types

    exc_mod = types.ModuleType("azure.core.exceptions")
    exc_mod.ClientAuthenticationError = _AuthDenied
    mgmt_mod = types.ModuleType("azure.servicebus.management")
    mgmt_mod.ServiceBusAdministrationClient = _AuthDeniedAdmin
    for name, mod in {
        "azure": types.ModuleType("azure"),
        "azure.core": types.ModuleType("azure.core"),
        "azure.core.exceptions": exc_mod,
        "azure.servicebus": types.ModuleType("azure.servicebus"),
        "azure.servicebus.management": mgmt_mod,
    }.items():
        monkeypatch.setitem(sys.modules, name, mod)


@pytest.mark.parametrize("peek_ok", [True, False])
def test_listen_only_credential_falls_back_to_peek(monkeypatch, peek_ok):
    _stub_azure(monkeypatch)
    monkeypatch.setenv("SERVICE_BUS_CONNECTION_STRING", "Endpoint=sb://unit-test/")
    calls = []

    def fake_peek(_conn, topic, sub):
        calls.append((topic, sub))
        if not peek_ok:
            raise RuntimeError("MessagingEntityNotFound")
        return True

    monkeypatch.setattr(reader_app, "_subscription_peekable", fake_peek)
    assert (
        reader_app._subscription_exists("uetr-events", "uetr-event-reader") is peek_ok
    )
    assert calls == [("uetr-events", "uetr-event-reader")]
