"""Tests for L.I.F.E. Bridge VALE_EXCHANGE lane, state machine, and exchange integration."""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional
from unittest.mock import MagicMock

import pytest

from korenet_infrastructure.bridges.life_bridge import (
    BridgeDirection,
    BridgeError,
    BridgeErrorCode,
    BridgeLane,
    BridgeRequest,
    ChainTx,
    LifeBridgeOrchestrator,
)
from korenet_infrastructure.bridges.life_bridge.config import load_config
from korenet_infrastructure.bridges.life_bridge.exchange import ValeExchangeExecutor
from korenet_infrastructure.bridges.life_bridge.lanes import select_lane
from korenet_infrastructure.bridges.life_bridge.models import BridgeTransferStatus
from korenet_infrastructure.bridges.life_bridge.state import BridgeStateStore

ETH_ADDR_A = "0x1111111111111111111111111111111111111111"
ETH_ADDR_B = "0x2222222222222222222222222222222222222222"
ORACLE_SIGNERS_JSON = (
    '{"attestor-1":"k1-secret-key-aaaa","attestor-2":"k2-secret-key-bbbb",'
    '"attestor-3":"k3-secret-key-cccc"}'
)


class _MockExchangeClient:
    def get_exchange_rates(self, base, quote, exchanges=None):
        return {
            "success": True,
            "bestAsk": "2500",
            "bestBid": "2490",
            "bestExchange": "kraken",
        }

    def get_kraken_balance(self, asset):
        return {"success": True, "availableBalance": "100"}

    def place_kraken_order(self, **kwargs):
        return {
            "success": True,
            "orderId": "KORD-TEST-001",
            "status": "SUBMITTED",
        }

    def get_kraken_order_status(self, order_id):
        return {
            "success": True,
            "orderId": order_id,
            "status": "CLOSED",
            "filledQuantity": "0.04",
            "averagePrice": "2500",
        }

    def withdraw_from_kraken(self, **kwargs):
        return {
            "success": True,
            "withdrawalId": "KWD-TEST-001",
            "txHash": "0x" + "f" * 64,
            "fee": "0.001",
            "status": "SUBMITTED",
        }

    def get_kraken_withdrawal_status(self, asset, ref):
        return {
            "success": True,
            "status": "SUCCESS",
            "txHash": "0x" + "f" * 64,
        }


class _InProcessChainExecutor:
    def lock_source(self, request, *, amount_wei, token):
        meta = request.metadata or {}
        if not meta.get("source_tx_hash") or meta.get("lockId") is None:
            raise BridgeError(
                BridgeErrorCode.ESCROW_LOCK_FAILED,
                "Source lock/burn evidence missing.",
            )
        return ChainTx(
            action="lock",
            chain_id=7777,
            tx_hash="0x" + "a" * 64,
            block_number=100,
            confirmations=20,
            evidence={"lockId": 1, "amountWei": amount_wei},
        )

    def execute_destination(self, request, *, amount_wei, source_tx):
        return ChainTx(
            action="mint",
            chain_id=1,
            tx_hash="0x" + "b" * 64,
            block_number=200,
            confirmations=20,
            evidence={"amountWei": amount_wei},
        )

    def confirmations(self, tx):
        return tx.confirmations


class _MockFinality:
    configured = True

    def wait_for_finality(self, tx_hash):
        return {
            "txHash": tx_hash,
            "blockNumber": 999,
            "confirmations": 20,
            "receipt": {"status": "0x1"},
        }


def _req(**kwargs) -> BridgeRequest:
    defaults = dict(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol="KUSDV2",
        amount=Decimal("100"),
        from_address=ETH_ADDR_A,
        to_address=ETH_ADDR_B,
        corridor="KORECHAIN-ETHEREUM",
        requested_lane=BridgeLane.VALE_EXCHANGE,
        metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1},
    )
    defaults.update(kwargs)
    return BridgeRequest(**defaults)


def _orch(monkeypatch, exchange_executor=None):
    from korenet_infrastructure.bridges.life_bridge.state import reset_state_store

    reset_state_store()
    monkeypatch.setenv("LIFE_BRIDGE_ORACLE_SIGNERS", ORACLE_SIGNERS_JSON)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("LIFE_BRIDGE_MIN_CONFIRMATIONS", "12")
    monkeypatch.setenv("LIFE_BRIDGE_VALE_EXCHANGE", "true")
    monkeypatch.setenv("EXCHANGE_LIQUIDITY_URL", "http://localhost:8080")
    cfg = load_config()
    if exchange_executor is None:
        ex = ValeExchangeExecutor(cfg, client=_MockExchangeClient())
        ex._finality = _MockFinality()
        exchange_executor = ex
    return LifeBridgeOrchestrator(
        cfg,
        chain_executor=_InProcessChainExecutor(),
        exchange_executor=exchange_executor,
    )


