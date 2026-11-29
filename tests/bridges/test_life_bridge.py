"""End-to-end tests for the KoreChain<->Ethereum L.I.F.E. Bridge.

These tests exercise the real orchestration, five-layer ledger, oracle proof
model, anchoring, and fail-closed gating. The on-chain movement seam is driven
by an in-process executor that performs REAL deterministic state transitions
(it records locks/mints, enforces 1:1, reports finality)  it never simulates a
success it did not perform. It lives in the test module only; production code
uses the real LockMintRelayer-backed executor.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Dict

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
from korenet_infrastructure.bridges.life_bridge.lanes import select_lane
from korenet_infrastructure.bridges.life_bridge.ledger import LAYERS, LifeLedger
from korenet_infrastructure.bridges.life_bridge.oracle import (
    BridgeOracle,
    compute_drift_bps,
    compute_value_hash,
)

ETH_ADDR_A = "0x1111111111111111111111111111111111111111"
ETH_ADDR_B = "0x2222222222222222222222222222222222222222"
ORACLE_SIGNERS_JSON = (
    '{"attestor-1":"k1-secret-key-aaaa","attestor-2":"k2-secret-key-bbbb",'
    '"attestor-3":"k3-secret-key-cccc"}'
)


class _InProcessChainExecutor:
    """Test-only executor: real, deterministic state transitions (no simulation)."""

    def __init__(self, *, confirmations: int = 20, dest_amount_override: int = None):
        self._locks: Dict[str, ChainTx] = {}
        self._mints: Dict[str, ChainTx] = {}
        self._confs = confirmations
        self._dest_amount_override = dest_amount_override

    def lock_source(self, request, *, amount_wei, token):
        # Honour the same fail-closed contract as the real executor: the
        # source lock/burn evidence must be supplied; the bridge never
        # fabricates a lock.
        meta = request.metadata or {}
        if not (meta.get("source_tx_hash") or meta.get("sourceTxHash")) or (
            meta.get("lockId") is None and meta.get("burnId") is None
        ):
            raise BridgeError(
                BridgeErrorCode.ESCROW_LOCK_FAILED,
                "Source lock/burn evidence missing.",
            )
        if request.transfer_id in self._locks:
            raise BridgeError(BridgeErrorCode.ESCROW_LOCK_FAILED, "double lock refused")
        tx = ChainTx(
            action="lock",
            chain_id=(
                7777
                if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
                else 1
            ),
            tx_hash="0x" + "a" * 64,
            block_number=100,
            confirmations=self._confs,
            evidence={"lockId": 1, "token": token, "amountWei": amount_wei},
        )
        self._locks[request.transfer_id] = tx
        return tx

    def execute_destination(self, request, *, amount_wei, source_tx):
        if request.transfer_id in self._mints:
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED, "double mint refused"
            )
        dest_amt = (
            self._dest_amount_override
            if self._dest_amount_override is not None
            else amount_wei
        )
        action = (
            "mint"
            if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
            else "release"
        )
        tx = ChainTx(
            action=action,
            chain_id=(
                1
                if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
                else 7777
            ),
            tx_hash="0x" + "b" * 64,
            block_number=200,
            confirmations=0,
            evidence={"amountWei": dest_amt},
        )
        self._mints[request.transfer_id] = tx
        return tx

    def confirmations(self, tx):
        return self._confs


def _orch(monkeypatch, **executor_kwargs) -> LifeBridgeOrchestrator:
    from korenet_infrastructure.bridges.life_bridge.state import reset_state_store

    reset_state_store()
    monkeypatch.setenv("LIFE_BRIDGE_ORACLE_SIGNERS", ORACLE_SIGNERS_JSON)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("LIFE_BRIDGE_SIGNER_QUORUM", "2")
    monkeypatch.setenv("LIFE_BRIDGE_SIGNER_SET_SIZE", "3")
    monkeypatch.setenv("LIFE_BRIDGE_MIN_CONFIRMATIONS", "12")
    monkeypatch.setenv("LIFE_BRIDGE_DRIFT_BPS", "0")
    cfg = load_config()
    return LifeBridgeOrchestrator(
        cfg, chain_executor=_InProcessChainExecutor(**executor_kwargs)
    )


def _req(**overrides) -> BridgeRequest:
    base = dict(
        direction=BridgeDirection.KORECHAIN_TO_ETHEREUM,
        asset_symbol="KUSDV2",
        amount=Decimal("100"),
        from_address=ETH_ADDR_A,
        to_address=ETH_ADDR_B,
        corridor="KORECHAIN-ETHEREUM",
    )
    base.update(overrides)
    return BridgeRequest(**base)


def test_generated_transfer_id_is_canonical_uetr():
    from korenet_infrastructure.uetr import is_canonical_uetr

    first = _req()
    second = _req()
    assert is_canonical_uetr(first.transfer_id)
    assert first.transfer_id != second.transfer_id
    assert first.correlation_id == first.transfer_id
    assert first.causation_id == first.correlation_id


def test_supplied_transfer_id_is_preserved():
    transfer_id = "a9a16f40-fb5c-4b89-9b4a-4dd40935d7aa"
    assert _req(transfer_id=transfer_id).transfer_id == transfer_id


# --------------------------------------------------------------------------
# Lane selection (policy + asset driven)


def test_default_lane_is_lock_and_mint():
    cfg = load_config()
    req = _req()
    asset = cfg.asset("KUSDV2")
    corridor = cfg.corridor_policy("KORECHAIN-ETHEREUM")
    assert select_lane(req, asset, corridor, cfg) == BridgeLane.LOCK_AND_MINT


def test_burn_and_mint_forbidden_when_governance_off(monkeypatch):
    monkeypatch.setenv("LIFE_BRIDGE_ALLOW_BURN_MINT", "false")
    cfg = load_config()
    req = _req(asset_symbol="KUSD", requested_lane=BridgeLane.BURN_AND_MINT)
    asset = cfg.asset("KUSD")
    corridor = cfg.corridor_policy("KORECHAIN-ETHEREUM")
    with pytest.raises(BridgeError) as ei:
        select_lane(req, asset, corridor, cfg)
    assert ei.value.code == BridgeErrorCode.BURN_MINT_FORBIDDEN


def test_feature_flags_on_by_default():
    cfg = load_config()
    assert cfg.allow_burn_mint is True
    assert cfg.corridor_policy("KORECHAIN-ETHEREUM").atomic_swap_supported is True


def test_htlc_lane_selectable_when_requested():
    cfg = load_config()  # atomic swap enabled by default now
    req = _req(asset_symbol="KUSDV2", requested_lane=BridgeLane.HTLC_ATOMIC_SWAP)
    asset = cfg.asset("KUSDV2")
    corridor = cfg.corridor_policy("KORECHAIN-ETHEREUM")
    assert select_lane(req, asset, corridor, cfg) == BridgeLane.HTLC_ATOMIC_SWAP


def test_burn_and_mint_allowed_with_authority_and_governance(monkeypatch):
    monkeypatch.setenv("LIFE_BRIDGE_ALLOW_BURN_MINT", "true")
    cfg = load_config()
    req = _req(asset_symbol="KUSD", requested_lane=BridgeLane.BURN_AND_MINT)
    asset = cfg.asset("KUSD")
    corridor = cfg.corridor_policy("KORECHAIN-ETHEREUM")
    assert select_lane(req, asset, corridor, cfg) == BridgeLane.BURN_AND_MINT


def test_lane_not_allowed_for_asset():
    cfg = load_config()
    # KUSDv2 does not permit BURN_AND_MINT.
    req = _req(asset_symbol="KUSDV2", requested_lane=BridgeLane.BURN_AND_MINT)
    asset = cfg.asset("KUSDV2")
    corridor = cfg.corridor_policy("KORECHAIN-ETHEREUM")
    with pytest.raises(BridgeError) as ei:
        select_lane(req, asset, corridor, cfg)
    assert ei.value.code == BridgeErrorCode.LANE_NOT_ALLOWED


# --------------------------------------------------------------------------
# Five-layer ledger


def test_ledger_posts_balanced_five_layers_with_merkle_root():
    ledger = LifeLedger()
    req = _req()
    posting = ledger.post_settlement(
        req,
        source_account="korechain:A:KUSDV2",
        dest_account="ethereum:B:KUSDV2",
        amount=Decimal("100"),
        currency="KUSDV2",
    )
    # 5 layers x (debit + credit) == 10 entries
    assert len(posting.entries) == len(LAYERS) * 2
    assert posting.merkle_root.startswith("0x") and len(posting.merkle_root) == 66
    LifeLedger.assert_balanced(posting.entries)


def test_ledger_compensation_reverses_without_mutation():
    ledger = LifeLedger()
    req = _req()
    posting = ledger.post_settlement(
        req,
        source_account="korechain:A:KUSDV2",
        dest_account="ethereum:B:KUSDV2",
        amount=Decimal("100"),
        currency="KUSDV2",
    )
    comp = ledger.compensate(req, posting, reason="TEST")
    assert comp.compensating is True
    assert comp.event_id != posting.event_id
    # Original debit account becomes the credit account in compensation (reversal).
    orig_debit = next(
        e for e in posting.entries if e.layer == "RAIL" and e.direction == "DEBIT"
    )
    comp_credit = next(
        e for e in comp.entries if e.layer == "RAIL" and e.direction == "CREDIT"
    )
    assert comp_credit.account == orig_debit.account


# --------------------------------------------------------------------------
# Oracle proof model


def _signers() -> Dict[str, str]:
    return {"a1": "key-a1", "a2": "key-a2", "a3": "key-a3"}


def test_oracle_quorum_met_happy():
    oracle = BridgeOracle(_signers(), quorum=2, quorum_size=3)
    vh = "0x" + "1" * 64
    atts = oracle.attest_all(vh)
    proof = oracle.verify(
        expected_value_hash=vh,
        attestations=atts,
        finality_confirmations=12,
        min_finality_confirmations=12,
        drift_bps=0,
        drift_threshold_bps=0,
    )
    assert proof.quorum_met and len(proof.attestations) == 3


def test_oracle_bad_signature_fails_closed():
    oracle = BridgeOracle(_signers(), quorum=2, quorum_size=3)
    vh = "0x" + "1" * 64
    atts = oracle.attest_all(vh)
    atts[0].signature = "deadbeef"  # tamper
    with pytest.raises(BridgeError) as ei:
        oracle.verify(
            expected_value_hash=vh,
            attestations=atts,
            finality_confirmations=12,
            min_finality_confirmations=12,
            drift_bps=0,
            drift_threshold_bps=0,
        )
    assert ei.value.code == BridgeErrorCode.ORACLE_BAD_SIGNATURE


def test_oracle_disagreement_fails_closed():
    oracle = BridgeOracle(_signers(), quorum=2, quorum_size=3)
    vh = "0x" + "1" * 64
    conflicting = "0x" + "2" * 64
    atts = oracle.attest_all(vh)
    # a3 signs a conflicting hash (valid signature, different value).
    bad = oracle.attest_all(conflicting)[2]
    atts[2] = bad
    with pytest.raises(BridgeError) as ei:
        oracle.verify(
            expected_value_hash=vh,
            attestations=atts,
            finality_confirmations=12,
            min_finality_confirmations=12,
            drift_bps=0,
            drift_threshold_bps=0,
        )
    assert ei.value.code == BridgeErrorCode.ORACLE_DISAGREEMENT


def test_oracle_quorum_shortfall_fails_closed():
    oracle = BridgeOracle({"a1": "k1"}, quorum=2, quorum_size=3)
    vh = "0x" + "1" * 64
    with pytest.raises(BridgeError) as ei:
        oracle.attest_all(vh)
    assert ei.value.code == BridgeErrorCode.ORACLE_QUORUM_SHORTFALL


def test_oracle_finality_and_drift_and_reorg_fail_closed():
    oracle = BridgeOracle(_signers(), quorum=2, quorum_size=3)
    vh = "0x" + "1" * 64
    atts = oracle.attest_all(vh)
    with pytest.raises(BridgeError) as fin:
        oracle.verify(
            expected_value_hash=vh,
            attestations=atts,
            finality_confirmations=3,
            min_finality_confirmations=12,
            drift_bps=0,
            drift_threshold_bps=0,
        )
    assert fin.value.code == BridgeErrorCode.FINALITY_NOT_REACHED
    with pytest.raises(BridgeError) as dr:
        oracle.verify(
            expected_value_hash=vh,
            attestations=atts,
            finality_confirmations=12,
            min_finality_confirmations=12,
            drift_bps=50,
            drift_threshold_bps=0,
        )
    assert dr.value.code == BridgeErrorCode.RECONCILE_DRIFT
    with pytest.raises(BridgeError) as rg:
        oracle.verify(
            expected_value_hash=vh,
            attestations=atts,
            finality_confirmations=12,
            min_finality_confirmations=12,
            drift_bps=0,
            drift_threshold_bps=0,
            reorg_detected=True,
        )
    assert rg.value.code == BridgeErrorCode.CHAIN_REORG


def test_drift_bps_math():
    assert compute_drift_bps(Decimal("100"), Decimal("100")) == 0
    assert compute_drift_bps(Decimal("100"), Decimal("99")) == 100  # 1% == 100 bps
    assert compute_drift_bps(Decimal("0"), Decimal("0")) == 10_000  # fail-closed


# --------------------------------------------------------------------------
# Request validation


def test_request_payload_validation():
    with pytest.raises(BridgeError) as bad_dir:
        BridgeRequest.from_payload({"direction": "MARS_TO_EARTH"})
    assert bad_dir.value.code == BridgeErrorCode.INVALID_REQUEST
    with pytest.raises(BridgeError) as missing:
        BridgeRequest.from_payload({"direction": "KORECHAIN_TO_ETHEREUM"})
    assert missing.value.code == BridgeErrorCode.INVALID_REQUEST


# --------------------------------------------------------------------------
# Orchestrator: happy path (both directions) via in-process executor


def test_execute_korechain_to_ethereum_settles(monkeypatch):
    orch = _orch(monkeypatch)
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    receipt = orch.execute(req)
    assert receipt.status == "UNCONFIRMED"  # truth-wave: honest status, no rail evidence
    assert receipt.lane == BridgeLane.LOCK_AND_MINT
    assert len(receipt.layer_results) == 6
    assert all(r.confirm_completion and r.anchor_ref for r in receipt.layer_results)
    assert receipt.ledger_root.startswith("0x")
    assert receipt.oracle_proof and receipt.oracle_proof.quorum_met
    assert len(receipt.chain_txs) == 2
    assert len(receipt.anchor_refs) == 6


def test_execute_ethereum_to_korechain_settles(monkeypatch):
    orch = _orch(monkeypatch)
    req = _req(
        direction=BridgeDirection.ETHEREUM_TO_KORECHAIN,
        metadata={"source_tx_hash": "0x" + "c" * 64, "burnId": 7},
    )
    receipt = orch.execute(req)
    assert receipt.status == "UNCONFIRMED"  # truth-wave: honest status, no rail evidence
    assert receipt.chain_txs[1].action == "release"


# --------------------------------------------------------------------------
# Orchestrator: fail-closed paths


def test_execute_failclosed_finality_compensates(monkeypatch):
    orch = _orch(monkeypatch, confirmations=3)  # below the 12 minimum
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.FINALITY_NOT_REACHED


def test_execute_failclosed_drift(monkeypatch):
    # Destination mints fewer base units than locked -> drift > 0 -> fail-closed.
    orch = _orch(monkeypatch, dest_amount_override=1)
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.RECONCILE_DRIFT


def test_execute_failclosed_chain_unconfigured(monkeypatch):
    # No injected executor and no relayer env -> CHAIN_UNCONFIGURED.
    monkeypatch.setenv("LIFE_BRIDGE_ORACLE_SIGNERS", ORACLE_SIGNERS_JSON)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    for var in (
        "KORE_RELAYER_SOURCE_RPC",
        "KORE_RELAYER_DEST_RPC",
        "KORE_RELAYER_VAULT_ADDRESS",
        "KORE_RELAYER_BRIDGE_ADDRESS",
        "KORE_RELAYER_SUBMITTER_KEY",
        "KORE_RELAYER_FEDERATION_KEYS",
    ):
        monkeypatch.delenv(var, raising=False)
    orch = LifeBridgeOrchestrator(load_config())  # no injected executor
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.CHAIN_UNCONFIGURED


def test_execute_failclosed_missing_lock_evidence(monkeypatch):
    orch = _orch(monkeypatch)
    req = _req(metadata={})  # no source_tx_hash / lockId
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.ESCROW_LOCK_FAILED


def test_execute_failgate_rejects_mock_content(monkeypatch):
    orch = _orch(monkeypatch)
    req = _req(metadata={"note": "mock data here"})
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.FAILGATED_PAYLOAD


def test_htlc_execution_fails_closed_no_silent_lock_mint(monkeypatch):
    # HTLC lane is selectable (flag on) but the lock/mint executor cannot fulfil
    # it; it must fail closed rather than silently lock-and-mint.
    orch = _orch(monkeypatch)
    req = _req(
        requested_lane=BridgeLane.HTLC_ATOMIC_SWAP,
        metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1},
    )
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.CHAIN_UNCONFIGURED
    assert "HTLC" in ei.value.message


class _InProcessHtlc:
    """Test-only HTLC executor: real state transitions, requires a counterparty."""

    def __init__(self, confirmations: int = 20):
        self._c = confirmations

    def htlc_swap(self, request, *, amount_wei, asset_symbol):
        meta = request.metadata or {}
        if not meta.get("participantAddress") or not meta.get("destinationAmount"):
            raise BridgeError(
                BridgeErrorCode.INVALID_REQUEST,
                "HTLC requires participantAddress + destinationAmount",
            )
        return ChainTx(
            action="htlc_swap",
            chain_id=1,
            tx_hash="0x" + "e" * 64,
            block_number=10,
            confirmations=self._c,
            evidence={
                "swapId": "S1",
                "amountWei": amount_wei,
                "participant": meta["participantAddress"],
            },
        )

    def confirmations(self, tx):
        return self._c


def _htlc_orch(monkeypatch, htlc=None):
    from korenet_infrastructure.bridges.life_bridge.state import reset_state_store

    reset_state_store()
    monkeypatch.setenv("LIFE_BRIDGE_ORACLE_SIGNERS", ORACLE_SIGNERS_JSON)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("LIFE_BRIDGE_MIN_CONFIRMATIONS", "12")
    cfg = load_config()
    return LifeBridgeOrchestrator(
        cfg,
        chain_executor=_InProcessChainExecutor(),
        htlc_executor=htlc if htlc is not None else _InProcessHtlc(),
    )


def test_htlc_swap_settles_with_counterparty(monkeypatch):
    orch = _htlc_orch(monkeypatch)
    req = _req(
        requested_lane=BridgeLane.HTLC_ATOMIC_SWAP,
        metadata={"participantAddress": ETH_ADDR_B, "destinationAmount": "1.5"},
    )
    receipt = orch.execute(req)
    assert receipt.status == "UNCONFIRMED"  # truth-wave: honest status, no rail evidence
    assert receipt.lane == BridgeLane.HTLC_ATOMIC_SWAP
    assert receipt.chain_txs[0].action == "htlc_swap"
    assert len(receipt.layer_results) == 6


def test_htlc_requires_counterparty(monkeypatch):
    orch = _htlc_orch(monkeypatch)
    req = _req(requested_lane=BridgeLane.HTLC_ATOMIC_SWAP, metadata={})
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.INVALID_REQUEST


def test_federation_reuses_kbtc_threshold_and_addresses(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge.config import (
        kbtc_federation_addresses,
        resolve_federation_threshold,
        using_kbtc_federation,
    )

    for var in ("LIFE_BRIDGE_SIGNER_QUORUM", "KORE_RELAYER_FEDERATION_KEYS"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KOREBTC_FEDERATION_THRESHOLD", "2")
    assert resolve_federation_threshold() == 2
    # Derive EVM signer addresses from real compressed secp256k1 pubkeys.
    from eth_account import Account
    from eth_keys import keys as ethkeys

    accts = [Account.create() for _ in range(3)]
    pubs = [
        ethkeys.PrivateKey(bytes(a.key)).public_key.to_compressed_bytes().hex()
        for a in accts
    ]
    monkeypatch.setenv("KOREBTC_FEDERATION_PUBKEYS", ",".join(pubs))
    addrs = kbtc_federation_addresses()
    assert sorted(a.lower() for a in addrs) == sorted(a.address.lower() for a in accts)
    assert using_kbtc_federation() is True
    # An explicit relayer federation key set disables KBTC reuse.
    monkeypatch.setenv("KORE_RELAYER_FEDERATION_KEYS", "0x" + "33" * 32)
    assert using_kbtc_federation() is False


def test_execute_unknown_asset(monkeypatch):
    orch = _orch(monkeypatch)
    req = _req(
        asset_symbol="DOGE", metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1}
    )
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.UNKNOWN_ASSET


def test_execute_corridor_paused(monkeypatch):
    monkeypatch.setenv("LIFE_BRIDGE_CONFIG_FILE", "")
    orch = _orch(monkeypatch)
    # Pause the corridor on the live config object.
    orch.config.corridors["KORECHAIN-ETHEREUM"].__dict__  # frozen dataclass; rebuild
    from korenet_infrastructure.bridges.life_bridge.config import CorridorPolicy

    paused = CorridorPolicy(
        corridor="KORECHAIN-ETHEREUM",
        enabled=True,
        paused=True,
        signer_quorum=2,
        signer_set_size=3,
        min_finality_confirmations=12,
    )
    orch.config.corridors["KORECHAIN-ETHEREUM"] = paused
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    with pytest.raises(BridgeError) as ei:
        orch.execute(req)
    assert ei.value.code == BridgeErrorCode.CORRIDOR_PAUSED


# --------------------------------------------------------------------------
# Quote


def test_ethereum_rpc_resolves_from_alchemy_key(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge.config import resolve_ethereum_rpc

    for var in (
        "ETHEREUM_NODE_URL",
        "KORE_RELAYER_DEST_RPC",
        "ALCHEMY_ETH_URL",
        "ALCHEMY_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    assert resolve_ethereum_rpc() == ""
    # koreconfig convention: ALCHEMY_API_KEY -> built Alchemy mainnet URL
    monkeypatch.setenv("ALCHEMY_API_KEY", "demo-key-1234")
    url = resolve_ethereum_rpc()
    assert url.startswith("https://") and url.endswith("/v2/demo-key-1234")
    assert load_config().ethereum_rpc == url
    # explicit override wins
    monkeypatch.setenv("ETHEREUM_NODE_URL", "https://node.example/rpc")
    assert resolve_ethereum_rpc() == "https://node.example/rpc"


def test_submitter_key_resolves_from_current_deployer(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge.config import (
        resolve_submitter_key,
        submitter_key_present,
    )

    for var in (
        "KORE_RELAYER_SUBMITTER_KEY",
        "KORECHAIN_DEPLOYER_KEY",
        "DEPLOYER_PRIVATE_KEY",
        "KORESAFE_PRIVATE_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    assert resolve_submitter_key() == "" and submitter_key_present() is False
    # The current deployer key (granted RELAYER_ROLE by the deploy script) is used.
    monkeypatch.setenv("KORECHAIN_DEPLOYER_KEY", "0x" + "11" * 32)
    assert resolve_submitter_key() == "0x" + "11" * 32
    assert load_config().submitter_key_present is True
    # Explicit relayer submitter key overrides the deployer.
    monkeypatch.setenv("KORE_RELAYER_SUBMITTER_KEY", "0x" + "22" * 32)
    assert resolve_submitter_key() == "0x" + "22" * 32


def test_escrow_released_on_settle(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge.escrow import BridgeEscrowAdapter

    escrow = BridgeEscrowAdapter()
    monkeypatch.setenv("LIFE_BRIDGE_ORACLE_SIGNERS", ORACLE_SIGNERS_JSON)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    orch = LifeBridgeOrchestrator(
        load_config(), chain_executor=_InProcessChainExecutor(), escrow=escrow
    )
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    receipt = orch.execute(req)
    assert receipt.status == "UNCONFIRMED"  # truth-wave: honest status, no rail evidence
    snap = escrow.snapshot()
    assert snap["statuses"].get("RELEASED", 0) == 1


def test_escrow_cancelled_on_failure(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge.escrow import BridgeEscrowAdapter

    escrow = BridgeEscrowAdapter()
    monkeypatch.setenv("LIFE_BRIDGE_ORACLE_SIGNERS", ORACLE_SIGNERS_JSON)
    monkeypatch.setenv("PNR_PREFLIGHT_DISABLED", "true")
    monkeypatch.setenv("LIFE_BRIDGE_MIN_CONFIRMATIONS", "12")
    orch = LifeBridgeOrchestrator(
        load_config(),
        chain_executor=_InProcessChainExecutor(confirmations=3),  # finality fail
        escrow=escrow,
    )
    req = _req(metadata={"source_tx_hash": "0x" + "a" * 64, "lockId": 1})
    with pytest.raises(BridgeError):
        orch.execute(req)
    snap = escrow.snapshot()
    assert snap["statuses"].get("CANCELLED", 0) == 1
    assert snap["statuses"].get("RELEASED", 0) == 0


def test_fabric_broadcaster_wires_to_registered_manager(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge import channels

    calls = []

    class _Mgr:
        def publish_service_event(self, event_type, event_data, channel):
            calls.append((channel, event_type))
            return "evt-1"

    channels.set_fabric_channel_manager(_Mgr())
    try:
        pub = channels.BridgeEventPublisher(channels.build_fabric_broadcaster())
        pub.publish(channels.SETTLEMENT_CHANNEL, "bridge.test", {"transferId": "T1"})
        assert (channels.SETTLEMENT_CHANNEL, "bridge.test") in calls
    finally:
        channels.set_fabric_channel_manager(None)


def test_vale_pairing_fail_closed_without_creds(monkeypatch):
    from korenet_infrastructure.bridges.life_bridge.vale import BridgeValeAdapter

    monkeypatch.delenv("VALE_API_KEY", raising=False)
    assert BridgeValeAdapter.from_environment() is None


def test_quote_returns_lane_and_finality(monkeypatch):
    orch = _orch(monkeypatch)
    q = orch.quote(_req())
    assert q.lane == BridgeLane.LOCK_AND_MINT
    assert q.min_finality_confirmations == 12
    assert q.signer_quorum == 2
    d = q.to_dict()
    assert d["asset"] == "KUSDV2" and d["netAmount"] == "100"
