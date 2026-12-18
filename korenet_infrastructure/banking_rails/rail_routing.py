"""Canonical payment-rail routing matrix (currency- and restriction-aware).

Selects the correct settlement rail/scheme from (source country, destination
country, amount, currency, urgency), honouring each rail's individual
restrictions (eligible currency + per-transaction cap) and escalating to the
next eligible rail when a cap is exceeded. Cross-currency or out-of-scheme
payments fall back to SWIFT MX (ISO 20022 pacs.008).

Policy + scheme limits (env-overridable; defaults are the documented scheme
caps, not invented values):

  South Africa (ZAR):
    - < R5,000,000            -> RTC (PASA real-time clearing, node-desk crossed)
    - >= R5,000,000 / urgent  -> SAMOS RTGS
    (PayShap currently disabled; cap R3,000 when re-enabled)
  United States (USD):
    - <= $1,000,000 standard  -> ACH (same-day cap $1m)
    - > $1,000,000 / urgent   -> Fedwire (RTGS, uncapped); CHIPS large-value alt
  Canada (CAD):
    - standard                -> ACSS (Interac e-Transfer alt when <= $25,000)
    - high-value / urgent     -> Lynx (RTGS)
  Europe (EUR, within Europe):
    - <= EUR 100,000 standard -> SEPA Instant (SCT Inst cap EUR 100k)
    - <= EUR 999,999,999.99   -> SEPA Credit Transfer
    - high-value / urgent     -> TARGET2 (RTGS)
  United Kingdom (GBP):
    - <= GBP 1,000,000        -> Faster Payments (FPS cap GBP 1m)
    - > GBP 1,000,000 / urgent-> CHAPS (RTGS)  (TARGET2 is EUR-only, not for GBP)
    - UK <-> Europe in EUR    -> SEPA
  Any cross-currency / other cross-border -> SWIFT MX (ISO 20022 pacs.008)

Pure, deterministic selection layer. It does NOT execute payments - connectors /
dispatcher execute and stay fail-closed.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import List, Optional

from .base import BankingRailType


def _dec_env(name: str, default: str) -> Decimal:
    raw = os.environ.get(name, "").strip()
    try:
        return Decimal(raw) if raw else Decimal(default)
    except (InvalidOperation, ValueError):
        return Decimal(default)


# Scheme caps / thresholds (documented scheme limits; env-overridable).
ZA_RTGS_THRESHOLD = _dec_env("RAIL_ZA_RTGS_THRESHOLD", "5000000")  # RTC -> SAMOS
ZA_PAYSHAP_MAX = _dec_env("RAIL_ZA_PAYSHAP_MAX", "3000")  # PayShap (disabled)
US_ACH_MAX = _dec_env("RAIL_US_ACH_MAX", "1000000")  # same-day ACH per-tx
CA_INTERAC_MAX = _dec_env("RAIL_CA_INTERAC_MAX", "25000")  # Interac e-Transfer
EU_SEPA_INST_MAX = _dec_env("RAIL_EU_SEPA_INST_MAX", "100000")  # SCT Inst cap
EU_SEPA_SCT_MAX = _dec_env("RAIL_EU_SEPA_SCT_MAX", "999999999.99")
UK_FPS_MAX = _dec_env("RAIL_UK_FPS_MAX", "1000000")  # Faster Payments per-tx

_USA = {"US", "USA"}
_CANADA = {"CA", "CAN"}
_NORTH_AMERICA = _USA | _CANADA
_UK = {"GB", "UK", "GBR"}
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


# ?? Per-rail restriction registry ????????????????????????????????????????????
@dataclass(frozen=True)
class RailRestriction:
    currencies: Optional[frozenset]  # None = any currency
    max_amount: Optional[Decimal]  # per-tx cap; None = uncapped
    domestic_only: bool
    note: str = ""


RAIL_RESTRICTIONS = {
    # South Africa
    BankingRailType.RTC: RailRestriction(
        frozenset({"ZAR"}), ZA_RTGS_THRESHOLD, True, "BankservAfrica RTC, sub-R5m"
    ),
    BankingRailType.PAYSHAP: RailRestriction(
        frozenset({"ZAR"}), ZA_PAYSHAP_MAX, True, "PayShap low-value instant (disabled)"
    ),
    BankingRailType.SAMOS_RTGS: RailRestriction(
        frozenset({"ZAR"}), None, True, "SARB SAMOS RTGS, high-value"
    ),
    BankingRailType.PASA_EFT: RailRestriction(
        frozenset({"ZAR"}), None, True, "PASA EFT batch"
    ),
    BankingRailType.PASA_EFT_SAMEDAY: RailRestriction(
        frozenset({"ZAR"}), None, True, "PASA same-day EFT"
    ),
    # United States
    BankingRailType.ACH: RailRestriction(
        frozenset({"USD"}), US_ACH_MAX, True, "ACH same-day cap $1m"
    ),
    BankingRailType.FEDWIRE: RailRestriction(
        frozenset({"USD"}), None, True, "Fedwire RTGS"
    ),
    BankingRailType.CHIPS: RailRestriction(
        frozenset({"USD"}), None, True, "CHIPS large-value"
    ),
    # Canada
    BankingRailType.INTERAC: RailRestriction(
        frozenset({"CAD"}), CA_INTERAC_MAX, True, "Interac e-Transfer"
    ),
    BankingRailType.ACSS: RailRestriction(
        frozenset({"CAD"}), None, True, "ACSS retail clearing"
    ),
    BankingRailType.LYNX: RailRestriction(
        frozenset({"CAD"}), None, True, "Bank of Canada Lynx RTGS"
    ),
    # Europe
    BankingRailType.SEPA_INST: RailRestriction(
        frozenset({"EUR"}), EU_SEPA_INST_MAX, True, "SEPA Instant, EUR 100k cap"
    ),
    BankingRailType.SEPA_SCT: RailRestriction(
        frozenset({"EUR"}), EU_SEPA_SCT_MAX, True, "SEPA Credit Transfer"
    ),
    BankingRailType.TARGET2: RailRestriction(
        frozenset({"EUR"}), None, True, "TARGET2 RTGS, EUR only"
    ),
    # United Kingdom
    BankingRailType.FPS: RailRestriction(
        frozenset({"GBP"}), UK_FPS_MAX, True, "Faster Payments, GBP 1m cap"
    ),
    BankingRailType.BACS: RailRestriction(frozenset({"GBP"}), None, True, "Bacs batch"),
    BankingRailType.CHAPS: RailRestriction(
        frozenset({"GBP"}), None, True, "CHAPS RTGS, GBP only"
    ),
    # International (cross-border, any currency)
    BankingRailType.SWIFT_PACS008: RailRestriction(
        None, None, False, "SWIFT MX (ISO 20022 pacs.008)"
    ),
    BankingRailType.SWIFT_GPI: RailRestriction(None, None, False, "SWIFT gpi"),
    BankingRailType.SWIFT_MT103: RailRestriction(None, None, False, "SWIFT MT103"),
}


def rail_restriction(rail: BankingRailType) -> Optional[RailRestriction]:
    return RAIL_RESTRICTIONS.get(rail)


def rail_allows(rail: BankingRailType, amount: Decimal, currency: str) -> bool:
    """True if a rail accepts the given amount + currency per its restrictions."""
    r = RAIL_RESTRICTIONS.get(rail)
    if r is None:
        return True  # unknown rail -> no recorded restriction
    cur = (currency or "").strip().upper()
    if r.currencies is not None and cur and cur not in r.currencies:
        return False
    if r.max_amount is not None and amount > r.max_amount:
        return False
    return True


# PASA clearing-family rails -> crossed at the PASA node desk when SA domestic.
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


def _default_currency(country: str) -> str:
    cc = (country or "").strip().upper()
    if cc in _ZA:
        return "ZAR"
    if cc in _USA:
        return "USD"
    if cc in _CANADA:
        return "CAD"
    if cc in _UK:
        return "GBP"
    if cc in _EUROPE:
        return "EUR"
    return ""


def _is_high_value(urgency: str, high_value: bool) -> bool:
    return high_value or (urgency or "").strip().lower() in _URGENT


def _swift_mx(reason: str) -> RailRoute:
    return RailRoute(
        primary=BankingRailType.SWIFT_PACS008,
        alternatives=[BankingRailType.SWIFT_GPI, BankingRailType.SWIFT_MT103],
        domestic=False,
        scope="cross-border",
        rationale=reason,
    )


def _route_za(amt: Decimal, hv: bool) -> RailRoute:
    if amt >= ZA_RTGS_THRESHOLD or hv:
        return RailRoute(
            primary=BankingRailType.SAMOS_RTGS,
            alternatives=[BankingRailType.SWIFT_PACS008],
            domestic=True,
            scope="domestic",
            rationale=f"ZA domestic >= R{ZA_RTGS_THRESHOLD} or urgent -> SAMOS RTGS.",
        )
    return RailRoute(
        primary=BankingRailType.RTC,
        alternatives=[BankingRailType.PASA_EFT_SAMEDAY],
        domestic=True,
        scope="domestic",
        rationale=(
            f"ZA domestic < R{ZA_RTGS_THRESHOLD} -> PASA/RTC real-time clearing, "
            "crossed at the PASA node desk."
        ),
        node_desk_crossing=True,
        crossing_type="INTER_BANK",
    )


def _route_us(amt: Decimal, hv: bool) -> RailRoute:
    if hv or amt > US_ACH_MAX:
        return RailRoute(
            primary=BankingRailType.FEDWIRE,
            alternatives=[BankingRailType.CHIPS],
            domestic=True,
            scope="domestic",
            rationale=(
                f"US domestic high-value/urgent or > ${US_ACH_MAX} -> Fedwire (RTGS)."
            ),
        )
    return RailRoute(
        primary=BankingRailType.ACH,
        alternatives=[BankingRailType.FEDWIRE],
        domestic=True,
        scope="domestic",
        rationale=f"US domestic <= ${US_ACH_MAX} -> ACH.",
    )


def _route_ca(amt: Decimal, hv: bool) -> RailRoute:
    if hv:
        return RailRoute(
            primary=BankingRailType.LYNX,
            alternatives=[BankingRailType.ACSS],
            domestic=True,
            scope="domestic",
            rationale="CA domestic high-value/urgent -> Lynx (RTGS).",
        )
    alts = [BankingRailType.LYNX]
    if amt <= CA_INTERAC_MAX:
        alts = [BankingRailType.INTERAC, BankingRailType.LYNX]
    return RailRoute(
        primary=BankingRailType.ACSS,
        alternatives=alts,
        domestic=True,
        scope="domestic",
        rationale=(
            f"CA domestic standard -> ACSS"
            + (
                f" (Interac e-Transfer alt <= ${CA_INTERAC_MAX})"
                if amt <= CA_INTERAC_MAX
                else ""
            )
            + "."
        ),
    )


def _route_eu(amt: Decimal, hv: bool, domestic: bool) -> RailRoute:
    if hv:
        return RailRoute(
            primary=BankingRailType.TARGET2,
            alternatives=[BankingRailType.SEPA_SCT],
            domestic=domestic,
            scope="intra-europe",
            rationale="Within Europe high-value/urgent -> TARGET2 (RTGS).",
        )
    if amt <= EU_SEPA_INST_MAX:
        return RailRoute(
            primary=BankingRailType.SEPA_INST,
            alternatives=[BankingRailType.SEPA_SCT, BankingRailType.TARGET2],
            domestic=domestic,
            scope="intra-europe",
            rationale=f"Within Europe <= EUR{EU_SEPA_INST_MAX} -> SEPA Instant.",
        )
    if amt <= EU_SEPA_SCT_MAX:
        return RailRoute(
            primary=BankingRailType.SEPA_SCT,
            alternatives=[BankingRailType.TARGET2],
            domestic=domestic,
            scope="intra-europe",
            rationale="Within Europe -> SEPA Credit Transfer.",
        )
    return RailRoute(
        primary=BankingRailType.TARGET2,
        alternatives=[BankingRailType.SEPA_SCT],
        domestic=domestic,
        scope="intra-europe",
        rationale="Within Europe above SEPA cap -> TARGET2 (RTGS).",
    )


def _route_uk_gbp(amt: Decimal, hv: bool) -> RailRoute:
    if hv or amt > UK_FPS_MAX:
        return RailRoute(
            primary=BankingRailType.CHAPS,
            alternatives=[BankingRailType.FPS],
            domestic=True,
            scope="domestic",
            rationale=(
                f"UK domestic high-value/urgent or > GBP{UK_FPS_MAX} -> CHAPS (RTGS)."
            ),
        )
    return RailRoute(
        primary=BankingRailType.FPS,
        alternatives=[BankingRailType.CHAPS, BankingRailType.BACS],
        domestic=True,
        scope="domestic",
        rationale=f"UK domestic <= GBP{UK_FPS_MAX} -> Faster Payments (FPS).",
    )


def select_rail(
    *,
    source_country: str,
    dest_country: str,
    amount,
    currency: Optional[str] = None,
    urgency: str = "standard",
    high_value: bool = False,
) -> RailRoute:
    """Return the canonical rail route, honouring per-rail currency + caps.

    Raises ``ValueError`` for invalid input (missing countries / non-positive
    amount) so callers fail closed rather than mis-route.
    """
    if not source_country or not dest_country:
        raise ValueError("source_country and dest_country are required")
    try:
        amt = amount if isinstance(amount, Decimal) else Decimal(str(amount))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"invalid amount: {amount!r}") from exc
    if amt <= 0:
        raise ValueError("amount must be positive")

    s = _region(source_country)
    d = _region(dest_country)
    same_country = source_country.strip().upper() == dest_country.strip().upper()
    hv = _is_high_value(urgency, high_value)
    cur = (currency or "").strip().upper() or _default_currency(source_country)

    # South Africa domestic (ZAR scheme only).
    if s == "ZA" and d == "ZA":
        if cur != "ZAR":
            return _swift_mx("ZA domestic in non-ZAR currency -> SWIFT MX (forex).")
        return _route_za(amt, hv)

    # North America domestic (same country; US and Canada native rails).
    if s == "NA" and d == "NA" and same_country:
        src_cc = source_country.strip().upper()
        if src_cc in _CANADA:
            if cur != "CAD":
                return _swift_mx("CA domestic in non-CAD currency -> SWIFT MX (forex).")
            return _route_ca(amt, hv)
        if cur != "USD":
            return _swift_mx("US domestic in non-USD currency -> SWIFT MX (forex).")
        return _route_us(amt, hv)

    # Europe (within Europe: EU<->EU, UK<->EU, EU<->UK, UK<->UK).
    europe = {"EU", "UK"}
    if s in europe and d in europe:
        if cur == "EUR":
            return _route_eu(amt, hv, domestic=(s == d))
        if s == "UK" and d == "UK" and cur == "GBP":
            return _route_uk_gbp(amt, hv)
        # e.g. GBP UK->EU, or any other currency within Europe -> cross-currency.
        return _swift_mx(
            "Within-Europe payment outside the EUR/GBP domestic scheme -> SWIFT MX."
        )

    # Everything else is cross-border.
    return _swift_mx("Cross-border payment routed via SWIFT MX (ISO 20022 pacs.008).")


def country_from_bic(bic: str) -> str:
    """ISO country code from a SWIFT BIC (positions 5-6), or "" if undeterminable."""
    b = (bic or "").strip().upper()
    return b[4:6] if len(b) >= 6 else ""


def recommend_rail_for_request(request) -> RailRoute:
    """Recommend a rail for a PaymentRequest by deriving countries from BICs.

    Fail-closed: raises ``ValueError`` if neither BIC yields a country.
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

    Precedence: explicit override -> canonical policy when the caller left the
    default PASA_EFT and the source is non-SA -> existing rail_type (ZA default
    is left for the SA connector to refine). Never raises.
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

    Returns ``{BankingRailType: [request, ...]}``; unroutable requests go under
    the ``None`` key so callers can fail them closed.
    """
    groups: dict = {}
    for req in requests:
        try:
            key = recommend_rail_for_request(req).primary
        except Exception:  # noqa: BLE001 - unroutable -> None bucket
            key = None
        groups.setdefault(key, []).append(req)
    return groups
