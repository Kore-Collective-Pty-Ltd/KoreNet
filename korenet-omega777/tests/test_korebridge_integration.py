"""Tests for KoreBridge ↔ Omega777 Cross-Integration."""

from decimal import Decimal

from services.nav_oracle import NAVOracle, ReserveSnapshot
from services.routing_engine import SmartRoutingEngine
from services.execution_engine import ExecutionEngine
from services.capital_engine import CapitalEngine, FeeSource
from services.risk_controller import RiskController
from services.liquidity_engine import LiquidityEngine
from integrations.korebridge_integration import (
    KoreBridgeCrossIntegration,
    BridgeTransferRequest,
    BridgeLiquidityStatus,
)


def _make_integration() -> KoreBridgeCrossIntegration:
    """Create a fully wired integration instance for testing."""
    nav = NAVOracle(staleness_threshold_s=300)
    nav.update_reserves(ReserveSnapshot(
        fiat_reserves_usd=Decimal("40_000_000"),
        btc_value_usd=Decimal("30_000_000"),
        gold_value_usd=Decimal("15_000_000"),
        bond_value_usd=Decimal("15_000_000"),
        circulating_supply=Decimal("100_000_000"),
    ))

    router = SmartRoutingEngine(max_slippage_bps=50)
    executor = ExecutionEngine(max_order_size_usd=Decimal("10_000_000"))
    capital = CapitalEngine()
    risk = RiskController()
    liquidity = LiquidityEngine()

    return KoreBridgeCrossIntegration(
        nav_oracle=nav,
        routing_engine=router,
        execution_engine=executor,
        capital_engine=capital,
        risk_controller=risk,
        liquidity_engine=liquidity,
    )


def test_bridge_transfer_success():
    integration = _make_integration()
    request = BridgeTransferRequest(
        source_chain="ethereum",
        dest_chain="polygon",
        asset="KUSDv2",
        amount=Decimal("1_000_000"),
        from_address="0xAAA",
        to_address="0xBBB",
        corridor="africa-gulf",
    )

    result = integration.execute_bridge_transfer(request)
    assert result.success
    assert result.nav_at_execution == Decimal("1")
    assert result.fees_usd == Decimal("1000")  # 10bps of 1M
    assert "OMEGA-BRIDGE" in result.transfer_id


def test_bridge_transfer_blocked_when_halted():
    integration = _make_integration()
    integration._risk._trigger_halt("test halt")

    request = BridgeTransferRequest(
        source_chain="ethereum",
        dest_chain="bsc",
        asset="KUSDv2",
        amount=Decimal("500_000"),
        from_address="0xAAA",
        to_address="0xBBB",
    )

    result = integration.execute_bridge_transfer(request)
    assert not result.success
    assert "halted" in result.error


def test_bridge_transfer_blocked_stale_nav():
    nav = NAVOracle(staleness_threshold_s=0)  # Always stale
    nav.update_reserves(ReserveSnapshot(
        fiat_reserves_usd=Decimal("100"),
        circulating_supply=Decimal("100"),
    ))

    integration = KoreBridgeCrossIntegration(
        nav_oracle=nav,
        routing_engine=SmartRoutingEngine(),
        execution_engine=ExecutionEngine(),
        capital_engine=CapitalEngine(),
        risk_controller=RiskController(),
        liquidity_engine=LiquidityEngine(),
    )

    request = BridgeTransferRequest("eth", "poly", "KUSDv2", Decimal("1000"), "0x1", "0x2")
    result = integration.execute_bridge_transfer(request)
    assert not result.success
    assert "stale" in result.error.lower()


def test_fee_recycling_through_bridge():
    integration = _make_integration()

    # Execute 3 transfers
    for i in range(3):
        request = BridgeTransferRequest(
            f"chain-{i}", "target", "KUSDv2", Decimal("2_000_000"), "0xA", "0xB"
        )
        integration.execute_bridge_transfer(request)

    status = integration.get_integration_status()
    assert status["bridge_transfers_executed"] == 3
    assert Decimal(status["bridge_volume_usd"]) == Decimal("6_000_000")
    # Fees should have been recorded (3 × 2M × 10bps = 6000)
    assert Decimal(status["capital_fees_from_bridge"]) == Decimal("6000")


def test_bridge_rebalance_detection():
    integration = _make_integration()

    bridges = [
        BridgeLiquidityStatus("bridge-eth-poly", Decimal("5_000_000"), Decimal("1_000_000"), ["eth", "poly"], True),
        BridgeLiquidityStatus("bridge-eth-bsc", Decimal("3_000_000"), Decimal("2_500_000"), ["eth", "bsc"], False),
    ]

    orders = integration.check_bridge_rebalance(bridges)
    assert len(orders) == 1
    assert orders[0]["bridge_id"] == "bridge-eth-poly"
