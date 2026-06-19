"""Canonical payment-rail routing matrix.

Selects the correct settlement rail/scheme from (source country, destination
country, amount, urgency), per the KoreNet sovereign routing policy:

  South Africa (ZAR domestic):
    - < R5,000,000            -> RTC (PASA real-time clearing)
    - >= R5,000,000 / urgent  -> SAMOS RTGS   (or SWIFT MX cross-border)
  United States / Canada (domestic):
    - standard                -> ACH
    - high-value / urgent     -> FEDWIRE
    - cross-border            -> SWIFT MX (ISO 20022 pacs.008)
  Europe (within Europe, incl. cross-country):
    - standard                -> SEPA (SCT / Instant)
    - high-value / urgent     -> TARGET2
  United Kingdom:
    - within UK standard      -> Faster Payments (FPS)
    - within UK high-value    -> TARGET2  (CHAPS is the domestic RTGS alternative)
    - UK <-> Europe           -> SEPA (TARGET2 high-value option)
  Any other cross-border      -> SWIFT MX (ISO 20022 pacs.008)

This is a pure, deterministic selection layer. It does NOT execute payments -
the rail connectors / dispatcher remain responsible for execution and stay
fail-closed. Only the one explicit numeric threshold from policy (ZA R5m) is
hard-coded; other "high-value" decisions are driven by the caller's
``urgency``/``high_value`` inputs rather than guessed amounts.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional

from .base import BankingRailType

# Policy-given numeric thresholds (South Africa).
ZA_RTGS_THRESHOLD = Decimal("5000000")  # >= R5m -> SAMOS RTGS
ZA_PAYSHAP_MAX = Decimal("3000")  # < R3,000 -> PayShap (low-value instant)

_USA = {"US", "USA"}
_CANADA = {"CA", "CAN"}
_NORTH_AMERICA = _USA | _CANADA
_UK = {"GB", "UK", "GBR"}
# SEPA / "within Europe" zone (euro + non-euro SEPA members), excluding the UK
# which is handled separately for its Faster Payments option.
_EUROPE = {
    "AT",
    "BE",
    "BG",
    "HR",
    "CY",
    "CZ",
    "DK",
    "EE",
    "FI",
    "FR",
    "DE",
    "GR",
    "HU",
    "IE",
    "IT",
    "LV",
    "LT",
    "LU",
    "MT",
    "NL",
    "PL",
    "PT",
    "RO",
    "SK",
    "SI",
    "ES",
    "SE",
    "NO",
    "IS",
    "LI",
    "CH",
}
_ZA = {"ZA", "ZAF"}

_URGENT = {"urgent", "express", "high", "rtgs", "priority"}


# PASA clearing-family rails. When the payment is South-African domestic these
# MUST be crossed at the PASA node desk (per sovereign policy / the canonical
# emergency_payroll_rails "PASA node crossing"); SAMOS RTGS settles at SARB and
# is not a node-desk crossing.
PASA_RAILS = frozenset(
    {
        BankingRailType.PAYSHAP,
        BankingRailType.RTC,
        BankingRailType.PASA_EFT,
        BankingRailType.PASA_EFT_SAMEDAY,
    }
)


def requires_node_desk_crossing(
    rail: BankingRailType, source_country: str = "ZA"
) -> bool:
    """True if a rail must be crossed at the PASA node desk (SA domestic only)."""
    return (source_country or "").strip().upper() in _ZA and rail in PASA_RAILS


@dataclass
class RailRoute:
    primary: BankingRailType
    alternatives: List[BankingRailType] = field(default_factory=list)
    domestic: bool = False
    scope: str = ""  # "domestic" | "intra-europe" | "cross-border"
    rationale: str = ""
    node_desk_crossing: bool = False
    crossing_type: str = ""  # e.g. "INTER_BANK" | "HUB_TO_CORRIDOR"

    def to_dict(self) -> dict:
        return {
            "primary": self.primary.value,
            "alternatives": [a.value for a in self.alternatives],
            "domestic": self.domestic,
            "scope": self.scope,
            "rationale": self.rationale,
            "nodeDeskCrossing": self.node_desk_crossing,
            "crossingType": self.crossing_type,
        }


def _region(country: str) -> str:
    c = (country or "").strip().upper()
    if c in _ZA:
        return "ZA"
    if c in _NORTH_AMERICA:
        return "NA"
    if c in _UK:
        return "UK"
    if c in _EUROPE:
        return "EU"
    return "OTHER"


def _is_high_value(amount: Decimal, urgency: str, high_value: bool) -> bool:
    return high_value or (urgency or "").strip().lower() in _URGENT


def select_rail(
    *,
    source_country: str,
    dest_country: str,
    amount,
    currency: Optional[str] = None,
    urgency: str = "standard",
    high_value: bool = False,
) -> RailRoute:
    """Return the canonical rail route for a payment. Deterministic, fail-closed.

    Raises ``ValueError`` for invalid input (missing countries / non-positive
    amount) so callers fail closed rather than mis-route.
    """
    if not source_country or not dest_country:
        raise ValueError("source_country and dest_country are required")
    try:
        amt = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    except Exception as exc:  # noqa: BLE001
        raise ValueError(f"invalid amount: {amount!r}") from exc
    if amt <= 0:
        raise ValueError("amount must be positive")

    s = _region(source_country)
    d = _region(dest_country)
    same_country = source_country.strip().upper() == dest_country.strip().upper()
    hv = _is_high_value(amt, urgency, high_value)

    swift_mx = RailRoute(
        primary=BankingRailType.SWIFT_PACS008,
        alternatives=[BankingRailType.SWIFT_GPI, BankingRailType.SWIFT_MT103],
        domestic=False,
        scope="cross-border",
        rationale="Cross-border payment routed via SWIFT MX (ISO 20022 pacs.008).",
    )

    # --- South Africa --------------------------------------------------------
    if s == "ZA" and d == "ZA":
        if amt < ZA_PAYSHAP_MAX:
            return RailRoute(
                primary=BankingRailType.PAYSHAP,
                alternatives=[BankingRailType.RTC],
                domestic=True,
                scope="domestic",
                rationale=(
                    f"ZA domestic < R{ZA_PAYSHAP_MAX} -> PayShap (low-value instant), "
                    "crossed at the PASA node desk."
                ),
                node_desk_crossing=True,
                crossing_type="INTER_BANK",
            )
        if amt >= ZA_RTGS_THRESHOLD or hv:
            return RailRoute(
                primary=BankingRailType.SAMOS_RTGS,
                alternatives=[BankingRailType.SWIFT_PACS008],
                domestic=True,
                scope="domestic",
                rationale=(
                    f"ZA domestic >= R{ZA_RTGS_THRESHOLD} or urgent -> SAMOS RTGS."
                ),
            )
        return RailRoute(
            primary=BankingRailType.RTC,
            alternatives=[
                BankingRailType.PASA_EFT_SAMEDAY,
                BankingRailType.PAYSHAP,
            ],
            domestic=True,
            scope="domestic",
            rationale=(
                f"ZA domestic R{ZA_PAYSHAP_MAX}-R{ZA_RTGS_THRESHOLD} "
                "-> PASA/RTC real-time clearing, crossed at the PASA node desk."
            ),
            node_desk_crossing=True,
            crossing_type="INTER_BANK",
        )

    # --- North America domestic (US and Canada use their own native rails) ---
    if s == "NA" and d == "NA" and same_country:
        src_cc = source_country.strip().upper()
        if src_cc in _CANADA:
            if hv:
                return RailRoute(
                    primary=BankingRailType.LYNX,
                    alternatives=[BankingRailType.INTERAC, BankingRailType.ACSS],
                    domestic=True,
                    scope="domestic",
                    rationale="CA domestic high-value/urgent -> Lynx (RTGS).",
                )
            return RailRoute(
                primary=BankingRailType.ACSS,
                alternatives=[BankingRailType.INTERAC, BankingRailType.LYNX],
                domestic=True,
                scope="domestic",
                rationale="CA domestic standard value -> ACSS (with Interac instant alt).",
            )
        # United States
        if hv:
            return RailRoute(
                primary=BankingRailType.FEDWIRE,
                alternatives=[BankingRailType.CHIPS],
                domestic=True,
                scope="domestic",
                rationale="US domestic high-value/urgent -> Fedwire (RTGS).",
            )
        return RailRoute(
            primary=BankingRailType.ACH,
            alternatives=[BankingRailType.FEDWIRE],
            domestic=True,
            scope="domestic",
            rationale="US domestic standard value -> ACH.",
        )

    # --- Europe (within Europe, incl. UK <-> EU and cross-country) ------------
    europe = {"EU", "UK"}
    if s in europe and d in europe:
        # UK -> UK has the Faster Payments option.
        if s == "UK" and d == "UK":
            if hv:
                return RailRoute(
                    primary=BankingRailType.TARGET2,
                    alternatives=[BankingRailType.CHAPS],
                    domestic=True,
                    scope="domestic",
                    rationale="UK domestic high-value/urgent -> TARGET2 (CHAPS alt).",
                )
            return RailRoute(
                primary=BankingRailType.FPS,
                alternatives=[BankingRailType.SEPA_INST, BankingRailType.BACS],
                domestic=True,
                scope="domestic",
                rationale="UK domestic standard -> Faster Payments (FPS).",
            )
        # EU<->EU, EU<->UK: within-Europe SEPA, TARGET2 for high value.
        if hv:
            return RailRoute(
                primary=BankingRailType.TARGET2,
                alternatives=[BankingRailType.SEPA_SCT],
                domestic=(s == d),
                scope="intra-europe",
                rationale="Within Europe high-value/urgent -> TARGET2.",
            )
        return RailRoute(
            primary=BankingRailType.SEPA_INST,
            alternatives=[BankingRailType.SEPA_SCT, BankingRailType.TARGET2],
            domestic=(s == d),
            scope="intra-europe",
            rationale="Within Europe (IBAN/SEPA) -> SEPA Instant/Credit Transfer.",
        )

    # --- Everything else is cross-border -> SWIFT MX -------------------------
    return swift_mx


def country_from_bic(bic: str) -> str:
    """ISO country code from a SWIFT BIC (positions 5-6), or "" if undeterminable."""
    b = (bic or "").strip().upper()
    return b[4:6] if len(b) >= 6 else ""


def recommend_rail_for_request(request) -> RailRoute:
    """Recommend a rail for a PaymentRequest by deriving countries from BICs.

    Fail-closed: raises ``ValueError`` if neither BIC yields a country (the
    dispatcher then cannot policy-route and must reject rather than mis-route).
    """
    src = country_from_bic(getattr(request, "sender_bic", ""))
    dst = country_from_bic(getattr(request, "beneficiary_bic", "")) or src
    if not src:
        src = dst
    if not src or not dst:
        raise ValueError(
            "Cannot derive source/destination country from BICs for rail routing"
        )
    return select_rail(
        source_country=src,
        dest_country=dst,
        amount=getattr(request, "amount", 0),
        currency=getattr(request, "currency", None),
        urgency=getattr(request, "urgency", "standard"),
    )


def resolve_dispatch_rail(request, rail_override=None) -> BankingRailType:
    """Decide the rail to dispatch on (non-breaking, fail-soft).

    Precedence:
      1. explicit ``rail_override`` -> use it.
      2. caller left the default ``PASA_EFT`` AND the source is NOT South African
         -> apply the canonical policy matrix (so international/US/CA/EU/UK
         payments are no longer mis-defaulted to a SA EFT rail).
      3. otherwise (incl. ZA default, which the SA connector refines correctly)
         -> keep ``request.rail_type``.

    Never raises: if the policy rail cannot be derived, the existing rail_type is
    retained and downstream validation decides.
    """
    if rail_override is not None:
        return rail_override
    current = getattr(request, "rail_type", None)
    if current == BankingRailType.PASA_EFT:
        src_cc = country_from_bic(getattr(request, "sender_bic", ""))
        if src_cc and src_cc not in ("ZA", "ZAF"):
            try:
                return recommend_rail_for_request(request).primary
            except Exception:  # noqa: BLE001 - fail-soft, keep default
                return current
    return current


def group_requests_by_rail(requests) -> "dict":
    """Group payment requests by their policy-selected primary rail.

    Returns ``{BankingRailType: [request, ...]}``. Requests whose rail cannot be
    determined are collected under the ``None`` key so callers can fail them
    closed rather than silently dropping or mis-routing them.
    """
    groups: dict = {}
    for req in requests:
        try:
            route = recommend_rail_for_request(req)
            key = route.primary
        except (ValueError, Exception):  # noqa: BLE001 - unroutable -> None bucket
            key = None
        groups.setdefault(key, []).append(req)
    return groups
