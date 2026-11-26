"""Continental Bridge canonical model (§3).

Bridge{Connector,Route,Endpoint,Capability,Rail,Jurisdiction,Counterparty,
Session,Transaction,Instruction,Event,Evidence,Health,SLA}.

Two rules run through every type:

* Hosting provenance is explicit (KORENET_HOSTED vs BANK_HOSTED) — a
  component that cannot run inside the bank network is never described as
  bank-hosted (§5).
* "Configured" and "live" are different facts. A route is LIVE only when it
  is configured active AND its connector has fresh health evidence AND its
  credentials are present (§31).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional

from .models import CapabilityState, HealthState, RetryClass


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: Optional[datetime] = None) -> str:
    return (dt or utcnow()).isoformat(timespec="seconds")


def _parse(ts: Optional[str]) -> Optional[datetime]:
    if not ts:
        return None
    try:
        dt = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


class Hosting(str, Enum):
    KORENET_HOSTED = "KORENET_HOSTED"
    BANK_HOSTED = "BANK_HOSTED"
    THIRD_PARTY_HOSTED = "THIRD_PARTY_HOSTED"
    UNKNOWN = "UNKNOWN"


class Protocol(str, Enum):
    REST = "REST"
    SOAP = "SOAP"
    ISO20022 = "ISO20022"
    SWIFT_FIN = "SWIFT_FIN"
    MQ = "MQ"
    SFTP = "SFTP"
    KAFKA = "KAFKA"
    SERVICE_BUS = "SERVICE_BUS"
    EVENT_GRID = "EVENT_GRID"
    EVENT_HUB = "EVENT_HUB"
    WEBHOOK = "WEBHOOK"
    SECURE_POLLING = "SECURE_POLLING"
    DATABASE = "DATABASE"
    DLT_RPC = "DLT_RPC"
    SMART_CONTRACT = "SMART_CONTRACT"
    CORE_BANKING = "CORE_BANKING"


class InstitutionClass(str, Enum):
    COMMERCIAL_BANK = "COMMERCIAL_BANK"
    CENTRAL_BANK = "CENTRAL_BANK"
    DIGITAL_BANK = "DIGITAL_BANK"
    CORRESPONDENT_BANK = "CORRESPONDENT_BANK"
    RTGS = "RTGS"
    ACH = "ACH"
    INSTANT_PAYMENTS = "INSTANT_PAYMENTS"
    CSD = "CSD"
    CCP = "CCP"
    CUSTODIAN = "CUSTODIAN"
    TREASURY = "TREASURY"
    SOVEREIGN_TREASURY = "SOVEREIGN_TREASURY"
    CBDC = "CBDC"
    DLT_NETWORK = "DLT_NETWORK"
    CLEARING_HOUSE = "CLEARING_HOUSE"
    CARD_NETWORK = "CARD_NETWORK"


class SettlementMechanism(str, Enum):
    BANK_LEDGER = "BANK_LEDGER"
    NOSTRO = "NOSTRO"
    COMMON_LEDGER = "COMMON_LEDGER"
    CORRESPONDENT = "CORRESPONDENT"
    NATIONAL_PAYMENT_SYSTEM = "NATIONAL_PAYMENT_SYSTEM"
    RTGS = "RTGS"
    DLT = "DLT"
    ASSET_BACKED = "ASSET_BACKED"


class RouteLiveness(str, Enum):
    LIVE = "LIVE"
    CONFIGURED_NOT_LIVE = "CONFIGURED_NOT_LIVE"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"
    NOT_CONFIGURED = "NOT_CONFIGURED"


@dataclass
class BridgeJurisdiction:
    country: str  # ISO 3166-1 alpha-2
    regulator: Optional[str] = None
    policy_pack: Optional[str] = None
    sanctions_regime: List[str] = field(default_factory=list)
    data_residency: Optional[str] = None


@dataclass
class BridgeCounterparty:
    counterparty_id: str
    institution_class: InstitutionClass
    name: str = ""
    bic: Optional[str] = None
    lei: Optional[str] = None
    country: Optional[str] = None
    jurisdiction: Optional[BridgeJurisdiction] = None
    relationship: Optional[str] = None  # NOSTRO / VOSTRO / DIRECT / CORRESPONDENT


@dataclass
class BridgeRail:
    rail_id: str
    institution_class: InstitutionClass
    settlement_mechanism: SettlementMechanism
    currencies: List[str] = field(default_factory=list)
    countries: List[str] = field(default_factory=list)
    operating_window_utc: Optional[str] = None  # "HH:MM-HH:MM", None = 24x7
    cutoff_utc: Optional[str] = None  # "HH:MM"
    operating_days: List[int] = field(default_factory=lambda: [0, 1, 2, 3, 4])  # Mon..Fri
    settlement_certainty: Decimal = Decimal("0")  # 0..1 — scheme finality characteristic
    confirmation_capability: List[str] = field(default_factory=list)  # evidence types the rail can return


@dataclass
class BridgeCapability:
    name: str  # e.g. submitInstruction, queryLedger
    state: CapabilityState = CapabilityState.UNKNOWN
    evidence_ref: Optional[str] = None


@dataclass
class BridgeEndpoint:
    endpoint_id: str
    protocol: Protocol
    address_ref: Optional[str] = None  # Key Vault / config reference, never an inline secret
    hosting: Hosting = Hosting.UNKNOWN
    mtls_required: bool = True
    private_endpoint: bool = False
    credential_ref: Optional[str] = None  # Key Vault secret name


@dataclass
class BridgeHealth:
    state: HealthState = HealthState.UNKNOWN
    observed_at: Optional[str] = None
    latency_ms: Optional[int] = None
    error_rate: Optional[Decimal] = None
    source: str = "UNOBSERVED"
    detail: Optional[str] = None

    def fresh(self, max_age_s: int, now: Optional[datetime] = None) -> bool:
        ts = _parse(self.observed_at)
        return bool(ts) and ((now or utcnow()) - ts) <= timedelta(seconds=max_age_s)


@dataclass
class BridgeSLA:
    sla_id: str
    metric: str  # INSTRUCTION_ACCEPTANCE / POSTING / SETTLEMENT / CONFIRMATION / RECONCILIATION
    target_seconds: int
    scope: Dict[str, str] = field(default_factory=dict)  # institution/rail/connector/paymentType/jurisdiction/currency


@dataclass
class BridgeConnector:
    connector_id: str
    institution_id: str
    template: str
    protocols: List[Protocol] = field(default_factory=list)
    endpoints: List[BridgeEndpoint] = field(default_factory=list)
    capabilities: Dict[str, BridgeCapability] = field(default_factory=dict)
    hosting: Hosting = Hosting.UNKNOWN
    credentials_present: bool = False
    health: BridgeHealth = field(default_factory=BridgeHealth)
    version: str = "0.0.0"

    def supports(self, verb: str) -> bool:
        cap = self.capabilities.get(verb)
        return bool(cap and cap.state == CapabilityState.SUPPORTED)


@dataclass
class BridgeRoute:
    route_id: str
    source: str
    destination: str
    rail: Optional[BridgeRail] = None
    connector_id: Optional[str] = None
    currencies: List[str] = field(default_factory=list)
    assets: List[str] = field(default_factory=list)
    countries: List[str] = field(default_factory=list)
    beneficiary_institutions: List[str] = field(default_factory=list)
    configured_status: str = "INACTIVE"
    cost_bps: Optional[Decimal] = None
    fixed_cost: Optional[Decimal] = None
    risk_score: Decimal = Decimal("0.5")  # 0 (low) .. 1 (high)
    sla_seconds: Optional[int] = None
    node_path: List[str] = field(default_factory=list)  # supernode → edge → bank node
    agent_path: List[str] = field(default_factory=list)

    @classmethod
    def from_catalog(cls, r: Dict[str, Any]) -> "BridgeRoute":
        return cls(
            route_id=str(r.get("routeId")),
            source=str(r.get("source") or "KORENET"),
            destination=str(r.get("destination") or ""),
            connector_id=r.get("connectorId"),
            currencies=[r["currency"]] if r.get("currency") else list(r.get("currencies") or []),
            countries=[r["country"]] if r.get("country") else [],
            beneficiary_institutions=[x for x in (r.get("swift"), r.get("destination")) if x],
            configured_status=str(r.get("status") or "INACTIVE"),
        )


def route_liveness(route: BridgeRoute, connector: Optional[BridgeConnector], max_health_age_s: int = 300) -> RouteLiveness:
    """§31 — LIVE only with live configuration AND fresh health evidence."""
    if route.configured_status not in ("ACTIVE", "LIVE"):
        return RouteLiveness.NOT_CONFIGURED
    if connector is None or not connector.credentials_present:
        return RouteLiveness.CONFIGURED_NOT_LIVE
    if not connector.health.fresh(max_health_age_s):
        return RouteLiveness.CONFIGURED_NOT_LIVE
    return {
        HealthState.HEALTHY: RouteLiveness.LIVE,
        HealthState.DEGRADED: RouteLiveness.DEGRADED,
        HealthState.OFFLINE: RouteLiveness.OFFLINE,
    }.get(connector.health.state, RouteLiveness.CONFIGURED_NOT_LIVE)


@dataclass
class BridgeSession:
    session_id: str
    connector_id: str
    opened_at: str = field(default_factory=_iso)
    expires_at: Optional[str] = None
    auth_method: str = "MANAGED_IDENTITY"
    state: str = "OPEN"


@dataclass
class BridgeInstruction:
    instruction_id: str
    idempotency_key: str
    correlation_id: str
    uetr: Optional[str]
    payment_id: Optional[str]
    amount: Decimal
    currency: str
    beneficiary_institution: str
    beneficiary_account_ref: str  # tokenised/reference — never raw PAN/secret
    debtor_account_ref: str
    route_id: Optional[str] = None
    retry_class: RetryClass = RetryClass.NO_RETRY

    def fingerprint(self) -> str:
        """Content hash bound to the idempotency key: reuse with different content is refused."""
        body = {
            "k": self.idempotency_key, "a": str(self.amount), "c": self.currency,
            "b": self.beneficiary_institution, "ba": self.beneficiary_account_ref, "d": self.debtor_account_ref,
        }
        return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


@dataclass
class BridgeTransaction:
    transaction_id: str
    instruction: BridgeInstruction
    route_id: str
    connector_id: str
    state: str = "CREATED"
    external_reference: Optional[str] = None
    events: List[str] = field(default_factory=list)


class EvidenceOrigin(str, Enum):
    """§4 — external confirmations are distinguished from everything else."""

    KORENET_GENERATED = "KORENET_GENERATED"
    INFERRED = "INFERRED"
    RECONCILED = "RECONCILED"
    EXTERNALLY_AUTHORITATIVE = "EXTERNALLY_AUTHORITATIVE"


@dataclass
class BridgeEvidence:
    evidence_id: str
    connector_id: str
    origin: EvidenceOrigin
    evidence_type: str
    payload_hash: str
    captured_at: str = field(default_factory=_iso)
    reference: Optional[str] = None
    raw_payload_reference: Optional[str] = None


@dataclass
class BridgeEvent:
    event_type: str
    correlation_id: str
    body: Dict[str, Any]
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: str = field(default_factory=_iso)
    idempotency_key: Optional[str] = None

    def message_id(self) -> str:
        return hashlib.sha256(f"{self.event_type}|{self.idempotency_key or self.event_id}".encode()).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["messageId"] = self.message_id()
        return d
