"""KoreNet unified messaging configuration."""

from korenet_infrastructure.messaging.bus_registry import (
    PRIMARY_SERVICEBUS_FQDN,
    PRIMARY_SERVICEBUS_NAME,
    resolve_connection_string,
    resolve_fqdn,
    sovereign_chain_topics,
)

__all__ = [
    "PRIMARY_SERVICEBUS_FQDN",
    "PRIMARY_SERVICEBUS_NAME",
    "resolve_connection_string",
    "resolve_fqdn",
    "sovereign_chain_topics",
]
