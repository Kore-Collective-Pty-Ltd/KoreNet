"""The test harness must never reach a live Azure Service Bus.

tests/conftest.py removes the Service Bus connection-string env vars and disables
EventBusConnector's Key Vault fallback. Without both, a unit test on a runner with
an Azure identity publishes to the production bus, and a stalled AMQP handshake
hangs the suite until the CI timeout kills it.
"""

import os

import pytest

_LIVE_SERVICE_BUS_ENV = (
    "SERVICE_BUS_CONNECTION_STRING",
    "AZURE_SERVICE_BUS_CONNECTION_STRING",
    "SERVICEBUS_CONNECTION_STRING",
    "AZURE_SERVICEBUS_CONNECTION_STRING",
)


def test_no_service_bus_connection_string_reaches_tests():
    leaked = [name for name in _LIVE_SERVICE_BUS_ENV if os.environ.get(name)]
    assert leaked == []


def test_event_bus_connector_resolves_no_connection_in_tests():
    connector = pytest.importorskip(
        "korenet_infrastructure.middleware.event_bus_connector"
    )

    assert connector._resolve_conn_str_from_keyvault() == ""
    assert connector._resolve_conn_str() == ""

    result = connector.EventBusConnector().publish(
        "korenet-infrastructure-errors", {"eventType": "test.probe"}
    )
    assert result["status"] == "NO_CONNECTION_STRING"
