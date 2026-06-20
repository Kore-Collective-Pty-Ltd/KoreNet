"""Wave 3 tests: canonical payment-rail routing matrix.

Verifies the sovereign routing policy:
- ZA <R5m -> RTC; >=R5m / urgent -> SAMOS RTGS; cross-border -> SWIFT MX
- US/CA domestic -> ACH (standard) / Fedwire (high-value); int'l -> SWIFT MX
- Within Europe -> SEPA; high-value -> TARGET2
- UK domestic -> Faster Payments; high-value -> TARGET2; UK<->EU -> SEPA
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.base import BankingRailType
from korenet_infrastructure.banking_rails.rail_routing import select_rail


def _rail(**kw):
    return select_rail(**kw).primary


def test_za_domestic_under_5m_is_rtc():
    # PayShap is disabled for now: all sub-R5m ZA domestic value routes to RTC.
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=Decimal("2999"))
        == BankingRailType.RTC
    )
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=Decimal("4999999"))
        == BankingRailType.RTC
    )


def test_payshap_not_selected_for_now():
    for amt in (1, 100, 2999, 3000, 4_999_999):
        assert (
            _rail(source_country="ZA", dest_country="ZA", amount=amt)
            != BankingRailType.PAYSHAP
        )


def test_za_domestic_5m_or_over_is_samos_rtgs():
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=Decimal("5000000"))
        == BankingRailType.SAMOS_RTGS
    )
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=10000, urgency="urgent")
        == BankingRailType.SAMOS_RTGS
    )


def test_za_cross_border_is_swift_mx():
    assert (
        _rail(source_country="ZA", dest_country="GB", amount=1000)
        == BankingRailType.SWIFT_PACS008
    )


def test_us_domestic_standard_is_ach_high_value_is_fedwire():
    assert (
        _rail(source_country="US", dest_country="US", amount=1000)
        == BankingRailType.ACH
    )
    assert (
        _rail(source_country="US", dest_country="US", amount=1000, high_value=True)
        == BankingRailType.FEDWIRE
    )


def test_canada_domestic_uses_native_rails():
    # Standard -> ACSS; high-value/urgent -> Lynx (RTGS) - not US Fedwire/ACH.
    assert (
        _rail(source_country="CA", dest_country="CA", amount=1000)
        == BankingRailType.ACSS
    )
    assert (
        _rail(source_country="CA", dest_country="CA", amount=1000, high_value=True)
        == BankingRailType.LYNX
    )


def test_bic_country_derivation_and_recommend():
    from korenet_infrastructure.banking_rails.rail_routing import (
        country_from_bic,
        group_requests_by_rail,
        recommend_rail_for_request,
    )

    assert country_from_bic("SBZAZAJJ") == "ZA"  # Standard Bank ZA
    assert country_from_bic("CHASUS33") == "US"  # JPMorgan US
    assert country_from_bic("ROYCCAT2") == "CA"  # RBC Canada

    class _Req:
        def __init__(self, sb, bb, amt, cur="ZAR", urg="standard"):
            self.sender_bic = sb
            self.beneficiary_bic = bb
            self.amount = amt
            self.currency = cur
            self.urgency = urg

    # ZA domestic small -> RTC (PayShap disabled for now)
    r = recommend_rail_for_request(_Req("SBZAZAJJ", "FIRNZAJJ", 1000))
    assert r.primary == BankingRailType.RTC
    # CA domestic high-value -> Lynx
    r2 = recommend_rail_for_request(
        _Req("ROYCCAT2", "TDOMCATT", 1_000_000, "CAD", "urgent")
    )
    assert r2.primary == BankingRailType.LYNX
    # ZA -> US cross-border -> SWIFT MX
    r3 = recommend_rail_for_request(_Req("SBZAZAJJ", "CHASUS33", 5000, "USD"))
    assert r3.primary == BankingRailType.SWIFT_PACS008

    groups = group_requests_by_rail(
        [
            _Req("SBZAZAJJ", "FIRNZAJJ", 1000),  # RTC (PayShap disabled)
            _Req("SBZAZAJJ", "FIRNZAJJ", 10000),  # RTC
            _Req("SBZAZAJJ", "CHASUS33", 5000, "USD"),  # SWIFT MX
        ]
    )
    assert BankingRailType.RTC in groups and len(groups[BankingRailType.RTC]) == 2
    assert BankingRailType.SWIFT_PACS008 in groups
    assert BankingRailType.PAYSHAP not in groups


def test_us_to_canada_is_international_swift_mx():
    assert (
        _rail(source_country="US", dest_country="CA", amount=1000)
        == BankingRailType.SWIFT_PACS008
    )


def test_within_europe_is_sepa_high_value_target2():
    assert (
        _rail(source_country="DE", dest_country="FR", amount=1000)
        == BankingRailType.SEPA_INST
    )
    assert (
        _rail(source_country="DE", dest_country="FR", amount=1000, high_value=True)
        == BankingRailType.TARGET2
    )


def test_uk_domestic_is_faster_payments_high_value_chaps():
    # GBP RTGS is CHAPS (TARGET2 is EUR-only, not eligible for GBP).
    assert (
        _rail(source_country="GB", dest_country="GB", amount=1000)
        == BankingRailType.FPS
    )
    assert (
        _rail(source_country="GB", dest_country="GB", amount=1000, urgency="urgent")
        == BankingRailType.CHAPS
    )
    assert (
        _rail(source_country="GB", dest_country="GB", amount=Decimal("1000001"))
        == BankingRailType.CHAPS
    )


def test_uk_to_europe_in_eur_is_sepa():
    assert (
        _rail(source_country="GB", dest_country="DE", amount=1000, currency="EUR")
        == BankingRailType.SEPA_INST
    )


def test_currency_mismatch_and_caps():
    # GBP UK->EU is not SEPA-eligible (SEPA is EUR) -> SWIFT MX.
    assert (
        _rail(source_country="GB", dest_country="DE", amount=1000, currency="GBP")
        == BankingRailType.SWIFT_PACS008
    )
    # USD ZA domestic -> forex -> SWIFT MX.
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=1000, currency="USD")
        == BankingRailType.SWIFT_PACS008
    )
    # US ACH cap $1m -> above to Fedwire.
    assert (
        _rail(source_country="US", dest_country="US", amount=Decimal("1000000"))
        == BankingRailType.ACH
    )
    assert (
        _rail(source_country="US", dest_country="US", amount=Decimal("1000001"))
        == BankingRailType.FEDWIRE
    )
    # SEPA Instant cap EUR 100k -> above to SEPA Credit Transfer.
    assert (
        _rail(source_country="DE", dest_country="FR", amount=Decimal("100000"))
        == BankingRailType.SEPA_INST
    )
    assert (
        _rail(source_country="DE", dest_country="FR", amount=Decimal("100001"))
        == BankingRailType.SEPA_SCT
    )


def test_rail_allows_restrictions():
    from korenet_infrastructure.banking_rails.rail_routing import rail_allows

    assert rail_allows(BankingRailType.FPS, Decimal("1000000"), "GBP") is True
    assert rail_allows(BankingRailType.FPS, Decimal("1000001"), "GBP") is False
    assert rail_allows(BankingRailType.TARGET2, Decimal("1"), "GBP") is False
    assert rail_allows(BankingRailType.SEPA_INST, Decimal("100001"), "EUR") is False
    assert rail_allows(BankingRailType.INTERAC, Decimal("25001"), "CAD") is False
    assert rail_allows(BankingRailType.SWIFT_PACS008, Decimal("1e9"), "XAU") is True


def test_canada_interac_alt_only_within_cap():
    small = select_rail(source_country="CA", dest_country="CA", amount=Decimal("20000"))
    big = select_rail(source_country="CA", dest_country="CA", amount=Decimal("30000"))
    assert BankingRailType.INTERAC in small.alternatives
    assert BankingRailType.INTERAC not in big.alternatives


def test_europe_to_rest_of_world_is_swift_mx():
    assert (
        _rail(source_country="DE", dest_country="US", amount=1000)
        == BankingRailType.SWIFT_PACS008
    )


def test_invalid_inputs_fail_closed():
    with pytest.raises(ValueError):
        select_rail(source_country="", dest_country="ZA", amount=1000)
    with pytest.raises(ValueError):
        select_rail(source_country="ZA", dest_country="ZA", amount=0)


def test_resolve_dispatch_rail_autoroutes_non_sa_default():
    from korenet_infrastructure.banking_rails.rail_routing import resolve_dispatch_rail

    class _Req:
        def __init__(self, sb, bb, amt, cur="USD", urg="standard"):
            self.sender_bic = sb
            self.beneficiary_bic = bb
            self.amount = amt
            self.currency = cur
            self.urgency = urg
            self.rail_type = BankingRailType.PASA_EFT  # default (caller unset)

    # Explicit override always wins.
    assert (
        resolve_dispatch_rail(_Req("CHASUS33", "CHASUS33", 1000), BankingRailType.CHIPS)
        == BankingRailType.CHIPS
    )
    # US domestic default -> policy ACH (no longer mis-defaulted to PASA_EFT).
    assert (
        resolve_dispatch_rail(_Req("CHASUS33", "BOFAUS3N", 1000)) == BankingRailType.ACH
    )
    # US cross-border default -> SWIFT MX.
    assert (
        resolve_dispatch_rail(_Req("CHASUS33", "DEUTDEFF", 5000))
        == BankingRailType.SWIFT_PACS008
    )
    # ZA default is LEFT as PASA_EFT (SA connector refines it).
    za = _Req("SBZAZAJJ", "FIRNZAJJ", 1000, "ZAR")
    assert resolve_dispatch_rail(za) == BankingRailType.PASA_EFT
    # Caller's explicit non-default rail is preserved (no auto-route).
    explicit = _Req("CHASUS33", "BOFAUS3N", 1000)
    explicit.rail_type = BankingRailType.FEDWIRE
    assert resolve_dispatch_rail(explicit) == BankingRailType.FEDWIRE


def test_sa_pasa_rails_require_node_desk_crossing():
    from korenet_infrastructure.banking_rails.rail_routing import (
        requires_node_desk_crossing,
    )

    # RTC (SA domestic PASA family) crosses at the node desk.
    rtc_low = select_rail(source_country="ZA", dest_country="ZA", amount=2000)
    rtc = select_rail(source_country="ZA", dest_country="ZA", amount=10000)
    assert rtc_low.node_desk_crossing is True and rtc_low.crossing_type == "INTER_BANK"
    assert rtc.node_desk_crossing is True and rtc.crossing_type == "INTER_BANK"
    # SAMOS RTGS settles at SARB - not a PASA node-desk crossing.
    samos = select_rail(source_country="ZA", dest_country="ZA", amount=6_000_000)
    assert samos.node_desk_crossing is False

    # Helper: PASA family requires crossing in SA; non-PASA / non-SA does not.
    assert requires_node_desk_crossing(BankingRailType.PAYSHAP, "ZA") is True
    assert requires_node_desk_crossing(BankingRailType.RTC, "ZA") is True
    assert requires_node_desk_crossing(BankingRailType.PASA_EFT, "ZA") is True
    assert requires_node_desk_crossing(BankingRailType.SAMOS_RTGS, "ZA") is False
    assert requires_node_desk_crossing(BankingRailType.ACH, "US") is False
    # A PASA rail outside SA does not get an SA node-desk crossing.
    assert requires_node_desk_crossing(BankingRailType.PAYSHAP, "US") is False


def test_route_to_dict_has_rationale():
    route = select_rail(source_country="ZA", dest_country="ZA", amount=5000)
    d = route.to_dict()
    assert d["primary"] == "RTC" and d["scope"] == "domestic" and d["rationale"]
    assert d["nodeDeskCrossing"] is True and d["crossingType"] == "INTER_BANK"
