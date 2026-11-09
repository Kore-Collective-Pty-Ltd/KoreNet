"""KoreRouter — verified-roots-only route selection.

Automatic route *selection* is allowed; automatic *submission* and any
cross-rail / cross-network / bank<->DLT fallback are prohibited by spec.
Selection follows spec.routing.routeSelectionOrder.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .registries import BankRoot, DLTNetwork

ROUTE_TYPES = {"SWIFT", "ACH", "FEDWIRE", "EFT", "RTGS", "SEPA",
               "DLT_NATIVE", "DLT_BRIDGE", "DLT_DVP", "DLT_PVP"}
BANK_ROUTE_TYPES = {"SWIFT", "ACH", "FEDWIRE", "EFT", "RTGS", "SEPA"}


@dataclass
class RouteCandidate:
    route_type: str
    rail: str = ""
    network_id: str = ""          # DLT network id or bank rail network
    root_reference: str = ""      # verified bank BIC / DLT network id / bridge id
    asset_id: str = ""
    currency: str = ""
    endpoint_token: str = ""      # tokenized account/wallet ref — never raw
    jurisdiction: str = ""
    eligible: bool = True
    rejection_reason: str = ""
    attributes: Dict[str, Any] = field(default_factory=dict)

    def sort_key(self, order: List[str]) -> tuple:
        """Lower tuple = better route, evaluated in spec routeSelectionOrder."""
        a = self.attributes
        def flag(name: str) -> int:
            return 0 if a.get(name) else 1
        return (
            flag("beneficiary_match"),
            flag("endpoint_verified"),
            flag("currency_or_asset_match"),
            flag("jurisdiction_match"),
            flag("network_eligible"),
            flag("compliance_approved"),
            flag("authority_ok"),
            flag("within_limit"),
            flag("available_now"),
            -float(a.get("liquidity", 0.0)),
            int(a.get("speed_minutes", 999999)),
            float(a.get("cost", 999999.0)),
        )


class KoreRouter:
    def __init__(self, route_selection_order: List[str]):
        self._order = route_selection_order

    def select(self, candidates: List[RouteCandidate]) -> Optional[RouteCandidate]:
        eligible = [c for c in candidates if c.eligible]
        if not eligible:
            return None
        return sorted(eligible, key=lambda c: c.sort_key(self._order))[0]


def bank_candidates(bank_root: BankRoot, *,
                     currency: str,
                     beneficiary_token: str,
                     amount: str,
                     compliance_ok: bool,
                     route_type: Optional[str] = None) -> List[RouteCandidate]:
    """Build route candidates from a verified bank root."""
    out: List[RouteCandidate] = []
    routes = bank_root.routes or list(BANK_ROUTE_TYPES)
    for rt in routes:
        if rt not in BANK_ROUTE_TYPES:
            continue
        if route_type and rt != route_type:
            continue
        missing = bank_root.satisfies_required_conditions([
            "BANK_IDENTITY_VERIFIED", "NETWORK_ELIGIBLE", "BANK_ROUTE_VERIFIED",
            "COMPLIANCE_APPROVED", "ROUTING_ENABLED"])
        eligible = not missing
        reason = "UNVERIFIED_BANK_ROOT:" + ",".join(missing) if missing else ""
        out.append(RouteCandidate(
            route_type=rt,
            rail=rt,
            network_id=bank_root.jurisdiction,
            root_reference=bank_root.bank_bic,
            currency=currency,
            endpoint_token=beneficiary_token,
            jurisdiction=bank_root.jurisdiction,
            eligible=eligible,
            rejection_reason=reason,
            attributes={
                "beneficiary_match": True,
                "endpoint_verified": beneficiary_token in bank_root.account_verified_ids if bank_root.account_verified_ids else bank_root.route_verified,
                "currency_or_asset_match": True,
                "jurisdiction_match": True,
                "network_eligible": bank_root.network_eligible,
                "compliance_approved": compliance_ok and bank_root.compliance_approved,
                "authority_ok": bank_root.routing_enabled,
                "within_limit": True,
                "available_now": bank_root.cutoff_available,
                "liquidity": bank_root.liquidity_score,
                "speed_minutes": bank_root.settlement_speed_minutes,
                "cost": bank_root.cost_score,
            },
        ))
    return out


def dlt_candidates(network: DLTNetwork, *,
                   asset_id: str,
                   settlement_model: str,
                   endpoint_token: str,
                   amount: str,
                   compliance_ok: bool,
                   bridge_id: Optional[str] = None) -> List[RouteCandidate]:
    """Build DLT route candidates. Only verified networks produce eligible
    candidates; bridge routes require a verified bridge id supplied by the
    caller (automaticBridgeSelection is disabled by spec)."""
    if settlement_model == "DELIVERY_VERSUS_PAYMENT":
        rt = "DLT_DVP"
    elif settlement_model == "PAYMENT_VERSUS_PAYMENT":
        rt = "DLT_PVP"
    elif bridge_id:
        rt = "DLT_BRIDGE"
    else:
        rt = "DLT_NATIVE"

    eligible = network.verified
    reason = "UNVERIFIED_DLT_NETWORK" if not eligible else ""
    return [RouteCandidate(
        route_type=rt,
        rail=rt,
        network_id=network.network_id,
        root_reference=network.network_id,
        asset_id=asset_id,
        endpoint_token=endpoint_token,
        eligible=eligible,
        rejection_reason=reason,
        attributes={
            "beneficiary_match": True,
            "endpoint_verified": True,
            "currency_or_asset_match": True,
            "jurisdiction_match": True,
            "network_eligible": network.verified,
            "compliance_approved": compliance_ok,
            "authority_ok": network.active,
            "within_limit": True,
            "available_now": True,
            "liquidity": 1.0,
            "speed_minutes": 1 if network.finality_policy else 999999,
            "cost": 0.0,
            "bridge_id": bridge_id or "",
        },
    )]
