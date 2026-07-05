"""Tests for KoreSafe + Vale LifeBridge transfer orchestration."""

from __future__ import annotations

from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest

from korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer import (
    resolve_korechain_source_address,
    size_kusd_for_target_eth,
)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("EXCHANGE_LIQUIDITY_URL", "http://exchange-liquidity.test:8080")
    monkeypatch.setenv(
        "LIFE_BRIDGE_ORACLE_SIGNERS",
        '{"s1":"k1","s2":"k2","s3":"k3"}',
    )


def test_resolve_korechain_source_address_default():
    addr = resolve_korechain_source_address()
    assert addr.lower() == "0x5b73c48d5829f8454b4f7087535480b55ea1fc25"


def test_resolve_korechain_source_address_explicit():
    explicit = "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"
    assert resolve_korechain_source_address(explicit) == explicit


def test_size_kusd_for_target_eth():
    mock_client = MagicMock()
    mock_client.get_exchange_rates.return_value = {
        "success": True,
        "bestAsk": "2500",
    }
    with patch(
        "korenet_infrastructure.bridges.life_bridge.koresafe_vale_transfer.get_exchange_client",
        return_value=mock_client,
    ):
        sizing = size_kusd_for_target_eth(Decimal("100"), slippage_bps=0)
    assert sizing["targetEth"] == "100"
    assert Decimal(sizing["kusdAmount"]) == Decimal("250000")


def test_execute_koresafe_vale_dry_run(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge import koresafe_vale_transfer as mod

    monkeypatch.setenv("KORECHAIN_ESCROW_VAULT", "0x655354c01E6e1BC2EC2fdD8930d23611a57F2d85")
    monkeypatch.setenv("KORECHAIN_LOCK_MINT_BRIDGE", "0x71227fB374D6Ad79CcbC93769d305DA6aC737c7e")
    monkeypatch.setenv("KORE_RELAYER_SUBMITTER_KEY", "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80")
    monkeypatch.setenv("ALCHEMY_API_KEY", "test-alchemy-key")

    mock_client = MagicMock()
    mock_client.get_exchange_rates.return_value = {"success": True, "bestAsk": "3000"}
    monkeypatch.setattr(mod, "get_exchange_client", lambda: mock_client)
    monkeypatch.setattr(
        mod,
        "koresafe_health",
        lambda: {"success": True, "status": "ok"},
    )
    monkeypatch.setattr(
        mod,
        "create_wallet",
        lambda **kw: {
            "success": True,
            "walletId": "KORE-TEST-001",
            "koreId": "KOREID-test",
            "addresses": {"ETH": {"address": "0x1111111111111111111111111111111111111111"}},
        },
    )

    result = mod.execute_koresafe_vale_transfer(
        target_eth=Decimal("1"),
        from_address="0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266",
        correlation_id="TEST-CORR-1",
        dry_run=True,
    )
    assert result["success"] is True
    assert result["dryRun"] is True
    assert result["koreSafe"]["ethAddress"].startswith("0x")
    assert result["quote"]["lane"] == "VALE_EXCHANGE"
