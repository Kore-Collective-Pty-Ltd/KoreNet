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


def test_za_domestic_under_3000_is_payshap():
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=Decimal("2999"))
        == BankingRailType.PAYSHAP
    )


def test_za_domestic_3000_to_5m_is_rtc():
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=Decimal("3000"))
        == BankingRailType.RTC
    )
    assert (
        _rail(source_country="ZA", dest_country="ZA", amount=Decimal("4999999"))
        == BankingRailType.RTC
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


def test_canada_domestic_follows_na_policy():
    assert (
        _rail(source_country="CA", dest_country="CA", amount=1000)
        == BankingRailType.ACH
    )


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


def test_uk_domestic_is_faster_payments_high_value_target2():
    assert (
        _rail(source_country="GB", dest_country="GB", amount=1000)
        == BankingRailType.FPS
    )
    assert (
        _rail(source_country="GB", dest_country="GB", amount=1000, urgency="urgent")
        == BankingRailType.TARGET2
    )


def test_uk_to_europe_is_sepa():
    assert (
        _rail(source_country="GB", dest_country="DE", amount=1000)
        == BankingRailType.SEPA_INST
    )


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


def test_route_to_dict_has_rationale():
    route = select_rail(source_country="ZA", dest_country="ZA", amount=5000)
    d = route.to_dict()
    assert d["primary"] == "RTC" and d["scope"] == "domestic" and d["rationale"]
