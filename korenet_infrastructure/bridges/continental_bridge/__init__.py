"""OMEGAFINAL Continental Bridge — umbrella interconnect control plane.

Read-only by default. Any state-changing bridge action (route activation,
bank configuration, node registration into production, settlement or
payment instruction) resolves through KORS and fails closed without it.
"""

from korenet_infrastructure.bridges.continental_bridge.control_plane import (
    ContinentalBridgeControlPlane,
    KorsGateRequired,
)
from korenet_infrastructure.bridges.continental_bridge.models import (
    BridgeStatus,
    CapabilityState,
    HealthState,
    MessageEnvelope,
    NodeType,
    SettlementState,
)
from korenet_infrastructure.bridges.continental_bridge.registry import BridgeRegistry
from korenet_infrastructure.bridges.continental_bridge.canonical import (
    BridgeConnector,
    BridgeRoute,
    Hosting,
    RouteLiveness,
    route_liveness,
)
from korenet_infrastructure.bridges.continental_bridge.connector_sdk import (
    BridgeConnectorAdapter,
    CapabilityNotSupported,
    TEMPLATES,
    UnsafeRetryRefused,
)
from korenet_infrastructure.bridges.continental_bridge.policy_engine import (
    RouteRequest,
    RoutingPolicyEngine,
)

__all__ = [
    "BridgeConnector",
    "BridgeConnectorAdapter",
    "BridgeRoute",
    "CapabilityNotSupported",
    "Hosting",
    "RouteLiveness",
    "RouteRequest",
    "RoutingPolicyEngine",
    "TEMPLATES",
    "UnsafeRetryRefused",
    "route_liveness",
    "BridgeRegistry",
    "BridgeStatus",
    "CapabilityState",
    "ContinentalBridgeControlPlane",
    "HealthState",
    "KorsGateRequired",
    "MessageEnvelope",
    "NodeType",
    "SettlementState",
]
