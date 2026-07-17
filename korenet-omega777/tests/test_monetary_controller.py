"""Tests for Omega777 Monetary Controller."""

from decimal import Decimal

import pytest

from services.monetary_controller import MonetaryController, SupplyAction


def test_mint_backed_by_reserves():
    mc = MonetaryController()
    mc.deposit_reserves(Decimal("100_000_000"))
    event = mc.mint(Decimal("50_000_000"), nav=Decimal("1"), price=Decimal("1"))

    assert event.action == SupplyAction.MINT
    assert mc.circulating_supply == Decimal("50_000_000")
    assert mc.reserve_ratio == Decimal("2")  # 100M / 50M


def test_mint_rejected_without_reserves():
    mc = MonetaryController()
    mc.deposit_reserves(Decimal("10"))

    with pytest.raises(ValueError, match="reserve ratio"):
        mc.mint(Decimal("100"), nav=Decimal("1"), price=Decimal("1"))


def test_burn_reduces_supply():
    mc = MonetaryController()
    mc.deposit_reserves(Decimal("100"))
    mc.mint(Decimal("100"), nav=Decimal("1"), price=Decimal("1"))
    mc.burn(Decimal("30"), nav=Decimal("1"), price=Decimal("0.95"))

    assert mc.circulating_supply == Decimal("70")


def test_cannot_burn_more_than_supply():
    mc = MonetaryController()
    mc.deposit_reserves(Decimal("100"))
    mc.mint(Decimal("50"), nav=Decimal("1"), price=Decimal("1"))

    with pytest.raises(ValueError, match="cannot burn more"):
        mc.burn(Decimal("100"), nav=Decimal("1"), price=Decimal("1"))
