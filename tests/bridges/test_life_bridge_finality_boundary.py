"""Tests for the unified settlement boundary additions.

Two behaviours under test:

1. ISO 20022 endpoint separation — ``BridgeRequest`` accepts Creditor /
   CreditorAccount / CreditorBic / UltimateCreditor as fields distinct from
   the on-chain wallet addresses, and the durable ``BridgeTransferRecord``
   carries them through unchanged.

2. ``finality_bridge`` — a SETTLED bridge transfer is projected into the
   shared PaymentFinality state machine (Rail=CRYPTO, walked to
   INTERBANK_SETTLED) idempotently, and any projection failure is routed
   through ``emit_error_event`` instead of swallowed.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, List, Optional

import pytest

from korenet_infrastructure.bridges.life_bridge import (
    BridgeDirection,
    BridgeLane,
    BridgeRequest,
)
from korenet_infrastructure.bridges.life_bridge import finality_bridge
from korenet_infrastructure.bridges.life_bridge.models import (
    BridgeTransferStatus,
    OracleProof,
)
from korenet_infrastructure.bridges.life_bridge.state import BridgeStateStore

ETH_ADDR_A = "0x1111111111111111111111111111111111111111"
ETH_ADDR_B = "0x2222222222222222222222222222222222222222"

CREDITOR = {
    "creditorName": "Zola Taxi Pty Ltd",
    "creditorAccount": "4100000001",
    "creditorBic": "ABSAZAJJ",
    "ultimateCreditor": "Zola Holdings",
}


# ---------------------------------------------------------------------------
# ISO 20022 creditor endpoint separation


def test_from_payload_parses_creditor_fields():
    req = BridgeRequest.from_payload(
        {
            "direction": "KORECHAIN_TO_ETHEREUM",
            "asset": "KUSDV2",
            "amount": "25",
            "fromAddress": ETH_ADDR_A,
            "toAddress": ETH_ADDR_B,
            "corridor": "KORECHAIN-ETHEREUM",
            **CREDITOR,
        }
    )
    assert req.creditor_name == "Zola Taxi Pty Ltd"
    assert req.creditor_account == "4100000001"
    assert req.creditor_bic == "ABSAZAJJ"
    assert req.ultimate_creditor == "Zola Holdings"
    # A wallet address is never the creditor.
    assert req.creditor_account != req.to_address


def test_creditor_fields_default_empty():
    req = BridgeRequest.from_payload(
        {
            "direction": "KORECHAIN_TO_ETHEREUM",
            "asset": "KUSDV2",
            "amount": "25",
            "fromAddress": ETH_ADDR_A,
            "toAddress": ETH_ADDR_B,
            "corridor": "KORECHAIN-ETHEREUM",
        }
    )
    assert req.creditor_name == ""
    assert req.creditor_account == ""
    assert req.creditor_bic == ""
    assert req.ultimate_creditor == ""


def test_transfer_record_carries_creditor():
    store = BridgeStateStore()
    req = BridgeRequest(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol="KUSDV2",
        amount=Decimal("10"),
        from_address=ETH_ADDR_A,
        to_address=ETH_ADDR_B,
        corridor="KORECHAIN-ETHEREUM",
        creditor_name=CREDITOR["creditorName"],
        creditor_account=CREDITOR["creditorAccount"],
        creditor_bic=CREDITOR["creditorBic"],
        ultimate_creditor=CREDITOR["ultimateCreditor"],
    )
    record = store.init_from_request(req, lane=BridgeLane.LOCK_AND_MINT)
    assert record.creditor_name == "Zola Taxi Pty Ltd"
    assert record.creditor_bic == "ABSAZAJJ"
    out = record.to_dict()
    assert out["creditor"]["name"] == "Zola Taxi Pty Ltd"
    assert out["creditor"]["account"] == "4100000001"
    assert out["creditor"]["bic"] == "ABSAZAJJ"
    assert out["creditor"]["ultimateCreditor"] == "Zola Holdings"
    # Wallet endpoints remain transport fields, not creditor identity.
    assert out["recipient"] == ETH_ADDR_B
    assert out["destinationContractOrWallet"] == ETH_ADDR_B


# ---------------------------------------------------------------------------
# Finality-boundary projection


class _Tx:
    def __init__(self, tx_hash: str, action: str = "mint") -> None:
        self.tx_hash = tx_hash
        self.action = action
        self.confirmations = 20

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action,
            "txHash": self.tx_hash,
            "confirmations": self.confirmations,
        }


class _Receipt:
    status = "SETTLED"

    def __init__(self) -> None:
        self.transfer_id = "BRG-1"
        self.lane = BridgeLane.LOCK_AND_MINT
        self.asset_symbol = "KUSDV2"
        self.amount = Decimal("10")
        self.ledger_root = "root-1"
        self.chain_txs = [_Tx("0xsource"), _Tx("0xdest")]
        self.anchor_refs = ["anchor-1"]
        self.oracle_proof = OracleProof(
            quorum_met=True, quorum_required=2, quorum_size=3,
            agreed_value_hash="0xv", attestations=[],
        )


def _request() -> BridgeRequest:
    return BridgeRequest(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol="KUSDV2",
        amount=Decimal("10"),
        from_address=ETH_ADDR_A,
        to_address=ETH_ADDR_B,
        corridor="KORECHAIN-ETHEREUM",
        creditor_name=CREDITOR["creditorName"],
        creditor_account=CREDITOR["creditorAccount"],
        creditor_bic=CREDITOR["creditorBic"],
    )


def _calls(monkeypatch, states: List[Optional[str]]):
    """Stub _call; pop states off the list for each GET; record everything."""
    calls = []
    get_count = {"n": 0}

    def fake(method: str, path: str, body: Optional[Dict[str, Any]]):
        calls.append((method, path, body))
        if method == "GET":
            idx = min(get_count["n"], len(states) - 1)
            get_count["n"] += 1
            state = states[idx]
            if state is None:
                return {"_not_found": True}
            return {"currentState": state}
        return {"success": True}

    monkeypatch.setattr(finality_bridge, "_call", fake)
    return calls


def test_settled_transfer_walks_full_boundary(monkeypatch):
    calls = _calls(monkeypatch, [None])
    req = _request()
    result = finality_bridge.record_bridge_settled(_Receipt(), req)

    assert result is not None
    assert result["state"] == "INTERBANK_SETTLED"
    assert result["transitions"] == [
        "INITIATED",
        "INSTRUCTION_ACCEPTED",
        "INTERBANK_SETTLED",
    ]
    paths = [(m, p) for m, p, _ in calls]
    assert paths == [
        ("GET", f"/api/payment/{req.kore_id}/finality"),
        ("POST", "/api/payment/initiate"),
        ("POST", f"/api/payment/{req.kore_id}/instruction-accepted"),
        ("POST", f"/api/payment/{req.kore_id}/interbank-settled"),
    ]

    initiate_body = calls[1][2]
    assert initiate_body["koreId"] == req.kore_id
    assert initiate_body["rail"] == "CRYPTO"
    assert initiate_body["beneficiaryName"] == "Zola Taxi Pty Ltd"
    assert initiate_body["beneficiaryAccount"] == "4100000001"

    settled_body = calls[3][2]
    assert settled_body["settlementSystem"] == "KORECHAIN_BRIDGE"
    assert settled_body["artifactType"] == "DLT_TX"
    assert settled_body["settlementReference"] == "0xdest"
    evidence = settled_body["evidence"]
    assert evidence["sourceTxHash"] == "0xsource"
    assert evidence["destinationTxHash"] == "0xdest"
    assert evidence["creditorBic"] == "ABSAZAJJ"
    assert evidence["oracleProof"]["quorumMet"] is True


def test_resume_skips_completed_transitions(monkeypatch):
    calls = _calls(monkeypatch, ["INSTRUCTION_ACCEPTED"])
    req = _request()
    result = finality_bridge.record_bridge_settled(_Receipt(), req)

    assert result is not None
    assert result["transitions"] == ["INTERBANK_SETTLED"]
    assert [(m, p) for m, p, _ in calls] == [
        ("GET", f"/api/payment/{req.kore_id}/finality"),
        ("POST", f"/api/payment/{req.kore_id}/interbank-settled"),
    ]


def test_already_settled_row_is_noop(monkeypatch):
    calls = _calls(monkeypatch, ["INTERBANK_SETTLED"])
    req = _request()
    result = finality_bridge.record_bridge_settled(_Receipt(), req)

    assert result is not None
    assert result["transitions"] == []
    assert len(calls) == 1  # GET only


def test_non_settled_receipt_is_noop(monkeypatch):
    calls = _calls(monkeypatch, [None])
    receipt = _Receipt()
    receipt.status = "REJECTED"
    assert finality_bridge.record_bridge_settled(receipt, _request()) is None
    assert calls == []


def test_projection_failure_routes_error_event(monkeypatch):
    monkeypatch.setattr(
        finality_bridge,
        "_call",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("connection refused")),
    )
    emitted = {}
    monkeypatch.setattr(
        finality_bridge,
        "emit_error_event",
        lambda **kw: emitted.update(kw),
    )
    result = finality_bridge.record_bridge_settled(_Receipt(), _request())

    assert result is None
    assert emitted["code"] == "FINALITY_BOUNDARY_SYNC_FAILED"
    assert emitted["category"] == "settlement"
    assert emitted["severity"] == "CRITICAL"
    assert "connection refused" in emitted["message"]


# ── Lockmint relayer projection ────────────────────────────────────────────


class _RelayResult:
    def __init__(self, action="mint"):
        self.action = action
        self.origin_chain_id = 777
        self.dest_chain_id = 888
        self.key_id = 42
        self.tx_hash = "0xrelaydest"
        self.block_number = 555
        self.gas_used = 21000
        self.sigs_collected = 2
        self.evidence = {"recipient": ETH_ADDR_B, "digest": "0xabc"}


class _RelayEvent:
    def __init__(self):
        self.tx_hash = "0xsource"
        self.amount = 1000
        self.asset = ETH_ADDR_A


def test_relay_settled_projects_full_walk(monkeypatch):
    calls = _calls(monkeypatch, [None])
    result = finality_bridge.record_relay_settled(_RelayResult(), _RelayEvent())

    assert result is not None
    assert result["koreId"] == "LOCKMINT-777-888-MINT-42"
    assert result["transitions"] == [
        "INITIATED",
        "INSTRUCTION_ACCEPTED",
        "INTERBANK_SETTLED",
    ]
    initiate_body = next(b for m, p, b in calls if p == "/api/payment/initiate")
    # DLT wallet never lands in ISO 20022 creditor fields.
    assert initiate_body["beneficiaryAccount"] == ""
    assert initiate_body["metadata"]["walletEndpoint"] == ETH_ADDR_B
    settled_body = next(b for m, p, b in calls if "interbank-settled" in p)
    assert settled_body["evidence"]["sourceTxHash"] == "0xsource"
    assert settled_body["evidence"]["destinationTxHash"] == "0xrelaydest"
    assert settled_body["artifactType"] == "DLT_TX"


def test_relay_release_action_kore_id(monkeypatch):
    _calls(monkeypatch, [None])
    result = finality_bridge.record_relay_settled(
        _RelayResult(action="release"), _RelayEvent()
    )
    assert result["koreId"] == "LOCKMINT-777-888-RELEASE-42"


def test_relay_already_settled_is_noop(monkeypatch):
    calls = _calls(monkeypatch, ["INTERBANK_SETTLED"])
    result = finality_bridge.record_relay_settled(_RelayResult(), _RelayEvent())
    assert result is not None
    assert result["transitions"] == []
    assert len(calls) == 1


def test_relay_projection_failure_routes_error_event(monkeypatch):
    monkeypatch.setattr(
        finality_bridge,
        "_call",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("timeout")),
    )
    emitted = {}
    monkeypatch.setattr(
        finality_bridge, "emit_error_event", lambda **kw: emitted.update(kw)
    )
    result = finality_bridge.record_relay_settled(_RelayResult(), _RelayEvent())

    assert result is None
    assert emitted["code"] == "FINALITY_BOUNDARY_SYNC_FAILED"
    assert emitted["category"] == "settlement"
    assert emitted["severity"] == "CRITICAL"
    assert "LOCKMINT-777-888-MINT-42" in emitted["context"]["koreId"]
