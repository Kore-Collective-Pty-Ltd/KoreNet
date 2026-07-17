"""Tests for Omega777 Config and Service Integration."""

from decimal import Decimal

from config import Omega777Config
from services.nav_oracle import NAVOracle, ReserveSnapshot
from services.monetary_controller import MonetaryController
from services.treasury_engine import TreasuryEngine
from services.arbitrage_engine import ArbitrageEngine
from services.liquidity_engine import LiquidityEngine
from services.routing_engine import SmartRoutingEngine
from services.execution_engine import ExecutionEngine
from services.corridor_engine import CorridorEngine
from services.sovereign_onboarding import SovereignOnboardingEngine, ContractType
from services.reserve_pool import ReservePool
from services.capital_engine import CapitalEngine, FeeSource
from services.risk_controller import RiskController
from services.global_bloc_expansion import GlobalBlocExpansion


def test_config_total_100m():
    """Verify capital allocation totals $100M."""
    config = Omega777Config()
    assert config.capital.total == Decimal("100_000_000")


def test_full_monetary_loop():
    """Integration test: Liquidity → Trade → Demand → Reserves → NAV ↑"""
    # Setup
    oracle = NAVOracle()
    monetary = MonetaryController()
    capital = CapitalEngine()
    reserve = ReservePool()

    # 1. Deposit reserves
    monetary.deposit_reserves(Decimal("100_000_000"))
    reserve.deposit("fiat", Decimal("40_000_000"))
    reserve.deposit("btc", Decimal("30_000_000"))
    reserve.deposit("gold", Decimal("15_000_000"))
    reserve.deposit("bonds", Decimal("15_000_000"))

    # 2. Update NAV
    oracle.update_reserves(ReserveSnapshot(
        fiat_reserves_usd=Decimal("40_000_000"),
        btc_value_usd=Decimal("30_000_000"),
        gold_value_usd=Decimal("15_000_000"),
        bond_value_usd=Decimal("15_000_000"),
        circulating_supply=Decimal("100_000_000"),
    ))
    assert oracle.current_nav == Decimal("1")

    # 3. Mint KUSDv2 backed by reserves
    monetary.mint(Decimal("100_000_000"), nav=Decimal("1"), price=Decimal("1"))
    assert monetary.circulating_supply == Decimal("100_000_000")
    assert monetary.reserve_ratio == Decimal("1")

    # 4. Record trading fees
    capital.record_fee(FeeSource.TRADING, Decimal("500_000"))
    capital.record_fee(FeeSource.SPREAD, Decimal("200_000"))

    # 5. Reinvest fees into reserves
    reinvested, operational = capital.process_reinvestment()
    assert reinvested > 0

    # 6. Deposit reinvested capital back as reserves
    monetary.deposit_reserves(reinvested)
    assert monetary.reserve_ratio > Decimal("1")  # NAV should grow


def test_corridor_to_bloc_flow():
    """Test corridor activation feeds into bloc expansion."""
    corridors = CorridorEngine()
    blocs = GlobalBlocExpansion()

    # Activate corridors
    corridors.activate_corridor("africa-gulf", Decimal("12_500_000"))
    corridors.activate_corridor("gulf-asia", Decimal("12_500_000"))

    # Record trades through corridors
    corridors.record_trade("africa-gulf", "africa_to_gulf", Decimal("5_000_000"))

    # Seed and activate blocs
    blocs.seed_bloc("bloc-1", Decimal("25_000_000"))
    blocs.activate_bloc("bloc-1")
    blocs.seed_bloc("bloc-2", Decimal("10_000_000"))
    blocs.activate_bloc("bloc-2")

    # Cross-bloc trade
    blocs.record_cross_bloc_trade("bloc-1", "bloc-2", Decimal("3_000_000"))

    status = blocs.get_expansion_status()
    assert Decimal(status["total_global_volume_usd"]) > Decimal("30_000_000")


def test_sovereign_onboarding_e2e():
    """Test full sovereign onboarding flow."""
    engine = SovereignOnboardingEngine()
    oracle = NAVOracle()

    # Set NAV
    oracle.update_reserves(ReserveSnapshot(
        fiat_reserves_usd=Decimal("100_000_000"),
        circulating_supply=Decimal("100_000_000"),
    ))

    # Onboard sovereign
    p = engine.initiate_onboarding("sov-1", "Republic of Wakanda", "Africa", ContractType.SCA, "fiat")
    engine.approve("sov-1")
    engine.record_deposit("sov-1", Decimal("20_000_000"))

    # Issue KUSDv2
    issued = engine.issue_kusdv2("sov-1", oracle.current_nav)
    assert issued == Decimal("20_000_000")  # At NAV=1, 20M deposit = 20M KUSDv2
