"""Tests for Reserve Pool."""

from decimal import Decimal

import pytest

from services.reserve_pool import ReservePool


def test_deposit_and_balance():
    pool = ReservePool()
    pool.deposit("fiat", Decimal("10_000_000"))
    pool.deposit("btc", Decimal("5_000_000"))

    status = pool.get_status()
    assert status["assets"]["fiat"]["balance"] == "10000000"
    assert status["assets"]["btc"]["balance"] == "5000000"


def test_withdrawal():
    pool = ReservePool()
    pool.deposit("gold", Decimal("1_000_000"))
    pool.withdraw("gold", Decimal("400_000"))

    status = pool.get_status()
    assert status["assets"]["gold"]["balance"] == "600000"


def test_withdrawal_exceeds_available():
    pool = ReservePool()
    pool.deposit("bonds", Decimal("100"))

    with pytest.raises(ValueError, match="insufficient"):
        pool.withdraw("bonds", Decimal("200"))


def test_lock_reduces_available():
    pool = ReservePool()
    pool.deposit("fiat", Decimal("1_000_000"))
    pool.lock_for_redemption("fiat", Decimal("600_000"))

    status = pool.get_status()
    assert status["assets"]["fiat"]["available"] == "400000"
    assert status["assets"]["fiat"]["locked"] == "600000"


def test_cannot_withdraw_locked():
    pool = ReservePool()
    pool.deposit("fiat", Decimal("1_000_000"))
    pool.lock_for_redemption("fiat", Decimal("800_000"))

    with pytest.raises(ValueError):
        pool.withdraw("fiat", Decimal("500_000"))  # Only 200K available
