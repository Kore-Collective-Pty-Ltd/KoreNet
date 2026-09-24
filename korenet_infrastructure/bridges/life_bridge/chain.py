"""Chain execution boundary for the L.I.F.E. Bridge.

The :class:`ChainExecutor` protocol is the single seam between the deterministic
orchestration logic and real on-chain movement. The production implementation
:class:`LockMintChainExecutor` wraps the real
``korenet_infrastructure.bridges.lockmint_relayer.LockMintRelayer`` (which itself
fails closed without RPC endpoints, federation keys and deployed contracts).

There is no fake executor in this module. When the corridor is not provisioned
with RPC/keys/contracts, executor construction raises
:class:`BridgeError(CHAIN_UNCONFIGURED)` and the bridge halts.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Dict, Optional, Protocol, runtime_checkable

from .config import LifeBridgeConfig
from .models import (
    BridgeDirection,
    BridgeError,
    BridgeErrorCode,
    BridgeRequest,
    ChainTx,
)


@runtime_checkable
class ChainExecutor(Protocol):
    """Real on-chain movement seam. Implementations must never simulate success."""

    def lock_source(
        self, request: BridgeRequest, *, amount_wei: int, token: str
    ) -> ChainTx:
        """Lock/encumber value on the source chain (or verify an existing lock)."""
        ...

    def execute_destination(
        self,
        request: BridgeRequest,
        *,
        amount_wei: int,
        source_tx: ChainTx,
    ) -> ChainTx:
        """Mint (lock?mint) or release (burn?release) on the destination chain."""
        ...

    def confirmations(self, tx: ChainTx) -> int:
        """Current confirmation depth of a transaction (for finality gating)."""
        ...


def _address_to_bytes32(address: str) -> bytes:
    cleaned = address[2:] if address.startswith("0x") else address
    raw = bytes.fromhex(cleaned)
    if len(raw) > 20:
        raise BridgeError(
            BridgeErrorCode.INVALID_REQUEST,
            f"Address {address} exceeds 20 bytes.",
        )
    return b"\x00" * (32 - len(raw)) + raw


class LockMintChainExecutor:
    """Production lock/mint executor backed by the real ``LockMintRelayer``."""

    def __init__(self, relayer: Any, config: LifeBridgeConfig) -> None:
        self._relayer = relayer
        self._config = config

    @classmethod
    def from_environment(cls, config: LifeBridgeConfig) -> "LockMintChainExecutor":
        import os

        try:
            from korenet_infrastructure.bridges.lockmint_relayer import (
                LockMintRelayer,
                RelayerError,
            )
        except Exception as exc:  # noqa: BLE001 - dependency / import gate
            raise BridgeError(
                BridgeErrorCode.CHAIN_UNCONFIGURED,
                f"Lock/mint relayer unavailable: {exc}",
                http_status=503,
            ) from exc

        # Source the Ethereum RPC from koreconfig (Alchemy) when the relayer's
        # own override is not set, so item (1) comes from ALCHEMY_API_KEY rather
        # than a separate ETHEREUM_NODE_URL. KoreChain<->Ethereum maps the
        # relayer destination chain to Ethereum.
        if (
            not os.environ.get("KORE_RELAYER_DEST_RPC", "").strip()
            and config.ethereum_rpc
        ):
            os.environ["KORE_RELAYER_DEST_RPC"] = config.ethereum_rpc

        # Source the relayer submitter key from the current deployer (which the
        # deploy script grants RELAYER_ROLE) when no explicit submitter key is
        # set. Avoids minting a separate submitter EOA.
        if not os.environ.get("KORE_RELAYER_SUBMITTER_KEY", "").strip():
            from .config import resolve_submitter_key

            deployer_key = resolve_submitter_key()
            if deployer_key:
                os.environ["KORE_RELAYER_SUBMITTER_KEY"] = deployer_key

        # Reuse the KoreBTC federation signer keys (same secp256k1 set) when no
        # explicit relayer federation keys are configured.
        if not os.environ.get("KORE_RELAYER_FEDERATION_KEYS", "").strip():
            from .config import resolve_federation_keys

            fed_keys = resolve_federation_keys()
            if fed_keys:
                os.environ["KORE_RELAYER_FEDERATION_KEYS"] = fed_keys
        try:
            relayer = LockMintRelayer.from_environment()
        except RelayerError as exc:
            raise BridgeError(
                BridgeErrorCode.CHAIN_UNCONFIGURED,
                f"Lock/mint corridor is not provisioned (RPC/keys/contracts "
                f"missing): {exc}",
                http_status=503,
            ) from exc
        return cls(relayer, config)

    # -- ChainExecutor protocol -------------------------------------------

    def lock_source(
        self, request: BridgeRequest, *, amount_wei: int, token: str
    ) -> ChainTx:
        """Verify the source-side lock/burn that the corridor requires.

        For KORECHAIN_TO_ETHEREUM the sender must have called
        ``EscrowVault.lockERC20`` (producing a ``Locked`` event); for
        ETHEREUM_TO_KORECHAIN the user must have called
        ``LockMintBridge.burnForUnlock``. The originating tx hash + lock/burn id
        are supplied via request metadata - the bridge does not fabricate them.
        """
        meta = request.metadata or {}
        source_tx_hash = str(
            meta.get("source_tx_hash") or meta.get("sourceTxHash") or ""
        )
        lock_id = meta.get("lockId", meta.get("burnId"))
        if not source_tx_hash or lock_id is None:
            raise BridgeError(
                BridgeErrorCode.ESCROW_LOCK_FAILED,
                "Source lock/burn evidence missing: metadata.source_tx_hash and "
                "metadata.lockId (or burnId) are required - the bridge will not "
                "fabricate a lock.",
                http_status=422,
                context={"transferId": request.transfer_id},
            )
        # Confirm the tx is on-chain and successful (real RPC read).
        w3 = self._source_web3(request.direction)
        try:
            rcpt = w3.eth.get_transaction_receipt(source_tx_hash)
        except Exception as exc:  # noqa: BLE001
            raise BridgeError(
                BridgeErrorCode.ESCROW_LOCK_FAILED,
                f"Source lock tx {source_tx_hash} not found on-chain: {exc}",
                http_status=409,
            ) from exc
        if int(rcpt.get("status", 0)) != 1:
            raise BridgeError(
                BridgeErrorCode.ESCROW_LOCK_FAILED,
                f"Source lock tx {source_tx_hash} reverted.",
                http_status=409,
            )
        block_number = int(rcpt["blockNumber"])
        head = int(w3.eth.block_number)
        return ChainTx(
            action=(
                "lock"
                if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
                else "burn"
            ),
            chain_id=int(w3.eth.chain_id),
            tx_hash=source_tx_hash,
            block_number=block_number,
            confirmations=max(0, head - block_number),
            evidence={"lockId": int(lock_id), "token": token, "amountWei": amount_wei},
        )

    def execute_destination(
        self,
        request: BridgeRequest,
        *,
        amount_wei: int,
        source_tx: ChainTx,
    ) -> ChainTx:
        from korenet_infrastructure.bridges.lockmint_relayer import (
            BurnEvent,
            LockEvent,
            RelayerError,
        )

        lock_id = int(source_tx.evidence["lockId"])
        token = str(source_tx.evidence["token"])
        try:
            if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM:
                event = LockEvent(
                    lock_id=lock_id,
                    asset=token,
                    depositor=request.from_address,
                    amount=amount_wei,
                    dest_chain_id=self._config.ethereum_chain_id,
                    dest_recipient=_address_to_bytes32(request.to_address),
                    block_number=source_tx.block_number,
                    tx_hash=source_tx.tx_hash,
                )
                result = self._relayer.relay_lock(event)
            else:
                event = BurnEvent(
                    burn_id=lock_id,
                    wrapped=token,
                    burner=request.from_address,
                    amount=amount_wei,
                    origin_chain_id=self._config.korechain_chain_id,
                    origin_recipient=_address_to_bytes32(request.to_address),
                    block_number=source_tx.block_number,
                    tx_hash=source_tx.tx_hash,
                )
                result = self._relayer.relay_burn(event)
        except RelayerError as exc:
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED,
                f"Destination chain execution failed: {exc}",
                http_status=502,
                context={"transferId": request.transfer_id},
            ) from exc
        return ChainTx(
            action=result.action,
            chain_id=int(result.dest_chain_id),
            tx_hash=result.tx_hash,
            block_number=int(result.block_number),
            confirmations=0,
            evidence=dict(result.evidence),
        )

    def confirmations(self, tx: ChainTx) -> int:
        # Use whichever web3 matches the tx chain id.
        for w3 in (
            self._dest_web3(),
            self._source_web3(BridgeDirection.KORECHAIN_TO_ETHEREUM),
        ):
            try:
                if int(w3.eth.chain_id) == tx.chain_id:
                    head = int(w3.eth.block_number)
                    return max(0, head - tx.block_number)
            except Exception:  # noqa: BLE001
                continue
        return tx.confirmations

    # -- internal ---------------------------------------------------------

    def _source_web3(self, direction: BridgeDirection):
        # KC->ETH: source is KoreChain (relayer source). ETH->KC: source is Ethereum (relayer dest).
        return (
            self._relayer._source  # noqa: SLF001 - documented relayer seam
            if direction == BridgeDirection.KORECHAIN_TO_ETHEREUM
            else self._relayer._dest  # noqa: SLF001
        )

    def _dest_web3(self):
        return self._relayer._dest  # noqa: SLF001


def build_chain_executor(
    config: LifeBridgeConfig, injected: Optional[ChainExecutor] = None
) -> ChainExecutor:
    """Return a chain executor - injected (tests) or the real env-backed one."""
    if injected is not None:
        return injected
    return LockMintChainExecutor.from_environment(config)


def to_wei(amount: Decimal, decimals: int) -> int:
    """Convert a Decimal asset amount to integer base units (fail-closed)."""
    scaled = amount * (Decimal(10) ** decimals)
    if scaled != scaled.to_integral_value():
        raise BridgeError(
            BridgeErrorCode.INVALID_REQUEST,
            f"Amount {amount} has more precision than {decimals} decimals allow.",
        )
    return int(scaled)
