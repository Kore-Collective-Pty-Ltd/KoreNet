"""KoreNet Connector Hub.

A single registry for every connector in the mesh: registration, discovery,
versioning, hot swapping, health, dependency mapping and metadata publishing.

The hub is a catalogue only. It routes no traffic, resolves no credentials, and
executes no payment, settlement, or ledger operation.
"""

from __future__ import annotations

from .models import (
    AuthType,
    Capability,
    ConnectorSpec,
    Direction,
    DiscoveryQuery,
    EventContract,
    HealthState,
    InvalidConnectorSpec,
    Ownership,
    Registration,
    SchemaDefinition,
    SchemaFormat,
    SecurityScope,
    TelemetryContract,
    parse_semver,
)
from .registry import (
    AUDIT_SOURCE,
    EVENT_ACTIVATED,
    EVENT_DEREGISTERED,
    EVENT_HEALTH_CHANGED,
    EVENT_HOT_SWAPPED,
    EVENT_REGISTERED,
    EVENT_SWAP_REJECTED,
    ConnectorHub,
    ConnectorHubError,
    ConnectorNotFound,
    DependencyError,
    HotSwapRejected,
    VersionConflict,
)
from .specs import (
    AKOPAY_OUTBOUND_KEY,
    AKOPAY_USETTL_KEY,
    akopay_connector_specs,
    register_akopay_connectors,
)

__all__ = [
    "AUDIT_SOURCE",
    "AKOPAY_OUTBOUND_KEY",
    "AKOPAY_USETTL_KEY",
    "EVENT_ACTIVATED",
    "EVENT_DEREGISTERED",
    "EVENT_HEALTH_CHANGED",
    "EVENT_HOT_SWAPPED",
    "EVENT_REGISTERED",
    "EVENT_SWAP_REJECTED",
    "AuthType",
    "Capability",
    "ConnectorHub",
    "ConnectorHubError",
    "ConnectorNotFound",
    "ConnectorSpec",
    "DependencyError",
    "Direction",
    "DiscoveryQuery",
    "EventContract",
    "HealthState",
    "HotSwapRejected",
    "InvalidConnectorSpec",
    "Ownership",
    "Registration",
    "SchemaDefinition",
    "SchemaFormat",
    "SecurityScope",
    "TelemetryContract",
    "VersionConflict",
    "akopay_connector_specs",
    "parse_semver",
    "register_akopay_connectors",
]
