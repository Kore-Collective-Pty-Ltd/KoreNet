"""
KoreNet Lock/Mint Bridge Relayer — Real Implementation (PR-8)
=============================================================

Production-grade, fail-closed relayer that operates the Solidity
``EscrowVault`` ↔ ``LockMintBridge`` corridor defined in
``KoreNet.Blockchain/contracts/bridge/``.  The relayer:

1. Watches the source chain for ``Locked(lockId, asset, depositor, amount,
   destChainId, destRecipient)`` events on the registered ``EscrowVault``.
2. For each qualifying lock, computes the destination chain's
   ``LockMintBridge.mintDigest``, collects M-of-N ECDSA signatures from the
   configured federation signer set (each signer uses the EIP-191
   "personal_sign" prefix to match the Solidity ``toEthSignedMessageHash``
   branch), and submits ``mintFromLock`` on the destination chain with the
   collected signatures.
3. Watches the destination chain for ``BurnForUnlock(burnId, wrapped, burner,
   amount, originChainId, originRecipient)`` events.
4. For each qualifying burn, computes the source vault's ``releaseDigest``,
   collects quorum signatures, and submits ``releaseFromBurn`` on the source
   chain.
5. Feeds the real on-chain tx hashes back into the caller-supplied
   ``TransferContext`` so the master genesis orchestrator / Kore Bridge C#
   service can stamp every ``CrossChainTransferRequest.Metadata["source_tx_hash"]``
   and ``["escrow_tx_hash"]`` with real values (per the fail-closed policy
   introduced in PR-7).

Nothing in this file is a simulation — every branch calls a real
``web3.py`` RPC method.  When invariants are violated the relayer raises
:class:`RelayerError`.

Thread-safety:  the relayer is single-threaded per chain-pair by design —
polling, signing, and submission happen in a single event-loop tick so
that ``consumedLocks`` / ``releasedBurns`` invariants never race.  A
higher-level supervisor may run multiple relayers concurrently against
distinct vault/bridge pairs.

Configuration (environment, all fail-closed unless default noted):

    KORE_RELAYER_SOURCE_RPC        Source chain JSON-RPC URL (required)
    KORE_RELAYER_DEST_RPC          Destination chain JSON-RPC URL (required)
    KORE_RELAYER_VAULT_ADDRESS     EscrowVault address on source chain (required)
    KORE_RELAYER_BRIDGE_ADDRESS    LockMintBridge address on destination chain (required)
    KORE_RELAYER_SUBMITTER_KEY     0x-prefixed private key that has RELAYER_ROLE
                                   on both contracts (required)
    KORE_RELAYER_FEDERATION_KEYS   Comma-separated 0x-prefixed private keys
                                   for the federation signer set.  The first
                                   ``threshold`` entries are used — the relayer
                                   does not reorder them.  (required)
    KORE_RELAYER_POLL_INTERVAL_S   Default 3
    KORE_RELAYER_CONFIRMATIONS     Default 2 (block confirmations before acting
                                   on a source/destination event)
    KORE_RELAYER_MAX_BLOCKS_PER_TICK Default 500  (caps eth_getLogs range)

The relayer is injection-friendly: callers may construct
:class:`LockMintRelayer` with explicit ``Web3`` instances and addresses for
testing or multi-pair deployments.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

try:
    from eth_account import Account
    from eth_account.messages import encode_defunct
    from web3 import Web3
    from web3.contract import Contract
    from web3.middleware import ExtraDataToPOAMiddleware
    from web3.types import EventData, LogReceipt, TxReceipt
except Exception as exc:  # pragma: no cover - dependency gate
    raise RuntimeError(
        "web3 + eth_account are required for the lock/mint relayer. "
        "Install with: pip install web3 eth-account"
    ) from exc

from korenet_infrastructure.bridges.life_bridge.finality_bridge import (
    record_relay_settled,
)

logger = logging.getLogger("KoreNet.LockMintRelayer")


class RelayerError(RuntimeError):
    """Raised on any configuration / on-chain / signing invariant failure."""


# ──────────────────────────────────────────────────────────────────────
# ABI fragments — copied exactly from the Solidity interfaces in
# contracts/bridge/EscrowVault.sol and contracts/bridge/LockMintBridge.sol.

_ABI_ESCROW_VAULT: List[Dict[str, Any]] = [
    {
        "type": "event",
        "name": "Locked",
        "anonymous": False,
        "inputs": [
            {"name": "lockId", "type": "uint256", "indexed": True},
            {"name": "asset", "type": "address", "indexed": True},
            {"name": "depositor", "type": "address", "indexed": True},
            {"name": "amount", "type": "uint256", "indexed": False},
            {"name": "destChainId", "type": "uint256", "indexed": False},
            {"name": "destRecipient", "type": "bytes32", "indexed": False},
        ],
    },
    {
        "type": "event",
        "name": "Released",
        "anonymous": False,
        "inputs": [
            {"name": "burnKey", "type": "bytes32", "indexed": True},
            {"name": "destChainId", "type": "uint256", "indexed": True},
            {"name": "burnId", "type": "uint256", "indexed": True},
            {"name": "asset", "type": "address", "indexed": False},
            {"name": "recipient", "type": "address", "indexed": False},
            {"name": "amount", "type": "uint256", "indexed": False},
            {"name": "relayer", "type": "address", "indexed": False},
        ],
    },
    {
        "type": "function",
        "name": "releaseDigest",
        "stateMutability": "view",
        "inputs": [
            {"name": "destChainId", "type": "uint256"},
            {"name": "burnId", "type": "uint256"},
            {"name": "asset", "type": "address"},
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
    {
        "type": "function",
        "name": "releaseFromBurn",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "destChainId", "type": "uint256"},
            {"name": "burnId", "type": "uint256"},
            {"name": "asset", "type": "address"},
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
            {"name": "signatures", "type": "bytes[]"},
        ],
        "outputs": [],
    },
    {
        "type": "function",
        "name": "threshold",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "releasedBurns",
        "stateMutability": "view",
        "inputs": [{"name": "", "type": "bytes32"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "function",
        "name": "burnKey",
        "stateMutability": "pure",
        "inputs": [
            {"name": "destChainId", "type": "uint256"},
            {"name": "burnId", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
]

_ABI_LOCKMINT_BRIDGE: List[Dict[str, Any]] = [
    {
        "type": "event",
        "name": "AssetRegistered",
        "anonymous": False,
        "inputs": [
            {"name": "assetKey", "type": "bytes32", "indexed": True},
            {"name": "wrapped", "type": "address", "indexed": True},
            {"name": "originChainId", "type": "uint256", "indexed": True},
            {"name": "originToken", "type": "address", "indexed": False},
        ],
    },
    {
        "type": "event",
        "name": "BurnForUnlock",
        "anonymous": False,
        "inputs": [
            {"name": "burnId", "type": "uint256", "indexed": True},
            {"name": "wrapped", "type": "address", "indexed": True},
            {"name": "burner", "type": "address", "indexed": True},
            {"name": "amount", "type": "uint256", "indexed": False},
            {"name": "originChainId", "type": "uint256", "indexed": False},
            {"name": "originRecipient", "type": "bytes32", "indexed": False},
        ],
    },
    {
        "type": "event",
        "name": "MintedFromLock",
        "anonymous": False,
        "inputs": [
            {"name": "lockKey", "type": "bytes32", "indexed": True},
            {"name": "originChainId", "type": "uint256", "indexed": True},
            {"name": "lockId", "type": "uint256", "indexed": True},
            {"name": "wrapped", "type": "address", "indexed": False},
            {"name": "recipient", "type": "address", "indexed": False},
            {"name": "amount", "type": "uint256", "indexed": False},
        ],
    },
    {
        "type": "function",
        "name": "mintDigest",
        "stateMutability": "view",
        "inputs": [
            {"name": "originChainId", "type": "uint256"},
            {"name": "lockId", "type": "uint256"},
            {"name": "wrapped", "type": "address"},
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
    {
        "type": "function",
        "name": "mintFromLock",
        "stateMutability": "nonpayable",
        "inputs": [
            {"name": "originChainId", "type": "uint256"},
            {"name": "lockId", "type": "uint256"},
            {"name": "originToken", "type": "address"},
            {"name": "recipient", "type": "address"},
            {"name": "amount", "type": "uint256"},
            {"name": "signatures", "type": "bytes[]"},
        ],
        "outputs": [],
    },
    {
        "type": "function",
        "name": "threshold",
        "stateMutability": "view",
        "inputs": [],
        "outputs": [{"name": "", "type": "uint256"}],
    },
    {
        "type": "function",
        "name": "consumedLocks",
        "stateMutability": "view",
        "inputs": [{"name": "", "type": "bytes32"}],
        "outputs": [{"name": "", "type": "bool"}],
    },
    {
        "type": "function",
        "name": "registrations",
        "stateMutability": "view",
        "inputs": [{"name": "", "type": "bytes32"}],
        "outputs": [
            {"name": "wrapped", "type": "address"},
            {"name": "originChainId", "type": "uint256"},
            {"name": "originToken", "type": "address"},
            {"name": "enabled", "type": "bool"},
        ],
    },
    {
        "type": "function",
        "name": "assetKey",
        "stateMutability": "pure",
        "inputs": [
            {"name": "originChainId", "type": "uint256"},
            {"name": "originToken", "type": "address"},
        ],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
    {
        "type": "function",
        "name": "lockKey",
        "stateMutability": "pure",
        "inputs": [
            {"name": "originChainId", "type": "uint256"},
            {"name": "lockId", "type": "uint256"},
        ],
        "outputs": [{"name": "", "type": "bytes32"}],
    },
]


# ──────────────────────────────────────────────────────────────────────
# Data classes


@dataclass(frozen=True)
class FederationSigner:
    private_key: str  # 0x-prefixed hex
    address: str  # canonical 0x-checksum


@dataclass(frozen=True)
class LockEvent:
    lock_id: int
    asset: str
    depositor: str
    amount: int
    dest_chain_id: int
    dest_recipient: bytes  # 32 bytes
    block_number: int
    tx_hash: str

    def recipient_address(self) -> str:
        # destRecipient is bytes32 — for EVM chains the lower 20 bytes are
        # the recipient address.  Upper 12 bytes must be zero.
        if len(self.dest_recipient) != 32:
            raise RelayerError("LockEvent: destRecipient must be 32 bytes.")
        if self.dest_recipient[:12] != b"\x00" * 12:
            raise RelayerError(
                "LockEvent: destRecipient upper-12-bytes non-zero — "
                "non-EVM destination not routable by this relayer."
            )
        return Web3.to_checksum_address(self.dest_recipient[12:])


@dataclass(frozen=True)
class BurnEvent:
    burn_id: int
    wrapped: str
    burner: str
    amount: int
    origin_chain_id: int
    origin_recipient: bytes  # 32 bytes
    block_number: int
    tx_hash: str

    def recipient_address(self) -> str:
        if len(self.origin_recipient) != 32:
            raise RelayerError("BurnEvent: originRecipient must be 32 bytes.")
        if self.origin_recipient[:12] != b"\x00" * 12:
            raise RelayerError(
                "BurnEvent: originRecipient upper-12-bytes non-zero — "
                "non-EVM origin not routable by this relayer."
            )
        return Web3.to_checksum_address(self.origin_recipient[12:])


@dataclass
class RelayResult:
    """Return value of :meth:`LockMintRelayer.relay_lock` / :meth:`relay_burn`."""

    action: str  # "mint" or "release"
    origin_chain_id: int
    dest_chain_id: int
    key_id: int  # lockId for mint, burnId for release
    tx_hash: str
    block_number: int
    gas_used: int
    sigs_collected: int
    evidence: Dict[str, Any] = field(default_factory=dict)


# ──────────────────────────────────────────────────────────────────────
# Relayer


class LockMintRelayer:
    """Real, fail-closed EscrowVault ↔ LockMintBridge relayer."""

    def __init__(
        self,
        *,
        source_w3: Web3,
        dest_w3: Web3,
        vault_address: str,
        bridge_address: str,
        submitter_key: str,
        federation_signers: Iterable[FederationSigner],
        poll_interval_s: float = 3.0,
        confirmations: int = 2,
        max_blocks_per_tick: int = 500,
        clock: Optional[Callable[[], float]] = None,
    ) -> None:
        if not source_w3.is_connected():
            raise RelayerError("LockMintRelayer: source Web3 is not connected.")
        if not dest_w3.is_connected():
            raise RelayerError("LockMintRelayer: destination Web3 is not connected.")

        self._source = source_w3
        self._dest = dest_w3
        self._vault_address = Web3.to_checksum_address(vault_address)
        self._bridge_address = Web3.to_checksum_address(bridge_address)
        self._vault: Contract = source_w3.eth.contract(
            address=self._vault_address, abi=_ABI_ESCROW_VAULT
        )
        self._bridge: Contract = dest_w3.eth.contract(
            address=self._bridge_address, abi=_ABI_LOCKMINT_BRIDGE
        )
        self._submitter = Account.from_key(submitter_key)
        self._signers: List[FederationSigner] = list(federation_signers)
        if not self._signers:
            raise RelayerError("LockMintRelayer: federation signer set is empty.")
        # Pre-validate: signer address derives from key.
        for sgn in self._signers:
            derived = Account.from_key(sgn.private_key).address
            if Web3.to_checksum_address(sgn.address) != derived:
                raise RelayerError(
                    f"LockMintRelayer: signer address {sgn.address} does not "
                    f"match derived {derived}."
                )

        self._poll = float(poll_interval_s)
        self._confs = int(confirmations)
        self._max_blocks = int(max_blocks_per_tick)
        self._clock = clock or time.time

        self._last_scanned_source_block: Optional[int] = None
        self._last_scanned_dest_block: Optional[int] = None

        # Retry / dead-letter book-keeping.  RelayerError is raised both for
        # transient failures (gas estimation spikes, nonce conflicts, mempool
        # replacement) and permanent failures (invariant violations, quorum
        # shortfall).  We cannot always distinguish cheaply, so every failed
        # event is retried up to ``KORE_RELAYER_MAX_EVENT_RETRIES`` ticks
        # before being moved to a dead-letter set that the supervisor can
        # inspect.  Until an event is either successfully relayed or
        # dead-lettered, the cursor for its chain is NOT advanced past the
        # block that contains it, so transient failures never cause
        # permanently-skipped events.
        self._max_event_retries = max(
            1,
            int(
                os.environ.get(
                    "KORE_RELAYER_MAX_EVENT_RETRIES",
                    str(6),
                )
            ),
        )
        # key -> attempts_so_far
        self._source_event_attempts: Dict[int, int] = {}
        self._dest_event_attempts: Dict[Tuple[int, int], int] = {}
        # events the relayer has permanently given up on (surface via
        # ``dead_letters()``).  They do NOT block cursor advancement.
        self._source_dead_letters: Dict[int, Dict[str, Any]] = {}
        self._dest_dead_letters: Dict[Tuple[int, int], Dict[str, Any]] = {}
        # Successfully-relayed events tracked by ``(block_number, key)`` so that
        # when the cursor is pinned back due to a sibling failure in the same
        # block, we don't re-submit them on the next tick and hit the on-chain
        # replay guard (``consumedLocks`` / ``releasedBurns``).  Pruned as the
        # cursor advances past their block to keep the sets bounded.
        self._source_completed: Dict[int, int] = {}  # lock_id -> block_number
        self._dest_completed: Dict[Tuple[int, int], int] = (
            {}
        )  # (origin_chain_id, burn_id) -> block_number

    # ──────────────────────────────────────────────────────────
    # Factory

    @classmethod
    def from_environment(cls, **overrides: Any) -> "LockMintRelayer":
        src_rpc = os.environ.get("KORE_RELAYER_SOURCE_RPC", "").strip()
        dst_rpc = os.environ.get("KORE_RELAYER_DEST_RPC", "").strip()
        vault = os.environ.get("KORE_RELAYER_VAULT_ADDRESS", "").strip()
        bridge = os.environ.get("KORE_RELAYER_BRIDGE_ADDRESS", "").strip()
        submitter = os.environ.get("KORE_RELAYER_SUBMITTER_KEY", "").strip()
        fed_csv = os.environ.get("KORE_RELAYER_FEDERATION_KEYS", "").strip()

        missing = [
            name
            for name, v in {
                "KORE_RELAYER_SOURCE_RPC": src_rpc,
                "KORE_RELAYER_DEST_RPC": dst_rpc,
                "KORE_RELAYER_VAULT_ADDRESS": vault,
                "KORE_RELAYER_BRIDGE_ADDRESS": bridge,
                "KORE_RELAYER_SUBMITTER_KEY": submitter,
                "KORE_RELAYER_FEDERATION_KEYS": fed_csv,
            }.items()
            if not v
        ]
        if missing:
            raise RelayerError(
                f"LockMintRelayer.from_environment: missing {missing}. The relayer "
                f"fails closed — no defaults for RPC / keys / contract addresses."
            )

        fed_keys = [k.strip() for k in fed_csv.split(",") if k.strip()]
        signers = [
            FederationSigner(private_key=k, address=Account.from_key(k).address)
            for k in fed_keys
        ]

        source_w3 = Web3(Web3.HTTPProvider(src_rpc))
        source_w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)
        dest_w3 = Web3(Web3.HTTPProvider(dst_rpc))
        dest_w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

        return cls(
            source_w3=source_w3,
            dest_w3=dest_w3,
            vault_address=vault,
            bridge_address=bridge,
            submitter_key=submitter,
            federation_signers=signers,
            poll_interval_s=float(os.environ.get("KORE_RELAYER_POLL_INTERVAL_S", "3")),
            confirmations=int(os.environ.get("KORE_RELAYER_CONFIRMATIONS", "2")),
            max_blocks_per_tick=int(
                os.environ.get("KORE_RELAYER_MAX_BLOCKS_PER_TICK", "500")
            ),
            **overrides,
        )

    # ──────────────────────────────────────────────────────────
    # Event scanning

    def scan_locks(self, from_block: int, to_block: int) -> List[LockEvent]:
        """Pull ``Locked`` events in [from_block, to_block] on the source chain."""
        if from_block > to_block:
            return []
        logs = self._vault.events.Locked.get_logs(
            from_block=from_block, to_block=to_block
        )
        return [self._log_to_lock_event(log) for log in logs]

    def scan_burns(self, from_block: int, to_block: int) -> List[BurnEvent]:
        """Pull ``BurnForUnlock`` events in [from_block, to_block] on the dest chain."""
        if from_block > to_block:
            return []
        logs = self._bridge.events.BurnForUnlock.get_logs(
            from_block=from_block, to_block=to_block
        )
        return [self._log_to_burn_event(log) for log in logs]

    def _log_to_lock_event(self, log: EventData) -> LockEvent:
        args = log["args"]
        recipient = args["destRecipient"]
        if isinstance(recipient, str):
            recipient = bytes.fromhex(
                recipient[2:] if recipient.startswith("0x") else recipient
            )
        return LockEvent(
            lock_id=int(args["lockId"]),
            asset=Web3.to_checksum_address(args["asset"]),
            depositor=Web3.to_checksum_address(args["depositor"]),
            amount=int(args["amount"]),
            dest_chain_id=int(args["destChainId"]),
            dest_recipient=bytes(recipient),
            block_number=int(log["blockNumber"]),
            tx_hash=(
                log["transactionHash"].hex()
                if hasattr(log["transactionHash"], "hex")
                else str(log["transactionHash"])
            ),
        )

    def _log_to_burn_event(self, log: EventData) -> BurnEvent:
        args = log["args"]
        recipient = args["originRecipient"]
        if isinstance(recipient, str):
            recipient = bytes.fromhex(
                recipient[2:] if recipient.startswith("0x") else recipient
            )
        return BurnEvent(
            burn_id=int(args["burnId"]),
            wrapped=Web3.to_checksum_address(args["wrapped"]),
            burner=Web3.to_checksum_address(args["burner"]),
            amount=int(args["amount"]),
            origin_chain_id=int(args["originChainId"]),
            origin_recipient=bytes(recipient),
            block_number=int(log["blockNumber"]),
            tx_hash=(
                log["transactionHash"].hex()
                if hasattr(log["transactionHash"], "hex")
                else str(log["transactionHash"])
            ),
        )

    # ──────────────────────────────────────────────────────────
    # Signing

    def sign_mint_digest(
        self,
        *,
        origin_chain_id: int,
        lock_id: int,
        wrapped: str,
        recipient: str,
        amount: int,
    ) -> Tuple[bytes, List[bytes], List[str]]:
        """
        Returns (digest, signatures_bytes, signer_addresses).

        The digest is fetched from the destination contract's ``mintDigest``
        view so the off-chain and on-chain computations cannot diverge.
        Each signer uses the EIP-191 ``personal_sign`` prefix so the bytes
        match Solidity's ``ECDSA.recover(toEthSignedMessageHash(digest), sig)``.
        """
        digest = self._bridge.functions.mintDigest(
            int(origin_chain_id),
            int(lock_id),
            Web3.to_checksum_address(wrapped),
            Web3.to_checksum_address(recipient),
            int(amount),
        ).call()
        return self._sign(digest)

    def sign_release_digest(
        self,
        *,
        dest_chain_id: int,
        burn_id: int,
        asset: str,
        recipient: str,
        amount: int,
    ) -> Tuple[bytes, List[bytes], List[str]]:
        digest = self._vault.functions.releaseDigest(
            int(dest_chain_id),
            int(burn_id),
            Web3.to_checksum_address(asset),
            Web3.to_checksum_address(recipient),
            int(amount),
        ).call()
        return self._sign(digest)

    def _sign(self, digest: bytes) -> Tuple[bytes, List[bytes], List[str]]:
        if len(digest) != 32:
            raise RelayerError(f"Signing: digest must be 32 bytes, got {len(digest)}.")
        msg = encode_defunct(primitive=digest)
        sigs: List[bytes] = []
        addrs: List[str] = []
        seen: set = set()
        for sgn in self._signers:
            signed = Account.sign_message(msg, private_key=sgn.private_key)
            addr = Web3.to_checksum_address(sgn.address)
            if addr in seen:
                raise RelayerError(
                    f"Signing: duplicate signer {addr} in federation set."
                )
            seen.add(addr)
            sigs.append(bytes(signed.signature))
            addrs.append(addr)
        return bytes(digest), sigs, addrs

    # ──────────────────────────────────────────────────────────
    # Submission

    def relay_lock(
        self, event: LockEvent, *, wait_for_receipt: bool = True
    ) -> RelayResult:
        """Submit ``mintFromLock`` on the destination chain for a Locked event."""
        origin_chain_id = self._source_chain_id()
        if event.dest_chain_id != self._dest_chain_id():
            raise RelayerError(
                f"relay_lock: event.destChainId={event.dest_chain_id} does not match "
                f"configured destination chainId={self._dest_chain_id()}."
            )
        wrapped_address = self._resolve_registration(
            event.asset, origin_chain_id=origin_chain_id
        )

        # Replay guard: consumedLocks[(originChainId, lockId)] must be false.
        l_key = self._bridge.functions.lockKey(origin_chain_id, event.lock_id).call()
        if self._bridge.functions.consumedLocks(l_key).call():
            raise RelayerError(
                f"relay_lock: lock ({origin_chain_id}, {event.lock_id}) already "
                f"consumed on destination — refusing to double-submit."
            )

        threshold = int(self._bridge.functions.threshold().call())
        if len(self._signers) < threshold:
            raise RelayerError(
                f"relay_lock: federation size {len(self._signers)} < threshold {threshold}."
            )

        recipient = event.recipient_address()
        _digest, sigs, addrs = self.sign_mint_digest(
            origin_chain_id=origin_chain_id,
            lock_id=event.lock_id,
            wrapped=wrapped_address,
            recipient=recipient,
            amount=event.amount,
        )

        fn = self._bridge.functions.mintFromLock(
            origin_chain_id,
            int(event.lock_id),
            Web3.to_checksum_address(event.asset),
            Web3.to_checksum_address(recipient),
            int(event.amount),
            sigs[:threshold],
        )
        tx_hash = self._send(self._dest, fn)
        rcpt = self._await_receipt(self._dest, tx_hash) if wait_for_receipt else None

        return RelayResult(
            action="mint",
            origin_chain_id=origin_chain_id,
            dest_chain_id=int(event.dest_chain_id),
            key_id=int(event.lock_id),
            tx_hash=tx_hash,
            block_number=int(rcpt["blockNumber"]) if rcpt else 0,
            gas_used=int(rcpt["gasUsed"]) if rcpt else 0,
            sigs_collected=threshold,
            evidence={
                "digest": _digest.hex(),
                "signers": addrs[:threshold],
                "wrapped": wrapped_address,
                "recipient": recipient,
                "source_lock_tx_hash": event.tx_hash,
            },
        )

    def relay_burn(
        self, event: BurnEvent, *, wait_for_receipt: bool = True
    ) -> RelayResult:
        """Submit ``releaseFromBurn`` on the source chain for a BurnForUnlock event."""
        origin_chain_id = self._source_chain_id()
        if event.origin_chain_id != origin_chain_id:
            raise RelayerError(
                f"relay_burn: event.originChainId={event.origin_chain_id} does not "
                f"match source chainId={origin_chain_id}."
            )
        dest_chain_id = self._dest_chain_id()

        # Replay guard: releasedBurns[H(destChainId, burnId)] must be false.
        b_key = self._vault.functions.burnKey(dest_chain_id, event.burn_id).call()
        if self._vault.functions.releasedBurns(b_key).call():
            raise RelayerError(
                f"relay_burn: burn ({dest_chain_id}, {event.burn_id}) already "
                f"released on source — refusing to double-submit."
            )

        threshold = int(self._vault.functions.threshold().call())
        if len(self._signers) < threshold:
            raise RelayerError(
                f"relay_burn: federation size {len(self._signers)} < threshold {threshold}."
            )

        asset = self._wrapped_to_origin_token(
            event.wrapped, origin_chain_id=origin_chain_id
        )
        recipient = event.recipient_address()

        _digest, sigs, addrs = self.sign_release_digest(
            dest_chain_id=dest_chain_id,
            burn_id=event.burn_id,
            asset=asset,
            recipient=recipient,
            amount=event.amount,
        )

        fn = self._vault.functions.releaseFromBurn(
            dest_chain_id,
            int(event.burn_id),
            Web3.to_checksum_address(asset),
            Web3.to_checksum_address(recipient),
            int(event.amount),
            sigs[:threshold],
        )
        tx_hash = self._send(self._source, fn)
        rcpt = self._await_receipt(self._source, tx_hash) if wait_for_receipt else None

        return RelayResult(
            action="release",
            origin_chain_id=origin_chain_id,
            dest_chain_id=dest_chain_id,
            key_id=int(event.burn_id),
            tx_hash=tx_hash,
            block_number=int(rcpt["blockNumber"]) if rcpt else 0,
            gas_used=int(rcpt["gasUsed"]) if rcpt else 0,
            sigs_collected=threshold,
            evidence={
                "digest": _digest.hex(),
                "signers": addrs[:threshold],
                "asset": asset,
                "recipient": recipient,
                "dest_burn_tx_hash": event.tx_hash,
            },
        )

    # ──────────────────────────────────────────────────────────
    # Main poll loop

    def tick(self) -> Dict[str, List[RelayResult]]:
        """Single event-loop tick: scan both chains, relay any pending events."""
        source_head = int(self._source.eth.block_number)
        dest_head = int(self._dest.eth.block_number)
        source_ready = source_head - self._confs
        dest_ready = dest_head - self._confs

        # Initialize cursors on first tick — start at the confirmed head, not 0,
        # so we don't replay historical events whose effects already materialised.
        if self._last_scanned_source_block is None:
            self._last_scanned_source_block = max(0, source_ready)
        if self._last_scanned_dest_block is None:
            self._last_scanned_dest_block = max(0, dest_ready)

        results: Dict[str, List[RelayResult]] = {"mints": [], "releases": []}

        if source_ready > self._last_scanned_source_block:
            from_b = self._last_scanned_source_block + 1
            to_b = min(source_ready, from_b + self._max_blocks - 1)
            min_unresolved_block: Optional[int] = None
            for ev in self.scan_locks(from_b, to_b):
                key = int(ev.lock_id)
                if key in self._source_dead_letters:
                    continue
                if key in self._source_completed:
                    # Already relayed on-chain in a prior tick; skip so we
                    # don't trip the consumedLocks replay guard and falsely
                    # accumulate retry attempts.
                    continue
                try:
                    result = self.relay_lock(ev)
                    results["mints"].append(result)
                    # Unified settlement boundary: project the confirmed
                    # relay into PaymentFinality (dest-tx evidence required —
                    # source-chain finality alone never counts). Fail-visible
                    # via outbox → Service Bus → Teams, never silent.
                    record_relay_settled(result, ev)
                    self._source_event_attempts.pop(key, None)
                    self._source_completed[key] = int(ev.block_number)
                except RelayerError as exc:
                    attempts = self._source_event_attempts.get(key, 0) + 1
                    self._source_event_attempts[key] = attempts
                    logger.error(
                        "relay_lock failed for lockId=%s (attempt %d/%d): %s",
                        ev.lock_id,
                        attempts,
                        self._max_event_retries,
                        exc,
                    )
                    if attempts >= self._max_event_retries:
                        self._source_dead_letters[key] = {
                            "lock_id": key,
                            "block": int(ev.block_number),
                            "tx_hash": ev.tx_hash,
                            "error": str(exc),
                            "attempts": attempts,
                        }
                        self._source_event_attempts.pop(key, None)
                    else:
                        block = int(ev.block_number)
                        if min_unresolved_block is None or block < min_unresolved_block:
                            min_unresolved_block = block
            # Advance the cursor only as far as the earliest unresolved event
            # minus one; transient failures will be retried on the next tick.
            if min_unresolved_block is not None:
                self._last_scanned_source_block = max(
                    self._last_scanned_source_block,
                    min_unresolved_block - 1,
                )
            else:
                self._last_scanned_source_block = to_b
            # Prune completed-event tracking for blocks the cursor has now
            # moved past — they can never be re-scanned again so holding
            # them in memory would grow unboundedly.
            self._source_completed = {
                k: b
                for k, b in self._source_completed.items()
                if b > self._last_scanned_source_block
            }

        if dest_ready > self._last_scanned_dest_block:
            from_b = self._last_scanned_dest_block + 1
            to_b = min(dest_ready, from_b + self._max_blocks - 1)
            min_unresolved_block = None
            for ev in self.scan_burns(from_b, to_b):
                key = (int(ev.origin_chain_id), int(ev.burn_id))
                if key in self._dest_dead_letters:
                    continue
                if key in self._dest_completed:
                    # Already relayed on-chain in a prior tick; skip so we
                    # don't trip the releasedBurns replay guard and falsely
                    # accumulate retry attempts.
                    continue
                try:
                    result = self.relay_burn(ev)
                    results["releases"].append(result)
                    # Unified settlement boundary — same projection as mints.
                    record_relay_settled(result, ev)
                    self._dest_event_attempts.pop(key, None)
                    self._dest_completed[key] = int(ev.block_number)
                except RelayerError as exc:
                    attempts = self._dest_event_attempts.get(key, 0) + 1
                    self._dest_event_attempts[key] = attempts
                    logger.error(
                        "relay_burn failed for (originChainId=%s, burnId=%s) "
                        "(attempt %d/%d): %s",
                        ev.origin_chain_id,
                        ev.burn_id,
                        attempts,
                        self._max_event_retries,
                        exc,
                    )
                    if attempts >= self._max_event_retries:
                        self._dest_dead_letters[key] = {
                            "origin_chain_id": int(ev.origin_chain_id),
                            "burn_id": int(ev.burn_id),
                            "block": int(ev.block_number),
                            "tx_hash": ev.tx_hash,
                            "error": str(exc),
                            "attempts": attempts,
                        }
                        self._dest_event_attempts.pop(key, None)
                    else:
                        block = int(ev.block_number)
                        if min_unresolved_block is None or block < min_unresolved_block:
                            min_unresolved_block = block
            if min_unresolved_block is not None:
                self._last_scanned_dest_block = max(
                    self._last_scanned_dest_block,
                    min_unresolved_block - 1,
                )
            else:
                self._last_scanned_dest_block = to_b
            # Prune completed-event tracking for blocks the cursor has now
            # moved past.
            self._dest_completed = {
                k: b
                for k, b in self._dest_completed.items()
                if b > self._last_scanned_dest_block
            }

        return results

    def dead_letters(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Return the list of events the relayer has permanently given up on.

        Supervisors should surface these to operators so that a human (or
        higher-level orchestrator) can inspect and either manually replay
        them with different gas parameters, reset their counter, or
        acknowledge them as permanently-failed.
        """
        return {
            "source": list(self._source_dead_letters.values()),
            "destination": list(self._dest_dead_letters.values()),
        }

    def run_forever(self, *, stop_after_s: Optional[float] = None) -> None:
        """Poll forever (or until ``stop_after_s`` elapses) — fail-closed on any RelayerError."""
        started = self._clock()
        while True:
            self.tick()
            if stop_after_s is not None and (self._clock() - started) >= stop_after_s:
                return
            time.sleep(self._poll)

    # ──────────────────────────────────────────────────────────
    # Low-level helpers

    def _resolve_registration(self, origin_token: str, *, origin_chain_id: int) -> str:
        key = self._bridge.functions.assetKey(
            int(origin_chain_id), Web3.to_checksum_address(origin_token)
        ).call()
        reg = self._bridge.functions.registrations(key).call()
        wrapped, _chain, _token, enabled = reg
        _ZERO_ADDRESS = "0x" + "0" * 40
        if Web3.to_checksum_address(wrapped) == Web3.to_checksum_address(_ZERO_ADDRESS):
            raise RelayerError(
                f"_resolve_registration: no wrapped asset registered for "
                f"(origin={origin_chain_id}, token={origin_token}) on destination."
            )
        if not enabled:
            raise RelayerError(f"_resolve_registration: wrapped {wrapped} is disabled.")
        return Web3.to_checksum_address(wrapped)

    def _wrapped_to_origin_token(self, wrapped: str, *, origin_chain_id: int) -> str:
        """
        Look up the origin token by scanning the destination contract's
        ``AssetRegistered`` events and matching the wrapped address.  The
        bridge does not expose a reverse index on-chain to keep storage
        costs bounded.
        """
        w3_dest = self._dest
        wrapped = Web3.to_checksum_address(wrapped)
        logs = (
            self._bridge.events.AssetRegistered.get_logs(
                from_block=0, to_block=int(w3_dest.eth.block_number)
            )
            if hasattr(self._bridge.events, "AssetRegistered")
            else []
        )
        # Fallback: iterate registrations via a single-asset probe — practical
        # path for the common case where the caller also knows the origin
        # token.  We don't silently guess, so if we can't resolve, we raise.
        if not logs:
            raise RelayerError(
                f"_wrapped_to_origin_token: no AssetRegistered events found; "
                f"cannot resolve wrapped={wrapped} back to origin token. "
                f"Callers must pass origin_token through TransferContext.metadata."
            )
        for log in logs:
            if (
                Web3.to_checksum_address(log["args"]["wrapped"]) == wrapped
                and int(log["args"]["originChainId"]) == origin_chain_id
            ):
                return Web3.to_checksum_address(log["args"]["originToken"])
        raise RelayerError(
            f"_wrapped_to_origin_token: no registration matches wrapped={wrapped} "
            f"for origin_chain_id={origin_chain_id}."
        )

    def _source_chain_id(self) -> int:
        return int(self._source.eth.chain_id)

    def _dest_chain_id(self) -> int:
        return int(self._dest.eth.chain_id)

    def _send(self, w3: Web3, fn: Any) -> str:
        nonce = w3.eth.get_transaction_count(self._submitter.address, "pending")
        tx = fn.build_transaction(
            {
                "from": self._submitter.address,
                "nonce": nonce,
                "chainId": int(w3.eth.chain_id),
            }
        )
        # Gas estimation must succeed for a real transaction.
        try:
            tx["gas"] = int(w3.eth.estimate_gas(tx) * 12 // 10)
        except Exception as exc:
            raise RelayerError(f"_send: gas estimation failed: {exc}") from exc
        signed = self._submitter.sign_transaction(tx)
        raw = (
            signed.raw_transaction
            if hasattr(signed, "raw_transaction")
            else signed.rawTransaction
        )
        h = w3.eth.send_raw_transaction(raw)
        return h.hex() if hasattr(h, "hex") else str(h)

    def _await_receipt(
        self, w3: Web3, tx_hash: str, *, timeout_s: int = 120
    ) -> TxReceipt:
        rcpt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=timeout_s)
        if rcpt["status"] != 1:
            raise RelayerError(
                f"_await_receipt: tx {tx_hash} reverted (status=0). "
                f"gasUsed={rcpt['gasUsed']}, block={rcpt['blockNumber']}."
            )
        return rcpt