def test_lane_selects_vale_exchange(monkeypatch):
    monkeypatch.setenv("LIFE_BRIDGE_VALE_EXCHANGE", "true")
    cfg = load_config()
    asset = cfg.asset("KUSDV2")
    corridor = cfg.corridor_policy("KORECHAIN-ETHEREUM")
    req = _req()
    lane = select_lane(req, asset, corridor, cfg)
    assert lane == BridgeLane.VALE_EXCHANGE


def test_state_machine_rejects_invalid_transition():
    store = BridgeStateStore()
    req = _req()
    store.init_from_request(req, lane=BridgeLane.VALE_EXCHANGE)
    with pytest.raises(BridgeError) as ei:
        store.transition(req.transfer_id, BridgeTransferStatus.COMPLETED)
    assert ei.value.code == BridgeErrorCode.LAYER_GATE_VIOLATION


def test_vale_exchange_executor_quote_fail_closed():
    client = MagicMock()
    client.get_exchange_rates.return_value = {"success": False, "errorMessage": "down"}
    cfg = load_config()
    ex = ValeExchangeExecutor(cfg, client=client, state_store=BridgeStateStore())
    req = _req()
    store = BridgeStateStore()
    store.init_from_request(req, lane=BridgeLane.VALE_EXCHANGE)
    with pytest.raises(BridgeError) as ei:
        ex.quote_route(req)
    assert ei.value.code == BridgeErrorCode.EXCHANGE_ROUTE_FAILED


def test_vale_exchange_lane_settles(monkeypatch):
    orch = _orch(monkeypatch)
    receipt = orch.execute(_req())
    assert receipt.status == "SETTLED"
    assert receipt.lane == BridgeLane.VALE_EXCHANGE
    assert receipt.exchange_evidence
    assert receipt.transfer_record is not None
    assert receipt.transfer_record.settlement_status == BridgeTransferStatus.COMPLETED


def test_vale_exchange_insufficient_liquidity(monkeypatch):
    client = _MockExchangeClient()

    def _low_balance(asset):
        return {"success": True, "availableBalance": "0.0001"}

    client.get_kraken_balance = _low_balance
    cfg = load_config()
    ex = ValeExchangeExecutor(cfg, client=client, state_store=BridgeStateStore())
    req = _req()
    store = BridgeStateStore()
    store.init_from_request(req, lane=BridgeLane.VALE_EXCHANGE)
    with pytest.raises(BridgeError) as ei:
        ex.quote_route(req)
    assert ei.value.code == BridgeErrorCode.EXCHANGE_INSUFFICIENT_LIQUIDITY


def test_vale_exchange_withdrawal_rejection(monkeypatch):
    client = _MockExchangeClient()
    client.withdraw_from_kraken = lambda **kw: {
        "success": False,
        "errorMessage": "withdrawal rejected",
    }
    cfg = load_config()
    from korenet_infrastructure.bridges.life_bridge.state import get_state_store

    ex = ValeExchangeExecutor(cfg, client=client)
    ex._finality = _MockFinality()
    req = _req()
    store = get_state_store()
    store.init_from_request(req, lane=BridgeLane.VALE_EXCHANGE)
    store.transition(req.transfer_id, BridgeTransferStatus.AUTHENTICATED)
    store.transition(req.transfer_id, BridgeTransferStatus.AUTHORIZED)
    store.transition(req.transfer_id, BridgeTransferStatus.QUOTED)
    store.transition(req.transfer_id, BridgeTransferStatus.SOURCE_LOCK_PENDING)
    store.transition(req.transfer_id, BridgeTransferStatus.SOURCE_LOCKED)
    store.transition(req.transfer_id, BridgeTransferStatus.SETTLEMENT_PENDING)
    with pytest.raises(BridgeError) as ei:
        ex.execute(
            req,
            source_lock_tx=_InProcessChainExecutor().lock_source(
                req, amount_wei=10**18, token="0x"
            ),
        )
    assert ei.value.code == BridgeErrorCode.EXCHANGE_WITHDRAWAL_FAILED
