"""Settlement-root registry — spec-driven, fail-closed (SETTLEMENT-001 model).

Roots are loaded from the handoff spec. Everything arrives DRAFT/disabled/
PENDING_* and can only be promoted by the verification workflow with
authenticated evidence — never by direct mutation of this registry.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .model import (BankEvidence, Party, RailRoute, SettlementRoot,
                    RAILS_BY_ROOT)
from .spec import HandoffSpec


def _party_from(raw: Dict[str, Any]) -> Party:
    return Party(
        legal_name=raw.get("legalName") or "",
        legal_entity_id=raw.get("legalEntityId") or "",
        registration_number=raw.get("registrationNumber") or "",
        tax_identifier_token=raw.get("taxIdentifierToken") or "",
        bank_name=raw.get("bankName") or "",
        bank_identifier=raw.get("bankIdentifier") or raw.get("bankId") or "",
        branch_code=raw.get("branchCode") or "",
        account_token=raw.get("accountToken") or raw.get("bankAccountToken") or "",
        account_type=raw.get("accountType") or "",
        account_currency=raw.get("accountCurrency") or "",
        routing_number_token=raw.get("routingNumberToken") or "",
        kyc_status=raw.get("kycStatus") or "PENDING",
        account_ownership_status=raw.get("accountOwnershipStatus") or "PENDING_VERIFICATION",
        authorized_signer_ids=list(raw.get("authorizedSignerIds") or []),
        treasury_desk=raw.get("treasuryDesk") or "",
    )


def root_from_spec(raw: Dict[str, Any]) -> SettlementRoot:
    root = SettlementRoot(
        root_id=raw["rootId"],
        name=raw.get("name", ""),
        jurisdiction=raw.get("jurisdiction", ""),
        currency=raw.get("currency", ""),
        root_type=raw.get("rootType", "FIAT_BANK_SETTLEMENT"),
        status=raw.get("status", "DRAFT"),
        enabled=bool(raw.get("enabled", False)),
        originator=_party_from(raw.get("originator") or {}),
        beneficiary=_party_from(
            raw.get("beneficiary") or raw.get("beneficiaryTemplate") or {}),
    )
    for rail, rraw in (raw.get("routes") or {}).items():
        route = RailRoute(
            rail=rail,
            root_id=root.root_id,
            enabled=bool(rraw.get("enabled", False)),
            status=rraw.get("status", "PENDING_BANK_VERIFICATION"),
            bank_route_verified=bool(
                rraw.get("bankRouteVerified", rraw.get("routingVerified", False))),
            attributes={k: v for k, v in rraw.items()
                        if k not in ("enabled", "status", "bankRouteVerified",
                                     "routingVerified")},
        )
        root.routes[rail] = route
    return root


class SettlementRootRegistry:
    """Fail-closed root lookup. Unknown roots return None; the engine then
    blocks. No root is ever auto-created."""

    def __init__(self, roots: Optional[List[SettlementRoot]] = None):
        self._roots: Dict[str, SettlementRoot] = {
            r.root_id: r for r in roots or []}

    @classmethod
    def from_spec(cls, spec: HandoffSpec) -> "SettlementRootRegistry":
        return cls([root_from_spec(r) for r in spec.settlement_roots])

    def get(self, root_id: str) -> Optional[SettlementRoot]:
        return self._roots.get(root_id)

    def all(self) -> List[SettlementRoot]:
        return list(self._roots.values())

    def verified_routes(self) -> List[RailRoute]:
        return [r for root in self._roots.values()
                for r in root.routes.values() if r.bank_route_verified]
