"""Tests for the Reserve Feed — live NAV pipeline."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest

from services.nav_oracle import NAVOracle
from services.reserve_feed import KoreOracleClient, ReserveFeed, ReserveHoldings


class FakeOracleClient:
    def __init__(self, rates: dict[str, Decimal], fail: bool = False) -> None:
        self._rates = rates
        self._fail = fail

    async def fetch_rate(self, source: str, target: str) -> Decimal:
        if self._fail:
            raise RuntimeError("oracle unreachable")
        return self._rates[f"{source}/{target}"]


@pytest.fixture
def holdings() -> ReserveHoldings:
    return ReserveHoldings(
        fiat_usd=Decimal("15000000"),
        btc_qty=Decimal("10"),
        gold_oz=Decimal("100"),
        bond_value_usd=Decimal("5000000"),
        circulating_supply=Decimal("20000000"),
    )


def test_cycle_updates_nav(holdings: ReserveHoldings) -> None:
    nav_oracle = NAVOracle(staleness_threshold_s=30)
    client = FakeOracleClient({"BTC/USD": Decimal("100000"), "XAU/USD": Decimal("2500")})
    feed = ReserveFeed(nav_oracle, client, holdings)  # type: ignore[arg-type]

    asyncio.run(feed._cycle())

    # reserves = 15M fiat + 10*100k BTC + 100*2500 gold + 5M bonds = 21.25M
    assert nav_oracle.current_nav == Decimal("21250000") / Decimal("20000000")
    assert not nav_oracle.is_stale


def test_cycle_fail_closed_on_oracle_error(holdings: ReserveHoldings) -> None:
    nav_oracle = NAVOracle(staleness_threshold_s=30)
    client = FakeOracleClient({}, fail=True)
    feed = ReserveFeed(nav_oracle, client, holdings)  # type: ignore[arg-type]

    with pytest.raises(RuntimeError):
        asyncio.run(feed._cycle())

    # NAV untouched — default snapshot, stale path preserved
    assert nav_oracle.current_nav == Decimal("0")


def test_cycle_skips_without_supply() -> None:
    nav_oracle = NAVOracle(staleness_threshold_s=30)
    client = FakeOracleClient({"BTC/USD": Decimal("100000"), "XAU/USD": Decimal("2500")})
    zero_holdings = ReserveHoldings(
        fiat_usd=Decimal("0"),
        btc_qty=Decimal("0"),
        gold_oz=Decimal("0"),
        bond_value_usd=Decimal("0"),
        circulating_supply=Decimal("0"),
    )
    feed = ReserveFeed(nav_oracle, client, zero_holdings)  # type: ignore[arg-type]

    asyncio.run(feed._cycle())
    assert nav_oracle.current_nav == Decimal("0")


def test_jwt_headers_present() -> None:
    client = KoreOracleClient("http://oracle:8080", b"test-secret")
    headers = client._headers("corr-1")
    assert headers["x-correlation-id"] == "corr-1"
    token = headers["Authorization"].removeprefix("Bearer ")
    assert token.count(".") == 2


def test_jwt_token_cached() -> None:
    client = KoreOracleClient("http://oracle:8080", b"test-secret")
    assert client._mint_jwt() == client._mint_jwt()


def test_empty_jwt_secret_rejected() -> None:
    with pytest.raises(ValueError):
        KoreOracleClient("http://oracle:8080", b"")
