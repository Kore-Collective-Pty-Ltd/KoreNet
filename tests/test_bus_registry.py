"""Tests for unified Service Bus registry."""

from korenet_infrastructure.messaging.bus_registry import (
    PRIMARY_SERVICEBUS_FQDN,
    resolve_connection_string,
    resolve_fqdn,
    sovereign_chain_topics,
)


def test_primary_fqdn_default():
    assert resolve_fqdn({}) == PRIMARY_SERVICEBUS_FQDN


def test_resolve_connection_string_prefers_service_bus():
    conn = resolve_connection_string({"SERVICE_BUS_CONNECTION_STRING": "Endpoint=sb://korenet-servicebus-premium.servicebus.windows.net/;..."})
    assert "korenet-servicebus-premium" in conn


def test_sovereign_chain_topics_include_block07():
    topics = sovereign_chain_topics()
    assert "korenet-block07-events" in topics
    assert "korenet-chain-events" in topics
