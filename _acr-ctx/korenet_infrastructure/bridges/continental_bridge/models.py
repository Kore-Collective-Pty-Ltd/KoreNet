"""Continental Bridge domain models — canonical types for the bridge estate."""

from __future__ import annotations

import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class BridgeStatus(str, Enum):
    EXISTING = "EXISTING"
    PARTIAL = "PARTIAL"
    DUPLICATE = "DUPLICATE"
    OBSOLETE = "OBSOLETE"
    BROKEN = "BROKEN"
    MISSING = "MISSING"
    NOT_REQUIRED = "NOT_REQUIRED"
    BLOCKED = "BLOCKED"


class HealthState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"
    UNKNOWN = "UNKNOWN"
    MAINTENANCE = "MAINTENANCE"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class CapabilityState(str, Enum):
    """Explicit capability truth — never inferred, never fabricated."""

    SUPPORTED = "SUPPORTED"
    UNSUPPORTED = "UNSUPPORTED"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


class NodeType(str, Enum):
    CORE_NODE = "CORE_NODE"
    BANK_NODE = "BANK_NODE"
    CENTRAL_BANK_NODE = "CENTRAL_BANK_NODE"
    EDGE_NODE = "EDGE_NODE"
    AGENT_NODE = "AGENT_NODE"
    SETTLEMENT_NODE = "SETTLEMENT_NODE"
    TREASURY_NODE = "TREASURY_NODE"
    OBSERVABILITY_NODE = "OBSERVABILITY_NODE"
    VALIDATOR_NODE = "VALIDATOR_NODE"
    SUPERNODE = "SUPERNODE"


class SettlementState(str, Enum):
    """External settlement truth. Internal ledger finality is NOT
    external settlement — states are never promoted without evidence."""

    REQUESTED = "REQUESTED"
    VALIDATED = "VALIDATED"
    AUTHORIZED = "AUTHORIZED"
    ROUTED = "ROUTED"
    SUBMITTED = "SUBMITTED"
    ACCEPTED = "ACCEPTED"
    PENDING_EXTERNAL = "PENDING_EXTERNAL"
    EXTERNALLY_CONFIRMED = "EXTERNALLY_CONFIRMED"
    BENEFICIARY_POSTED = "BENEFICIARY_POSTED"
    RECONCILED = "RECONCILED"
    CLOSED = "CLOSED"
    FAILED = "FAILED"
    REJECTED = "REJECTED"
    UNKNOWN = "UNKNOWN"


class ShadowLedgerState(str, Enum):
    INTERNAL_SHADOW_STATE = "INTERNAL_SHADOW_STATE"
    BANK_CONFIRMED_STATE = "BANK_CONFIRMED_STATE"
    SETTLEMENT_CONFIRMED_STATE = "SETTLEMENT_CONFIRMED_STATE"
    RECONCILED_STATE = "RECONCILED_STATE"


class RetryClass(str, Enum):
    SAFE_RETRY = "SAFE_RETRY"
    IDEMPOTENT_RETRY = "IDEMPOTENT_RETRY"
    MANUAL_REVIEW = "MANUAL_REVIEW"
    NO_RETRY = "NO_RETRY"


@dataclass
class MessageEnvelope:
    """Canonical bridge message envelope."""

    messageId: str = field(default_factory=lambda: str(uuid.uuid4()))
    messageType: str = ""
    version: str = "1.0"
    source: str = ""
    destination: str = ""
    correlationId: str = field(default_factory=lambda: str(uuid.uuid4()))
    causationId: Optional[str] = None
    timestamp: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )
    classification: str = "INTERNAL"
    payload: Dict[str, Any] = field(default_factory=dict)

    def validate(self) -> List[str]:
        errors = []
        if not self.messageType:
            errors.append("messageType required")
        if not self.source:
            errors.append("source required")
        if not self.destination:
            errors.append("destination required")
        if not isinstance(self.payload, dict):
            errors.append("payload must be an object")
        return errors

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class BankCapability:
    bankId: str
    bankName: str = ""
    country: str = ""
    region: str = ""
    bankNodeId: Optional[str] = None
    bankAgentId: Optional[str] = None
    connectorId: Optional[str] = None
    supportedProtocols: List[str] = field(default_factory=list)
    supportedRails: List[str] = field(default_factory=list)
    supportedMessageTypes: List[str] = field(default_factory=list)
    credentialState: CapabilityState = CapabilityState.UNKNOWN
    certificateState: CapabilityState = CapabilityState.UNKNOWN
    connectivityState: CapabilityState = CapabilityState.UNKNOWN
    operationalState: CapabilityState = CapabilityState.UNKNOWN

    def supports(self, capability: str) -> bool:
        return (
            capability in self.supportedProtocols or capability in self.supportedRails
        )


@dataclass
class NodeRecord:
    nodeId: str
    nodeType: NodeType = NodeType.CORE_NODE
    institution: Optional[str] = None
    region: Optional[str] = None
    environment: str = "production"
    endpoint: Optional[str] = None
    agentId: Optional[str] = None
    capabilities: List[str] = field(default_factory=list)
    health: HealthState = HealthState.UNKNOWN
    version: str = ""
    lastHeartbeat: Optional[str] = None
    owner: Optional[str] = None
    routable: bool = False


@dataclass
class RouteSpec:
    routeId: str
    source: str
    destination: str
    region: Optional[str] = None
    country: Optional[str] = None
    institution: Optional[str] = None
    nodeId: Optional[str] = None
    agentId: Optional[str] = None
    connectorId: Optional[str] = None
    capabilities: List[str] = field(default_factory=list)
    health: HealthState = HealthState.UNKNOWN
    failoverPolicy: Optional[str] = None
