"""Rail adapter base — prepare rail-native submissions, submit fail-closed.

An adapter does two things only:
  prepare(): build the rail-specific message/payload from verified route
             attributes + vault-resolved credentials; and
  submit():  hand the prepared artifact to an injected bank gateway.

With no gateway configured, submit() fails closed. A prepared artifact is
never itself a submission — EXTERNAL_SUBMISSION_REFERENCE can only come back
from the bank.
"""
from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Protocol

from ..errors import SettlementBlocked
from ..model import PaymentInstruction, PreparedSubmission, RailRoute, SettlementRoot
from ..vault import VaultBoundary, resolve_token


class BankGateway(Protocol):
    """Authenticated submission channel to the sponsoring/originating bank.
    Returns the bank's acceptance payload (must include an external
    submission reference). Absent => submission is impossible."""
    def submit(self, prepared: PreparedSubmission) -> Dict[str, Any]: ...


class RailAdapter(ABC):
    rail: str = ""

    def __init__(self, vault: Optional[VaultBoundary] = None,
                 gateway: Optional[BankGateway] = None):
        self.vault = vault
        self.gateway = gateway

    # -- guards --------------------------------------------------------------

    def require_route(self, root: SettlementRoot, *,
                      correlation_id: str = "", payment_id: str = "") -> RailRoute:
        route = root.route(self.rail)
        if route is None:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "ROUTE_NOT_CONFIGURED",
                f"root {root.root_id} has no {self.rail} route",
                category="SETTLEMENT", correlation_id=correlation_id,
                payment_id=payment_id, settlement_root_id=root.root_id)
        if not route.bank_route_verified or not route.enabled or \
                route.bank_status != "VERIFIED":
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "ROUTE_NOT_VERIFIED",
                f"{self.rail} route on {root.root_id} is not bank-verified "
                f"(status={route.status}, enabled={route.enabled})",
                category="SETTLEMENT", correlation_id=correlation_id,
                payment_id=payment_id, settlement_root_id=root.root_id)
        return route

    def _resolve(self, token: str, field_name: str, ins: PaymentInstruction) -> str:
        return resolve_token(
            self.vault, token, field_name=field_name,
            correlation_id=ins.correlation_id, payment_id=ins.payment_id,
            settlement_root_id=ins.settlement_root_id)

    # -- contract --------------------------------------------------------------

    @abstractmethod
    def required_route_attributes(self) -> Dict[str, str]:
        """route attribute key -> human label, all mandatory before prepare."""

    def check_route_attributes(self, route: RailRoute,
                               ins: PaymentInstruction) -> None:
        missing = [label for key, label in self.required_route_attributes().items()
                   if not route.attributes.get(key)]
        if missing:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "ROUTE_ATTRIBUTES_MISSING",
                f"{self.rail} route missing verified attributes: "
                f"{', '.join(missing)}",
                category="SETTLEMENT", correlation_id=ins.correlation_id,
                payment_id=ins.payment_id,
                settlement_root_id=ins.settlement_root_id)

    @abstractmethod
    def prepare(self, root: SettlementRoot, route: RailRoute,
                ins: PaymentInstruction) -> PreparedSubmission:
        """Build the rail-specific artifact. Tokenized refs only in state;
        resolved values appear only inside payload internals handed to the
        gateway — the PreparedSubmission payload holds descriptors, and the
        caller is responsible for not logging resolved secrets."""

    def submit(self, prepared: PreparedSubmission, *,
               correlation_id: str = "") -> Dict[str, Any]:
        if self.gateway is None:
            raise SettlementBlocked(
                "BANK_ROUTE_UNVERIFIED", "BANK_GATEWAY_MISSING",
                f"no authenticated bank gateway for {self.rail} — "
                "submission impossible (fail closed)",
                category="INFRASTRUCTURE", correlation_id=correlation_id,
                payment_id=prepared.payment_id,
                settlement_root_id=prepared.root_id)
        resp = self.gateway.submit(prepared)
        if resp and resp.get("accepted") is False:
            raise SettlementBlocked(
                "BANK_REJECTION", "BANK_REJECTED",
                f"bank rejected submission: {resp.get('rejection_reason', 'no reason')}",
                category="SETTLEMENT", correlation_id=correlation_id,
                payment_id=prepared.payment_id,
                settlement_root_id=prepared.root_id)
        if not resp or not resp.get("submission_reference"):
            raise SettlementBlocked(
                "BANK_REJECTION", "NO_BANK_REFERENCE",
                "bank gateway returned no external submission reference",
                category="SETTLEMENT", correlation_id=correlation_id,
                payment_id=prepared.payment_id,
                settlement_root_id=prepared.root_id)
        return resp
