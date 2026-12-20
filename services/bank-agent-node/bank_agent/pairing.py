"""KSSCP trusted-pairing enforcement (spec §19-21, §28-30).

The node reads its NodePairingIdentity manifest — the deployable artifact emitted
by KSSCP BankNodeBootstrap — from ``KORENET_PAIRING_MANIFEST`` and enforces it
fail-closed:

* a request claiming a pairing id that is not this node's pairing is denied
* a request claiming a delegated operation outside the pairing's allowed set is
  denied
* treasury-class traffic without an active pairing carrying the treasury
  communication scope is denied
* an unpaired node may still forward *observations* — they are internal-class
  evidence — but they are marked ``trusted: false`` so the truth fabric never
  mistakes them for delegated claims

The manifest holds identity and scope only; no credential material ever lands in
it or in this module.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Set

TREASURY_CLASSES = {"PAYMENT", "SETTLEMENT", "TREASURY", "LEDGER", "RECONCILIATION"}
OPS_CLASSES = {
    "OPS",
    "TECHNICAL",
    "SECURITY",
    "GOVERNANCE",
    "MANDATE",
    "COMPLIANCE",
    "INVESTIGATION",
}


@dataclass(frozen=True)
class PairingManifest:
    pairing_id: str
    bank_node_id: str
    edge_node_id: str
    bank_tenant_id: str
    kore_tenant_id: str
    trust_anchor_id: str
    mandate_id: str
    delegation_id: str
    pairing_certificate: str
    allowed_operations: Set[str]
    allowed_message_types: Set[str]
    allowed_ledger_scopes: Set[str]
    allowed_settlement_scopes: Set[str]
    allowed_communication_scopes: Set[str]
    jurisdiction: str
    issued_at: str
    expires_at: str
    manifest_version: str = "1.0.0"
    revocation_state: str = "Active"

    def expired(self, now: datetime) -> bool:
        try:
            exp = datetime.fromisoformat(self.expires_at.replace("Z", "+00:00"))
        except (ValueError, AttributeError):
            return True  # unparseable expiry is never treated as valid
        return exp <= now


@dataclass(frozen=True)
class PairingDecision:
    allowed: bool
    trusted: bool
    reason: str = ""


def load_manifest(path: str) -> PairingManifest:
    """Parse a manifest file. Raises on malformed content — bad config fails closed."""
    with open(path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)

    def _req(name: str) -> str:
        value = raw.get(name)
        if not value or not isinstance(value, str):
            raise ValueError(f"pairing manifest missing required field {name!r}")
        return value

    def _set(name: str) -> Set[str]:
        value = raw.get(name) or []
        if not isinstance(value, list):
            raise ValueError(f"pairing manifest field {name!r} must be a list")
        return {str(v) for v in value}

    revocation = str(raw.get("revocationState") or "Active")
    if revocation.lower() not in ("active", "revoked", "expired"):
        raise ValueError(
            "pairing manifest revocationState must be Active, Revoked or Expired"
        )
    version = raw.get("manifestVersion") or "1.0.0"
    if not isinstance(version, str):
        raise ValueError("pairing manifest field 'manifestVersion' must be a string")

    return PairingManifest(
        pairing_id=_req("pairingId"),
        manifest_version=version,
        revocation_state=revocation.capitalize(),
        bank_node_id=_req("bankNodeId"),
        edge_node_id=_req("edgeNodeId"),
        bank_tenant_id=_req("bankTenantId"),
        kore_tenant_id=_req("koreTenantId"),
        trust_anchor_id=_req("trustAnchorId"),
        mandate_id=_req("mandateId"),
        delegation_id=_req("delegationId"),
        pairing_certificate=_req("pairingCertificate"),
        allowed_operations=_set("allowedOperations"),
        allowed_message_types=_set("allowedMessageTypes"),
        allowed_ledger_scopes=_set("allowedLedgerScopes"),
        allowed_settlement_scopes=_set("allowedSettlementScopes"),
        allowed_communication_scopes=_set("allowedCommunicationScopes"),
        jurisdiction=_req("jurisdiction"),
        issued_at=_req("issuedAt"),
        expires_at=_req("expiresAt"),
    )


class PairingGuard:
    """Fail-closed enforcement over the loaded manifest."""

    def __init__(
        self, manifest: Optional[PairingManifest], invalid_reason: str = ""
    ) -> None:
        self._manifest = manifest
        self._invalid_reason = invalid_reason

    @classmethod
    def from_environment(
        cls, env_name: str = "KORENET_PAIRING_MANIFEST"
    ) -> "PairingGuard":
        path = os.environ.get(env_name, "").strip()
        if not path:
            return cls(None)
        try:
            return cls(load_manifest(path))
        except Exception as exc:
            # A configured-but-broken manifest denies all trusted claims.
            return cls(None, invalid_reason=f"{type(exc).__name__}: {exc}")

    @property
    def manifest(self) -> Optional[PairingManifest]:
        return self._manifest

    @property
    def state(self) -> str:
        if self._manifest is None:
            return "invalid" if self._invalid_reason else "unconfigured"
        lifecycle = self._manifest.revocation_state.lower()
        if lifecycle == "revoked":
            return "revoked"
        if lifecycle == "expired" or self._manifest.expired(datetime.now(timezone.utc)):
            return "expired"
        return "active"

    @property
    def active(self) -> bool:
        return self.state == "active"

    def describe(self) -> Dict[str, Any]:
        return {
            "state": self.state,
            "pairingId": self._manifest.pairing_id if self._manifest else None,
            "trustAnchorId": self._manifest.trust_anchor_id if self._manifest else None,
            "invalidReason": self._invalid_reason or None,
        }

    def check(
        self,
        node_id: str,
        claimed_pairing_id: Optional[str] = None,
        operation: Optional[str] = None,
        message_class: Optional[str] = None,
    ) -> PairingDecision:
        """Evaluate a claim against the manifest. Deny means deny."""
        manifest = self._manifest
        if manifest is None or not self.active:
            if message_class and message_class.upper() in TREASURY_CLASSES:
                return PairingDecision(
                    allowed=False,
                    trusted=False,
                    reason="DENIED — NO_ACTIVE_PAIRING for treasury-class traffic",
                )
            return PairingDecision(allowed=True, trusted=False, reason="unpaired")

        if node_id not in (manifest.bank_node_id, manifest.edge_node_id):
            return PairingDecision(
                allowed=False,
                trusted=False,
                reason=f"DENIED — node {node_id} is not a party to pairing {manifest.pairing_id}",
            )
        if claimed_pairing_id and claimed_pairing_id != manifest.pairing_id:
            return PairingDecision(
                allowed=False,
                trusted=False,
                reason="DENIED — claimed pairing does not match this node's pairing",
            )
        if operation and operation not in manifest.allowed_operations:
            return PairingDecision(
                allowed=False,
                trusted=False,
                reason=f"DENIED — operation {operation} is not in the pairing's allowed set",
            )
        if message_class:
            cls = message_class.upper()
            if (
                cls in TREASURY_CLASSES
                and "treasury" not in manifest.allowed_communication_scopes
            ):
                return PairingDecision(
                    allowed=False,
                    trusted=False,
                    reason="DENIED — pairing lacks treasury communication scope",
                )
            if (
                cls in OPS_CLASSES
                and "ops" not in manifest.allowed_communication_scopes
            ):
                return PairingDecision(
                    allowed=False,
                    trusted=False,
                    reason="DENIED — pairing lacks ops communication scope",
                )
        return PairingDecision(allowed=True, trusted=True)

    def provenance(self) -> Dict[str, Any]:
        """Fields stamped onto forwarded evidence so downstream classifies it.

        ``issuance`` is the provenance gate: BANK_DELEGATED only when an active
        pairing vouches for the channel — i.e. the bank granted access and the
        node acts as its proxy. Anything else is INTERNAL_OBSERVATION, which
        must never be presented as bank-issued.
        """
        if self._manifest is None or not self.active:
            return {
                "trusted": False,
                "pairingState": self.state,
                "issuance": "INTERNAL_OBSERVATION",
            }
        return {
            "trusted": True,
            "pairingState": "active",
            "issuance": "BANK_DELEGATED",
            "pairingId": self._manifest.pairing_id,
            "manifestVersion": self._manifest.manifest_version,
            "delegationId": self._manifest.delegation_id,
            "mandateId": self._manifest.mandate_id,
            "trustAnchorId": self._manifest.trust_anchor_id,
        }
