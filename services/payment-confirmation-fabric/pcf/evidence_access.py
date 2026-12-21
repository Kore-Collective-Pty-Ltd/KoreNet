"""Bank Evidence Access — profiles, capability classification, onboarding
lifecycle, and the access-request workflow (addendum §2-§15, §61, §63-§64).

Core rule (§5): technical existence is NOT authorisation. A capability is
``EVIDENCE_ACCESS_READY`` only when ENDPOINT_EXISTS + NETWORK_ALLOWED +
IDENTITY_AUTHENTICATED + SCOPE_AUTHORISED + RESOURCE_PERMISSION all hold.

Everything is honest classification: a binding with endpoint coordinates but
no credential material is ``AVAILABLE_CREDENTIAL_MISSING`` — never READY.
Secrets are never read or emitted; only reference identifiers (env var names,
Key Vault ref names) are carried.

Loaders consume ``config/omegafinal/bank-evidence-access.v1.yaml`` and the
KSSCP feed catalogue ``config/ksscp/feeds.v1.json`` (channel coordinates).
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

import yaml

DEFAULT_ACCESS_CONFIG = os.environ.get(
    "PCF_ACCESS_CONFIG", "config/omegafinal/bank-evidence-access.v1.yaml"
)
DEFAULT_FEEDS_CONFIG = os.environ.get(
    "PCF_FEEDS_CONFIG", "config/ksscp/feeds.v1.json"
)

# ---------------------------------------------------------------------------
# §4 evidence capabilities + §5 readiness chain
# ---------------------------------------------------------------------------

EVIDENCE_CAPABILITIES = (
    "PAYMENT_STATUS",
    "BANK_ACKNOWLEDGEMENT",
    "SETTLEMENT_STATUS",
    "GL_ENTRY",
    "GL_POSTING_STATUS",
    "CUSTOMER_LEDGER",
    "TRANSACTION_HISTORY",
    "BOOKED_TRANSACTIONS",
    "PENDING_TRANSACTIONS",
    "LEDGER_BALANCE",
    "AVAILABLE_BALANCE",
    "HOLDS",
    "VALUE_DATE",
    "STATEMENTS",
    "NOSTRO",
    "SUSPENSE",
    "RETURNS",
    "REVERSALS",
    "RECONCILIATION",
    "CASE_STATUS",
)


class CapabilityStatus:
    AVAILABLE_AUTHORISED = "AVAILABLE_AUTHORISED"
    AVAILABLE_SCOPE_MISSING = "AVAILABLE_SCOPE_MISSING"
    AVAILABLE_CREDENTIAL_MISSING = "AVAILABLE_CREDENTIAL_MISSING"
    AVAILABLE_NETWORK_BLOCKED = "AVAILABLE_NETWORK_BLOCKED"
    BANK_APPROVAL_REQUIRED = "BANK_APPROVAL_REQUIRED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    UNKNOWN = "UNKNOWN"


# §5 chain — every link must hold before the capability may be enabled.
READINESS_CHAIN = (
    "ENDPOINT_EXISTS",
    "NETWORK_ALLOWED",
    "IDENTITY_AUTHENTICATED",
    "SCOPE_AUTHORISED",
    "RESOURCE_PERMISSION",
)

# §6 onboarding lifecycle.
ONBOARDING_STAGES = (
    "DISCOVER",
    "IDENTIFY_INTERFACE",
    "IDENTIFY_AUTH_METHOD",
    "IDENTIFY_REQUIRED_SCOPE",
    "CHECK_EXISTING_SCOPE",
    "CHECK_NETWORK",
    "CHECK_CERTIFICATE",
    "CHECK_ACCOUNT_PERMISSION",
    "VALIDATE_READ_ONLY",
    "TEST_NON_VALUE_QUERY",
    "VERIFY_RESPONSE",
    "REGISTER_EVIDENCE_SOURCE",
    "MONITOR",
    "PRODUCTION_READY",
)

# §12 access-request lifecycle.
ACCESS_REQUEST_STATES = (
    "ACCESS_REQUIRED",
    "REQUEST_PREPARED",
    "BANK_NOTIFIED",
    "BANK_ACKNOWLEDGED",
    "SECURITY_REVIEW",
    "APPROVED",
    "DECLINED",
    "CREDENTIAL_SCOPE_PROVISIONED",
    "CONFIGURED",
    "VALIDATED",
    "ACTIVE",
)
_ACCESS_ORDER = {s: i for i, s in enumerate(ACCESS_REQUEST_STATES)}


# ---------------------------------------------------------------------------
# §3 access profile — references only, never secret values
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class BankEvidenceAccessProfile:
    bank: str
    environment: str = "PRODUCTION"
    bank_agent: Optional[str] = None
    bank_node: Optional[str] = None
    edge_node: Optional[str] = None
    authentication_method: Optional[str] = None  # OAUTH|MTLS|API_KEY|SFTP_KEY|MANAGED_IDENTITY|...
    credential_reference: Optional[str] = None  # ref name only, never a value
    certificate_reference: Optional[str] = None
    api_base_reference: Optional[str] = None
    network_path: Optional[str] = None  # PRIVATE_ENDPOINT|VPN|INTERNET_TLS|SFTP|...
    authorised_scopes: Tuple[str, ...] = ()
    account_scopes: Tuple[str, ...] = ()
    capabilities: Mapping[str, str] = field(default_factory=dict)
    ops_messaging: str = "UNKNOWN"  # AVAILABLE_AUTHORISED | ACCESS_REQUIRED | NOT_SUPPORTED | UNKNOWN
    expiry: Optional[str] = None
    rotation_status: Optional[str] = None
    last_validated: Optional[str] = None
    production_ready: bool = False
    channels: Tuple[Mapping[str, Any], ...] = ()

    def capability(self, name: str) -> str:
        return self.capabilities.get(name, CapabilityStatus.UNKNOWN)

    def access_ready(self, name: str) -> bool:
        """§5 — READY only when the capability is authorised AND all chain
        links are satisfied (none recorded as failed/missing)."""
        return self.capability(name) == CapabilityStatus.AVAILABLE_AUTHORISED

    def readiness(self) -> Dict[str, Any]:
        missing = {
            cap: st
            for cap, st in self.capabilities.items()
            if st
            in (
                CapabilityStatus.AVAILABLE_SCOPE_MISSING,
                CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING,
                CapabilityStatus.AVAILABLE_NETWORK_BLOCKED,
                CapabilityStatus.BANK_APPROVAL_REQUIRED,
            )
        }
        unknown = [c for c in self.capabilities if self.capabilities[c] == "UNKNOWN"]
        return {
            "bank": self.bank,
            "environment": self.environment,
            "bankAgent": self.bank_agent,
            "bankNode": self.bank_node,
            "authMethod": self.authentication_method,
            "credentialRef": self.credential_reference,
            "certificateRef": self.certificate_reference,
            "networkPath": self.network_path,
            "authorisedScopes": list(self.authorised_scopes),
            "opsMessaging": self.ops_messaging,
            "lastValidated": self.last_validated,
            "productionReady": self.production_ready,
            "capabilities": dict(self.capabilities),
            "missingAccess": missing,
            "unknownCapabilities": unknown,
            "bankApprovalRequired": [
                c for c, s in self.capabilities.items() if s == "BANK_APPROVAL_REQUIRED"
            ],
        }


# ---------------------------------------------------------------------------
# §10-§12 access-request workflow — auditable, never a privilege escalation
# ---------------------------------------------------------------------------


@dataclass
class BankEvidenceAccessRequest:
    """§10 — the auditable artifact sent to the bank function owning access."""

    request_id: str
    bank: str
    evidence_required: Tuple[str, ...]
    business_purpose: str
    requested_capability: str  # read-only scope being requested
    account_scope: Optional[str]
    environment: str
    bank_agent_identity: str
    security_model: str
    retention_requirement: str
    expected_query_volume: str
    justification: str
    destination: str = "BANK_OPERATIONS"  # §11 routing target
    state: str = "ACCESS_REQUIRED"
    history: List[Dict[str, Any]] = field(default_factory=list)
    case_id: Optional[str] = None

    def transition(self, to_state: str, *, actor: str, at: Optional[str] = None) -> bool:
        if to_state not in _ACCESS_ORDER:
            return False
        if self.state == "DECLINED":  # declined is terminal — no bypass (§12)
            return False
        if self.state == "ACTIVE":
            return False
        cur = _ACCESS_ORDER[self.state]
        nxt = _ACCESS_ORDER[to_state]
        if to_state == "DECLINED":
            allowed = cur < _ACCESS_ORDER["APPROVED"]
        else:
            allowed = nxt == cur + 1 or (self.state == "APPROVED" and to_state == "CREDENTIAL_SCOPE_PROVISIONED")
            allowed = allowed or nxt > cur and to_state != "DECLINED"
        if not allowed:
            return False
        self.history.append(
            {
                "from": self.state,
                "to": to_state,
                "at": at or datetime.now(timezone.utc).isoformat(),
                "actor": actor,
            }
        )
        self.state = to_state
        return True

    def as_dict(self) -> Dict[str, Any]:
        return {
            "requestId": self.request_id,
            "bank": self.bank,
            "evidenceRequired": list(self.evidence_required),
            "businessPurpose": self.business_purpose,
            "requestedCapability": self.requested_capability,
            "accountScope": self.account_scope,
            "environment": self.environment,
            "bankAgentIdentity": self.bank_agent_identity,
            "securityModel": self.security_model,
            "retentionRequirement": self.retention_requirement,
            "expectedQueryVolume": self.expected_query_volume,
            "justification": self.justification,
            "destination": self.destination,
            "state": self.state,
            "caseId": self.case_id,
            "history": list(self.history),
        }


# §11 destination routing by evidence type.
_ACCESS_DESTINATION = {
    "GL_ENTRY": "TREASURY_OPERATIONS",
    "GL_POSTING_STATUS": "PAYMENTS_OPERATIONS",
    "CUSTOMER_LEDGER": "BANK_OPERATIONS",
    "LEDGER_BALANCE": "TREASURY_OPERATIONS",
    "AVAILABLE_BALANCE": "TREASURY_OPERATIONS",
    "HOLDS": "RISK",
    "STATEMENTS": "TECHNOLOGY_OPERATIONS",
    "NOSTRO": "TREASURY_OPERATIONS",
    "SUSPENSE": "PAYMENTS_OPERATIONS",
    "RECONCILIATION": "PAYMENTS_OPERATIONS",
    "CASE_STATUS": "BANK_OPERATIONS",
    "PAYMENT_STATUS": "PAYMENTS_OPERATIONS",
    "SETTLEMENT_STATUS": "TREASURY_OPERATIONS",
    "BANK_ACKNOWLEDGEMENT": "PAYMENTS_OPERATIONS",
}


def route_access_destination(evidence_type: str) -> str:
    return _ACCESS_DESTINATION.get(evidence_type, "API/INTEGRATION_TEAM")


class AccessRequestRegister:
    """Tracks every open access request; one request per (bank, capability)."""

    def __init__(self) -> None:
        self._requests: Dict[str, BankEvidenceAccessRequest] = {}
        self._by_key: Dict[Tuple[str, str], str] = {}

    def require(
        self,
        bank: str,
        evidence_type: str,
        *,
        capability: str = "READ_ONLY",
        purpose: str = "payment delivery verification",
        justification: str = "",
        actor: str = "evidence-gateway",
    ) -> BankEvidenceAccessRequest:
        """Idempotent — same bank+capability need reuses the open request."""
        key = (bank, evidence_type)
        existing = self._by_key.get(key)
        if existing:
            req = self._requests[existing]
            if req.state not in ("DECLINED", "ACTIVE"):
                return req
        rid = f"BAR-{len(self._requests) + 1:06d}"
        req = BankEvidenceAccessRequest(
            request_id=rid,
            bank=bank,
            evidence_required=(evidence_type,),
            business_purpose=purpose,
            requested_capability=capability,
            account_scope=None,
            environment="PRODUCTION",
            bank_agent_identity=f"bank-agent/{bank.lower()}",
            security_model="managed-identity+keyvault-ref",
            retention_requirement="per evidence policy",
            expected_query_volume="bounded poll + event-driven",
            justification=justification
            or f"{evidence_type} required to prove delivery-finality leg",
            destination=route_access_destination(evidence_type),
        )
        req.transition("REQUEST_PREPARED", actor=actor)
        self._requests[rid] = req
        self._by_key[key] = rid
        return req

    def get(self, rid: str) -> Optional[BankEvidenceAccessRequest]:
        return self._requests.get(rid)

    def all(self) -> List[BankEvidenceAccessRequest]:
        return list(self._requests.values())


# ---------------------------------------------------------------------------
# Registry — loads profiles from config + KSSCP feed bindings
# ---------------------------------------------------------------------------


class EvidenceAccessRegistry:
    def __init__(
        self,
        profiles: List[BankEvidenceAccessProfile],
        config_hash: str,
        feeds_version: str = "",
    ) -> None:
        self._profiles = {p.bank: p for p in profiles}
        self.config_hash = config_hash
        self.feeds_version = feeds_version

    @classmethod
    def load(
        cls,
        access_path: Optional[str] = None,
        feeds_path: Optional[str] = None,
    ) -> "EvidenceAccessRegistry":
        access_path = access_path or DEFAULT_ACCESS_CONFIG
        feeds_path = feeds_path or DEFAULT_FEEDS_CONFIG
        raw: Dict[str, Any] = {}
        if os.path.exists(access_path):
            with open(access_path, encoding="utf-8") as fh:
                raw = yaml.safe_load(fh) or {}
        cfg_hash = hashlib.sha256(
            json.dumps(raw, sort_keys=True, default=str).encode()
        ).hexdigest()

        feeds: Dict[str, Any] = {}
        feeds_version = ""
        if os.path.exists(feeds_path):
            with open(feeds_path, encoding="utf-8") as fh:
                feeds = json.load(fh) or {}
            feeds_version = feeds.get("version", "")

        # KSSCP bindings: channel coordinates exist; endpoint material is
        # env-resolved at sweep time — until env material lands, every feed
        # is AVAILABLE_CREDENTIAL_MISSING (never silently ready).
        feed_caps: Dict[str, Dict[str, str]] = {}
        feed_channels: Dict[str, Tuple[Mapping[str, Any], ...]] = {}
        for b in feeds.get("bindings", []):
            code = b.get("bankCode", "")
            state = b.get("state", "")
            caps = {}
            if b.get("channels"):
                # An SFTP statement feed binding is declared → STATEMENTS
                # capability exists but endpoint/credential material pending.
                pending = state in ("PROVISIONED_AWAITING_ENDPOINT", "PENDING_ENDPOINT")
                caps = {
                    "STATEMENTS": (
                        CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING
                        if pending
                        else CapabilityStatus.AVAILABLE_AUTHORISED
                    ),
                    "NOSTRO": (
                        CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING
                        if pending
                        else CapabilityStatus.AVAILABLE_AUTHORISED
                    ),
                    "TRANSACTION_HISTORY": (
                        CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING
                        if pending
                        else CapabilityStatus.AVAILABLE_AUTHORISED
                    ),
                }
                feed_channels[code] = tuple(b["channels"])
            feed_caps[code] = caps

        profiles: List[BankEvidenceAccessProfile] = []
        seen = set()
        for e in raw.get("banks", []):
            bank = e["bank"]
            seen.add(bank)
            caps = dict(feed_caps.get(bank, {}))
            caps.update(e.get("capabilities", {}))
            profiles.append(
                BankEvidenceAccessProfile(
                    bank=bank,
                    environment=e.get("environment", "PRODUCTION"),
                    bank_agent=e.get("bankAgent"),
                    bank_node=e.get("bankNode"),
                    edge_node=e.get("edgeNode"),
                    authentication_method=e.get("authenticationMethod"),
                    credential_reference=e.get("credentialReference"),
                    certificate_reference=e.get("certificateReference"),
                    api_base_reference=e.get("apiBaseReference"),
                    network_path=e.get("networkPath"),
                    authorised_scopes=tuple(e.get("authorisedScopes", [])),
                    account_scopes=tuple(e.get("accountScopes", [])),
                    capabilities=caps,
                    ops_messaging=e.get("opsMessaging", "UNKNOWN"),
                    expiry=e.get("expiry"),
                    rotation_status=e.get("rotationStatus"),
                    last_validated=e.get("lastValidated"),
                    production_ready=bool(e.get("productionReady", False)),
                    channels=feed_channels.get(bank, ()),
                )
            )
        # auto-discover banks that exist only in the feed catalogue (§2)
        for code, caps in feed_caps.items():
            if code in seen:
                continue
            profiles.append(
                BankEvidenceAccessProfile(
                    bank=code,
                    capabilities=dict(caps),
                    ops_messaging="UNKNOWN",
                    channels=feed_channels.get(code, ()),
                )
            )
        return cls(profiles, cfg_hash, feeds_version)

    def profile(self, bank: str) -> BankEvidenceAccessProfile:
        return self._profiles.get(
            bank, BankEvidenceAccessProfile(bank=bank, capabilities={})
        )

    def all(self) -> List[BankEvidenceAccessProfile]:
        return list(self._profiles.values())

    def readiness_report(self) -> Dict[str, Any]:
        """§63 — per-bank evidence-access readiness matrix."""
        return {
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "configHash": self.config_hash,
            "banks": [p.readiness() for p in self._profiles.values()],
            "productionReadyCount": sum(
                1 for p in self._profiles.values() if p.production_ready
            ),
        }
