"""Node-to-node handshake between the KoreNet FNB Agent.Node and the bank-facing node.

The handshake is a capability and version negotiation, not an authentication
mechanism — authentication is mTLS plus the bank's OAuth, established before a
handshake body is ever read. Its job is to guarantee that both ends agree on
protocol, schema versions and supported operations BEFORE any ledger event moves,
so an incompatible peer fails loudly at connection time rather than silently
mis-parsing a payment reference later.

Incompatible versions are REJECTED. There is no "best effort" downgrade: the
whole point of the exchange is to refuse ambiguity.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence

import schemas

PROTOCOL = "korenet.bank-rail"
PROTOCOL_MAJOR = 1
SUPPORTED_SCHEMA_VERSIONS = ("1.0.0",)

# What this node will do. Deliberately read/observe only: the Agent.Node can
# observe, canonicalise, publish and reconcile. It cannot post to the primary
# ledger, release funds, or instruct a payment — those verbs are absent from the
# vocabulary, so a peer cannot request them even if it tries.
SUPPORTED_LEDGER_OPERATIONS = (
    "OBSERVE_TRANSACTION",
    "RETRIEVE_STATEMENT",
    "RETRIEVE_BALANCE",
    "ACKNOWLEDGE_EVENT",
    "RECONCILE",
)

FORBIDDEN_LEDGER_OPERATIONS = (
    "INITIATE_PAYMENT",
    "EXECUTE_PAYMENT",
    "RELEASE_FUNDS",
    "POST_LEDGER_ENTRY",
    "REVERSE_TRANSACTION",
    "CREATE_FUNDS",
    "AMEND_BALANCE",
)


class HandshakeRejected(ValueError):
    """The peer is incompatible or asked for something this node will not do."""


@dataclass(frozen=True)
class PeerIdentity:
    node_id: str
    bank_id: str
    environment: str
    protocol: str
    protocol_version: str
    schema_versions: List[str]
    capabilities: List[str]
    certificate_subject: Optional[str]
    certificate_fingerprint: Optional[str]

    def as_dict(self) -> Dict[str, Any]:
        return {
            "nodeId": self.node_id,
            "bankId": self.bank_id,
            "environment": self.environment,
            "protocol": self.protocol,
            "protocolVersion": self.protocol_version,
            "schemaVersions": self.schema_versions,
            "capabilities": self.capabilities,
            "certificateSubject": self.certificate_subject,
            "certificateFingerprint": self.certificate_fingerprint,
        }


def _major(version: str) -> int:
    try:
        return int(str(version).split(".", 1)[0])
    except (TypeError, ValueError) as exc:
        raise HandshakeRejected(f"unparseable protocol version {version!r}") from exc


def certificate_fingerprint(der_bytes: bytes) -> str:
    """SHA-256 of the peer certificate. Identity evidence, not secret material."""
    return hashlib.sha256(der_bytes).hexdigest()


def local_identity(
    config: Any, *, certificate_subject: Optional[str] = None
) -> Dict[str, Any]:
    return {
        "nodeId": config.agent_node_id,
        "bankId": config.bank_id,
        "environment": config.environment,
        "region": config.region,
        "tenantId": config.tenant_id,
        "protocol": PROTOCOL,
        "protocolVersion": f"{PROTOCOL_MAJOR}.0",
        "schemaVersions": list(SUPPORTED_SCHEMA_VERSIONS),
        "capabilities": list(SUPPORTED_LEDGER_OPERATIONS),
        "supportedEventTypes": sorted(schemas.EVENT_TYPES),
        "certificateSubject": certificate_subject,
    }


def parse_peer(offer: Mapping[str, Any]) -> PeerIdentity:
    required = ("nodeId", "bankId", "environment", "protocol", "protocolVersion")
    missing = [f for f in required if not offer.get(f)]
    if missing:
        raise HandshakeRejected(f"peer offer missing required fields: {missing}")
    return PeerIdentity(
        node_id=str(offer["nodeId"]),
        bank_id=str(offer["bankId"]),
        environment=str(offer["environment"]).lower(),
        protocol=str(offer["protocol"]),
        protocol_version=str(offer["protocolVersion"]),
        schema_versions=[str(v) for v in offer.get("schemaVersions", [])],
        capabilities=[str(c).upper() for c in offer.get("capabilities", [])],
        certificate_subject=offer.get("certificateSubject"),
        certificate_fingerprint=offer.get("certificateFingerprint"),
    )


def negotiate(
    offer: Mapping[str, Any],
    config: Any,
    *,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    """Negotiate with a peer. Raises HandshakeRejected on any incompatibility."""
    peer = parse_peer(offer)
    correlation_id = correlation_id or str(uuid.uuid4())

    if peer.protocol != PROTOCOL:
        raise HandshakeRejected(
            f"protocol mismatch: expected {PROTOCOL!r}, peer offered {peer.protocol!r}"
        )

    if _major(peer.protocol_version) != PROTOCOL_MAJOR:
        raise HandshakeRejected(
            f"incompatible protocol major version: this node speaks {PROTOCOL_MAJOR}.x, "
            f"peer offered {peer.protocol_version}"
        )

    if peer.bank_id != config.bank_id:
        raise HandshakeRejected(
            f"bank mismatch: this node serves {config.bank_id}, peer claims {peer.bank_id}"
        )

    # A QA peer greeting a production node — or the reverse — is how sandbox data
    # ends up presented as production truth. It is always a rejection.
    if peer.environment != config.environment:
        raise HandshakeRejected(
            f"environment mismatch: this node is {config.environment}, "
            f"peer is {peer.environment}; cross-environment pairing is refused"
        )

    agreed_schemas = sorted(set(peer.schema_versions) & set(SUPPORTED_SCHEMA_VERSIONS))
    if not agreed_schemas:
        raise HandshakeRejected(
            f"no common message schema version: this node supports "
            f"{list(SUPPORTED_SCHEMA_VERSIONS)}, peer offered {peer.schema_versions}"
        )

    requested_forbidden = sorted(
        set(peer.capabilities) & set(FORBIDDEN_LEDGER_OPERATIONS)
    )
    if requested_forbidden:
        raise HandshakeRejected(
            f"peer requested operations this node will never perform: {requested_forbidden}; "
            "money movement is executed only through the gated runbook executor"
        )

    agreed_operations = sorted(
        set(peer.capabilities) & set(SUPPORTED_LEDGER_OPERATIONS)
    )

    return {
        "accepted": True,
        "correlationId": correlation_id,
        "negotiatedAt": datetime.now(timezone.utc).isoformat(),
        "local": local_identity(config),
        "peer": peer.as_dict(),
        "agreed": {
            "protocol": PROTOCOL,
            "protocolVersion": f"{PROTOCOL_MAJOR}.0",
            "schemaVersions": agreed_schemas,
            "ledgerOperations": agreed_operations,
        },
        "refused": {
            "ledgerOperations": list(FORBIDDEN_LEDGER_OPERATIONS),
            "reason": "financial execution is not delegable to a rail node",
        },
    }


def rejection(reason: str, *, correlation_id: str) -> Dict[str, Any]:
    return {
        "accepted": False,
        "correlationId": correlation_id,
        "negotiatedAt": datetime.now(timezone.utc).isoformat(),
        "reason": reason,
        "supported": {
            "protocol": PROTOCOL,
            "protocolVersion": f"{PROTOCOL_MAJOR}.0",
            "schemaVersions": list(SUPPORTED_SCHEMA_VERSIONS),
            "ledgerOperations": list(SUPPORTED_LEDGER_OPERATIONS),
        },
    }


__all__: Sequence[str] = (
    "FORBIDDEN_LEDGER_OPERATIONS",
    "HandshakeRejected",
    "PROTOCOL",
    "PROTOCOL_MAJOR",
    "PeerIdentity",
    "SUPPORTED_LEDGER_OPERATIONS",
    "SUPPORTED_SCHEMA_VERSIONS",
    "certificate_fingerprint",
    "local_identity",
    "negotiate",
    "rejection",
)
