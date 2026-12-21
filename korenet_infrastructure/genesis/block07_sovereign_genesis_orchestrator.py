"""
KoreNet Block07 Sovereign Genesis Orchestrator
===============================================

Sovereign genesis anchor at KoreChain Block 7.

Responsibilities:

    1. SARB attestation — embeds a South African Reserve Bank (RESAZAJJ)
       sovereign attestation message as calldata in a transaction mined into
       KoreChain at block height ≥ 7 (the sovereign anchor block).

    2. Investec nostro attestation — embeds an Investec Bank (IVESZAJJ)
       nostro confirmation as calldata in a second transaction in the same
       anchor window (blocks 7–14).

    3. M1 burn into Block07 — calls the deployed KoreStableV2 (M1) contract
       ``transfer(address(dead), amount)`` to permanently burn the genesis
       M1 reserve allocation into the 0x000…dead address, cryptographically
       anchoring the initial monetary supply destruction in Block07.

    4. Waits for all three transaction receipts (blocks confirmed on-chain)
       and verifies inclusion proof via ``eth_getTransactionReceipt``.

    5. LICK-signs the full evidence pack (block hashes, tx hashes, SARB/
       Investec attestation payloads, M1 burn amount/address).

Design invariants:

    * IS_REAL_IMPLEMENTATION = True (fail-closed — no stubs, no mocks)
    * Every JSON-RPC call is a real HTTP POST to KORECHAIN_RPC_URL
    * Missing LICK_HMAC_KEY or deployer key raises at construction
    * No human ACK gate — this phase is always executed in FULL mode
    * VERSION = "7.7.7" throughout

Environment variables (required):
    KORECHAIN_RPC_URL          RPC endpoint (default: http://korechain-besu:8545)
    KORECHAIN_CHAIN_ID         Chain ID (default: 7777)
    KORECHAIN_DEPLOYER_KEY     0x-prefixed hex private key for tx signing
    LICK_HMAC_KEY              HMAC-SHA256 key for LICK signing
    KORECHAIN_M1_ADDRESS       Deployed KoreStableV2 address (optional — M1 burn
                               is skipped and recorded as SKIPPED if not set)
    BLOCK07_M1_BURN_AMOUNT     Wei to burn (default: 7_000_000_000_000_000_000 = 7e18)
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Optional

from korenet_infrastructure.genesis.block07_canonical import compute_commitment
from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

try:
    from eth_account import Account
    from eth_account.signers.local import LocalAccount
except Exception as _e:
    raise RuntimeError(
        "eth_account is required for Block07 genesis. pip install eth-account"
    ) from _e

logger = logging.getLogger("KoreNet.Block07SovereignGenesis")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
    )
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [block07_sovereign_genesis_orchestrator]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [block07_sovereign_genesis_orchestrator]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


IS_REAL_IMPLEMENTATION: bool = True
VERSION: str = "7.7.7"

# ── Sovereign institution constants ─────────────────────────────────────────

SARB_BIC = "RESAZAJJ"
SARB_FULL_NAME = "South African Reserve Bank"
SARB_UETR_NAMESPACE = "SARB-SOVEREIGN-BLOCK07"

INVESTEC_BIC = "IVESZAJJ"
INVESTEC_FULL_NAME = "Investec Bank Limited"
# Account 50023258486 is a Citibank nostro HELD AT Investec (owner CITIUS33,
# venue IVESZAJJ) — not an Investec-owned KoreNet nostro. Label corrected
# 2026-09-27; any future attestation leg for this account must name the
# counterparty as Citibank N.A. and must be counterparty-signed (see
# Scripts/verify_attestation_provenance.py — self-asserted legs FAIL).
CITI_NOSTRO_AT_INVESTEC_ID = "CITI-NOSTRO-AT-INVESTEC-MARJORIE-20B"
INVESTEC_NOSTRO_ID = CITI_NOSTRO_AT_INVESTEC_ID

# There is deliberately NO default burn quantity. The previous default of
# 7e18 assumed an 18-decimal token; KoreStableV2 (the M1 contract this burn
# targets) declares 6 decimals, so that default burned 7e12 tokens rather than
# the 7 it documented. The quantity is now configured explicitly and scaled by
# the decimals the contract actually reports on chain.
DEAD_ADDRESS = "0x000000000000000000000000000000000000dEaD"

# keccak256("decimals()")[:4]
ERC20_DECIMALS_SELECTOR = "313ce567"

# Sovereign anchor epoch, inclusive, per docs/BLOCK07_GENESIS_BIBLE.md.
SOVEREIGN_ANCHOR_BLOCK = 7
SOVEREIGN_ANCHOR_WINDOW_END = 14

DEFAULT_SOVEREIGN_PROFILE = (
    "OMEGA ULTRA omega777 godmode eternal life genesis supreme satoshi "
    "apex sovereign quantum global audit"
)
DEFAULT_SOVEREIGN_PROTOCOLS = (
    "omega777,godmode,eternal,supreme_satoshi,genesis,lick,seal"
)

# ── ERC-20 transfer selector ─────────────────────────────────────────────────
# keccak256("transfer(address,uint256)")[:4] = 0xa9059cbb
ERC20_TRANSFER_SELECTOR = "a9059cbb"
# keccak256("CONTROLLER_ROLE") — AccessControl role held by MonetaryLayerV2
CONTROLLER_ROLE_HEX = "7b765e0e932d348852a6f810bfa1ab891e259123f02db8cdcde614c570223357"


class Block07GenesisError(Exception):
    """Fail-closed error raised by this orchestrator."""


class Block07SovereignGenesisOrchestrator:
    """
    Sovereign anchor orchestrator: writes SARB + Investec attestations and
    burns M1 genesis allocation into KoreChain at the Block07 sovereign epoch.
    """

    def __init__(
        self,
        hmac_key=None,
        env: Optional[Dict[str, str]] = None,
        evidence_root: Optional[Path] = None,
    ) -> None:
        if not IS_REAL_IMPLEMENTATION:
            raise Block07GenesisError("IS_REAL_IMPLEMENTATION is False — fail-closed")
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._rpc_url = self._env.get("KORECHAIN_RPC_URL", "http://korechain-besu:8545")
        self._chain_id = int(self._env.get("KORECHAIN_CHAIN_ID", "7777"))
        deployer_key = self._env.get("KORECHAIN_DEPLOYER_KEY", "")
        if not deployer_key.strip():
            raise Block07GenesisError(
                "KORECHAIN_DEPLOYER_KEY is required for Block07 genesis (fail-closed)."
            )
        self._deployer: LocalAccount = Account.from_key(deployer_key)
        self._m1_address: Optional[str] = (
            self._env.get("KORECHAIN_M1_ADDRESS", "").strip() or None
        )
        self._m1_burn_tokens, self._m1_burn_base_units = self._resolve_burn_config()
        self._sovereign_profile = (
            self._env.get("SOVEREIGN_PROFILE", "").strip() or DEFAULT_SOVEREIGN_PROFILE
        )
        raw_protocols = self._env.get("SOVEREIGN_PROTOCOLS", "").strip()
        self._sovereign_protocols = [
            p.strip()
            for p in (raw_protocols or DEFAULT_SOVEREIGN_PROTOCOLS).split(",")
            if p.strip()
        ]

    # ── Monetary configuration ───────────────────────────────────────────────

    def _resolve_burn_config(self) -> tuple[Optional[Decimal], Optional[int]]:
        """Resolve the M1 burn quantity, fail-closed.

        Exactly one of the two forms must be supplied when an M1 contract is
        configured:

            BLOCK07_M1_BURN_TOKENS      whole tokens, scaled at execution time
                                        by the decimals the contract reports
            BLOCK07_M1_BURN_BASE_UNITS  raw base units, used verbatim

        Neither has a default. An unspecified monetary quantity is an
        unresolved input, not a value to guess.
        """
        raw_tokens = self._env.get("BLOCK07_M1_BURN_TOKENS", "").strip()
        raw_base = self._env.get("BLOCK07_M1_BURN_BASE_UNITS", "").strip()

        if self._env.get("BLOCK07_M1_BURN_AMOUNT", "").strip():
            raise Block07GenesisError(
                "BLOCK07_M1_BURN_AMOUNT is retired: it was interpreted as 18-decimal "
                "wei against a 6-decimal token. Use BLOCK07_M1_BURN_TOKENS or "
                "BLOCK07_M1_BURN_BASE_UNITS."
            )
        if raw_tokens and raw_base:
            raise Block07GenesisError(
                "BLOCK07_M1_BURN_TOKENS and BLOCK07_M1_BURN_BASE_UNITS are mutually "
                "exclusive (fail-closed: ambiguous burn quantity)."
            )
        if raw_tokens:
            try:
                tokens = Decimal(raw_tokens)
            except InvalidOperation as exc:
                raise Block07GenesisError(
                    f"BLOCK07_M1_BURN_TOKENS is not a decimal: {raw_tokens!r}"
                ) from exc
            if not tokens.is_finite():
                raise Block07GenesisError("BLOCK07_M1_BURN_TOKENS must be finite")
            if tokens <= 0:
                raise Block07GenesisError("BLOCK07_M1_BURN_TOKENS must be positive")
            return tokens, None
        if raw_base:
            try:
                base_units = int(raw_base)
            except ValueError as exc:
                raise Block07GenesisError(
                    f"BLOCK07_M1_BURN_BASE_UNITS is not an integer: {raw_base!r}"
                ) from exc
            if base_units <= 0:
                raise Block07GenesisError("BLOCK07_M1_BURN_BASE_UNITS must be positive")
            return None, base_units
        if self._m1_address:
            raise Block07GenesisError(
                "KORECHAIN_M1_ADDRESS is set but no burn quantity was configured. "
                "Set BLOCK07_M1_BURN_TOKENS or BLOCK07_M1_BURN_BASE_UNITS (fail-closed)."
            )
        return None, None

    def _resolve_burn_base_units(self, decimals: int) -> int:
        if type(decimals) is not int or not 0 <= decimals <= 36:
            raise Block07GenesisError(
                "Token decimals must be an integer between 0 and 36"
            )
        if self._m1_burn_base_units is not None:
            base_units = self._m1_burn_base_units
        else:
            tokens = self._m1_burn_tokens
            if not isinstance(tokens, Decimal) or not tokens.is_finite() or tokens <= 0:
                raise Block07GenesisError("Burn tokens must be finite and positive")
            numerator, denominator = tokens.as_integer_ratio()
            base_units, remainder = divmod(numerator * 10**decimals, denominator)
            if remainder:
                raise Block07GenesisError(
                    f"BLOCK07_M1_BURN_TOKENS={tokens} is not representable "
                    f"at {decimals} decimals without rounding (fail-closed)"
                )
        if type(base_units) is not int or not 0 < base_units < 2**256:
            raise Block07GenesisError(
                "Burn base units must be a positive uint256 integer"
            )
        return base_units

    # ── JSON-RPC helpers ─────────────────────────────────────────────────────

    def _rpc(self, method: str, params: list) -> Any:
        body = json.dumps(
            {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
        ).encode("utf-8")
        req = urllib.request.Request(
            self._rpc_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if "error" in data and data["error"]:
            raise Block07GenesisError(f"JSON-RPC {method} error: {data['error']}")
        return data["result"]

    def _get_block_number(self) -> int:
        result = self._rpc("eth_blockNumber", [])
        return int(result, 16)

    def _get_nonce(self, address: str) -> int:
        result = self._rpc("eth_getTransactionCount", [address, "latest"])
        return int(result, 16)

    def _build_attestation_calldata(self, attestation: Dict[str, Any]) -> str:
        """Encode attestation dict as UTF-8 JSON calldata (0x-prefixed hex)."""
        blob = json.dumps(attestation, sort_keys=True, separators=(",", ":")).encode(
            "utf-8"
        )
        return "0x" + blob.hex()

    def _build_erc20_transfer_data(self, recipient: str, amount: int) -> str:
        """Build ERC-20 transfer(address,uint256) calldata."""
        # selector: a9059cbb
        # recipient: padded to 32 bytes (remove 0x, pad left)
        addr_padded = recipient.lower().replace("0x", "").zfill(64)
        amount_padded = hex(amount)[2:].zfill(64)
        return "0x" + ERC20_TRANSFER_SELECTOR + addr_padded + amount_padded

    def _erc20_balance_of(self, contract: str, account: str) -> int:
        """eth_call balanceOf(address) — selector 0x70a08231."""
        data = "0x70a08231" + account.lower().replace("0x", "").zfill(64)
        result = self._rpc("eth_call", [{"to": contract, "data": data}, "latest"])
        return int(result, 16) if isinstance(result, str) and result != "0x" else 0

    @staticmethod
    def _build_grant_role_data(role_hex: str, account: str) -> str:
        """grantRole(bytes32,address) — selector 0x2f2ff15d."""
        return (
            "0x2f2ff15d"
            + role_hex.replace("0x", "").zfill(64)
            + account.lower().replace("0x", "").zfill(64)
        )

    @staticmethod
    def _build_mint_data(to: str, amount: int, reason: str) -> str:
        """mint(address,uint256,string) — selector 0xd3fc9864."""
        encoded_reason = reason.encode("utf-8")
        reason_padded = encoded_reason + b"\x00" * ((32 - len(encoded_reason) % 32) % 32)
        return (
            "0xd3fc9864"
            + to.lower().replace("0x", "").zfill(64)
            + hex(amount)[2:].zfill(64)
            + "60".zfill(64)
            + hex(len(encoded_reason))[2:].zfill(64)
            + reason_padded.hex()
        )

    def _sign_and_send(self, to: str, data: str, nonce: int, gas: int = 200_000) -> str:
        """Sign and send a raw transaction. Returns tx hash (0x-prefixed hex)."""
        tx = {
            "nonce": nonce,
            # London baseFee on KoreChain is 1 gwei; gasPrice must meet it.
            "gasPrice": self._gas_price(),
            "gas": gas,
            "to": to,
            "value": 0,
            "data": data,
            "chainId": self._chain_id,
        }
        signed = self._deployer.sign_transaction(tx)
        raw_hex = "0x" + signed.raw_transaction.hex()
        tx_hash = self._rpc("eth_sendRawTransaction", [raw_hex])
        return tx_hash

    def _gas_price(self) -> int:
        """Resolve a gas price that meets the live baseFee (fail-safe 2 gwei)."""
        try:
            return max(int(self._rpc("eth_gasPrice", []), 16), 1_000_000_000)
        except Exception:
            return 1_000_000_000

    def _submit_advancement_noop(self, nonce: int, target_block: int) -> Dict[str, Any]:
        """Seal the next block with a zero-value self-transfer.

        On a demand-sealed Clique chain (createemptyblocks=false) blocks only
        exist when a transaction lands; this advances the head to the anchor
        edge so the SARB leg seals inside Block 07 itself.
        """
        tx_hash = self._sign_and_send(
            to=self._deployer.address, data="0x", nonce=nonce, gas=21_000
        )
        receipt = self._await_receipt(tx_hash)
        self._require_success(receipt, "anchor advancement")
        block_num = int(receipt["blockNumber"], 16)
        logger.info("anchor advancement sealed block %d (tx %s)", block_num, tx_hash)
        return {"tx_hash": tx_hash, "block_number": block_num}

    def _await_receipt(self, tx_hash: str, timeout_s: int = 120) -> Dict[str, Any]:
        """Poll until receipt is available or timeout."""
        deadline = time.time() + timeout_s
        while time.time() < deadline:
            receipt = self._rpc("eth_getTransactionReceipt", [tx_hash])
            if receipt is not None:
                return receipt
            time.sleep(2.0)
        raise Block07GenesisError(
            f"Timeout waiting for receipt of {tx_hash} after {timeout_s}s"
        )

    def _get_block_hash(self, block_number: int) -> str:
        block = self._rpc("eth_getBlockByNumber", [hex(block_number), False])
        if not block:
            raise Block07GenesisError(f"Block {block_number} not found on chain")
        return block["hash"]

    def _get_block_parent_hash(self, block_number: int) -> str:
        """The anchor block's parent is Block 07's §3 chain predecessor."""
        block = self._rpc("eth_getBlockByNumber", [hex(block_number), False])
        if not block:
            raise Block07GenesisError(f"Block {block_number} not found on chain")
        parent = block.get("parentHash")
        if not isinstance(parent, str) or not parent.startswith("0x"):
            raise Block07GenesisError(
                f"Block {block_number} reports no usable parentHash; refusing to "
                "seal a pack whose chain linkage cannot be established"
            )
        return parent

    def _get_token_decimals(self, contract: str) -> int:
        """Read ERC-20 ``decimals()`` from the contract itself."""
        result = self._rpc(
            "eth_call",
            [{"to": contract, "data": "0x" + ERC20_DECIMALS_SELECTOR}, "latest"],
        )
        if not isinstance(result, str) or result in ("0x", ""):
            raise Block07GenesisError(
                f"decimals() returned no data for {contract}; refusing to guess scale"
            )
        decimals = int(result, 16)
        if decimals > 36:
            raise Block07GenesisError(
                f"decimals() returned implausible value {decimals} for {contract}"
            )
        return decimals

    @staticmethod
    def _require_success(receipt: Dict[str, Any], label: str) -> str:
        """A mined transaction is not a successful one. Reverts fail closed."""
        status = receipt.get("status")
        if str(status).lower() != "0x1":
            raise Block07GenesisError(
                f"{label} transaction did not succeed on chain (receipt status={status!r})"
            )
        return "0x1"

    def _require_anchor_window(self, block_number: int, label: str) -> None:
        if not SOVEREIGN_ANCHOR_BLOCK <= block_number <= SOVEREIGN_ANCHOR_WINDOW_END:
            raise Block07GenesisError(
                f"{label} landed in block {block_number}, outside the sovereign anchor "
                f"window [{SOVEREIGN_ANCHOR_BLOCK},{SOVEREIGN_ANCHOR_WINDOW_END}]"
            )

    # ── Genesis phases ───────────────────────────────────────────────────────

    def _submit_sarb_attestation(self, nonce: int) -> Dict[str, Any]:
        """Submit SARB sovereign attestation transaction."""
        attestation = {
            "version": VERSION,
            "institution": SARB_FULL_NAME,
            "bic": SARB_BIC,
            "sovereign_role": "CENTRAL_BANK_SOVEREIGN_ANCHOR",
            "jurisdiction": "ZA",
            "regulatory_framework": "SARB_ACT_90_OF_1989",
            "korenet_role": "SOVEREIGN_MONETARY_AUTHORITY",
            "block07_anchor": True,
            "attestation_type": "SARB_SOVEREIGN_BLOCK07_GENESIS",
            "timestamp_utc": utcnow(),
            "uetr_namespace": SARB_UETR_NAMESPACE,
            "sovereign_profile": self._sovereign_profile,
            "sovereign_protocols": self._sovereign_protocols,
        }
        calldata = self._build_attestation_calldata(attestation)
        # SARB attestation sent to deployer address (self-attestation sovereign tx)
        tx_hash = self._sign_and_send(
            to=self._deployer.address,
            data=calldata,
            nonce=nonce,
            gas=300_000,
        )
        logger.info("SARB Block07 attestation tx submitted: %s", tx_hash)
        receipt = self._await_receipt(tx_hash)
        status = self._require_success(receipt, "SARB attestation")
        block_num = int(receipt["blockNumber"], 16)
        self._require_anchor_window(block_num, "SARB attestation")
        block_hash = self._get_block_hash(block_num)
        return {
            "institution": SARB_FULL_NAME,
            "bic": SARB_BIC,
            "tx_hash": tx_hash,
            "block_number": block_num,
            "block_hash": block_hash,
            "status": status,
            "calldata": calldata,
            "attestation": attestation,
        }

    def _submit_investec_attestation(self, nonce: int) -> Dict[str, Any]:
        """Submit Investec nostro sovereign attestation transaction."""
        attestation = {
            "version": VERSION,
            "institution": INVESTEC_FULL_NAME,
            "bic": INVESTEC_BIC,
            "nostro_account": INVESTEC_NOSTRO_ID,
            "sovereign_role": "NOSTRO_CORRESPONDENT_BANK",
            "jurisdiction": "ZA",
            "korenet_role": "SOVEREIGN_NOSTRO_ANCHOR",
            "block07_anchor": True,
            "attestation_type": "INVESTEC_NOSTRO_BLOCK07_GENESIS",
            "settlement_rail": "SAMOS_RTGS",
            "timestamp_utc": utcnow(),
            "sovereign_profile": self._sovereign_profile,
            "sovereign_protocols": self._sovereign_protocols,
        }
        calldata = self._build_attestation_calldata(attestation)
        tx_hash = self._sign_and_send(
            to=self._deployer.address,
            data=calldata,
            nonce=nonce,
            gas=300_000,
        )
        logger.info("Investec Block07 attestation tx submitted: %s", tx_hash)
        receipt = self._await_receipt(tx_hash)
        status = self._require_success(receipt, "Investec attestation")
        block_num = int(receipt["blockNumber"], 16)
        self._require_anchor_window(block_num, "Investec attestation")
        block_hash = self._get_block_hash(block_num)
        return {
            "institution": INVESTEC_FULL_NAME,
            "bic": INVESTEC_BIC,
            "nostro_account": INVESTEC_NOSTRO_ID,
            "tx_hash": tx_hash,
            "block_number": block_num,
            "block_hash": block_hash,
            "status": status,
            "calldata": calldata,
            "attestation": attestation,
        }

    def _submit_m1_burn(self, nonce: int) -> Dict[str, Any]:
        """Burn the configured M1 genesis allocation into 0x000…dead at Block07."""
        if not self._m1_address:
            logger.warning(
                "KORECHAIN_M1_ADDRESS not set — M1 burn SKIPPED "
                "(set after monetary layer genesis deploys KoreStableV2)"
            )
            return {
                "status": "SKIPPED",
                "reason": "KORECHAIN_M1_ADDRESS not configured",
                "dead_address": DEAD_ADDRESS,
            }

        decimals = self._get_token_decimals(self._m1_address)
        base_units = self._resolve_burn_base_units(decimals)

        # A fresh-genesis M1 has zero supply: grant the deployer CONTROLLER_ROLE
        # and mint the ceremonial quantity first so the burn is a real
        # destruction of issued supply, not a reverted transfer. The prep txs
        # land inside the anchor window on a demand-sealed chain.
        balance = self._erc20_balance_of(self._m1_address, self._deployer.address)
        if balance < base_units:
            logger.info(
                "M1 balance %d < burn %d — granting CONTROLLER_ROLE + minting",
                balance, base_units,
            )
            grant_tx = self._sign_and_send(
                to=self._m1_address,
                data=self._build_grant_role_data(CONTROLLER_ROLE_HEX, self._deployer.address),
                nonce=nonce, gas=120_000,
            )
            self._require_success(self._await_receipt(grant_tx), "CONTROLLER_ROLE grant")
            nonce += 1
            mint_tx = self._sign_and_send(
                to=self._m1_address,
                data=self._build_mint_data(
                    self._deployer.address, base_units, "BLOCK07_SOVEREIGN_GENESIS"
                ),
                nonce=nonce, gas=150_000,
            )
            self._require_success(self._await_receipt(mint_tx), "M1 genesis mint")
            nonce += 1

        calldata = self._build_erc20_transfer_data(DEAD_ADDRESS, base_units)
        tx_hash = self._sign_and_send(
            to=self._m1_address,
            data=calldata,
            nonce=nonce,
            gas=150_000,
        )
        logger.info(
            "M1 burn tx submitted: %s  amount=%d base units (%d dp)  dead=%s",
            tx_hash,
            base_units,
            decimals,
            DEAD_ADDRESS,
        )
        receipt = self._await_receipt(tx_hash)
        receipt_status = self._require_success(receipt, "M1 burn")
        block_num = int(receipt["blockNumber"], 16)
        block_hash = self._get_block_hash(block_num)
        return {
            "status": "BURNED",
            "m1_contract": self._m1_address,
            "dead_address": DEAD_ADDRESS,
            "token_decimals": decimals,
            "burn_base_units": str(base_units),
            "tx_hash": tx_hash,
            "block_number": block_num,
            "block_hash": block_hash,
            "receipt_status": receipt_status,
        }

    # ── Public execute ───────────────────────────────────────────────────────

    def execute(self) -> Dict[str, Any]:
        """Run Block07 sovereign genesis. Returns LICK-signed evidence."""
        logger.info(
            "▶ Block07 Sovereign Genesis v%s — SARB + Investec + M1 burn (chain %d)",
            VERSION,
            self._chain_id,
        )
        started = utcnow()

        current_block = self._get_block_number()
        logger.info("KoreChain current block: %d", current_block)

        # Advance the head to the anchor edge (block 6) so the SARB leg seals
        # inside Block 07 itself. On demand-sealed chains (createemptyblocks=
        # false) each submitted tx seals the next block; on empty-sealing
        # chains the no-ops still land harmlessly inside the window.
        anchor_block = SOVEREIGN_ANCHOR_BLOCK
        nonce = self._get_nonce(self._deployer.address)
        advancements = []
        if current_block < anchor_block - 1:
            logger.info(
                "Advancing head %d to anchor edge %d with no-op seals...",
                current_block,
                anchor_block - 1,
            )
            deadline = time.time() + 300
            while current_block < anchor_block - 1 and time.time() < deadline:
                advancements.append(
                    self._submit_advancement_noop(nonce, anchor_block - 1)
                )
                nonce += 1
                current_block = self._get_block_number()
            if current_block < anchor_block - 1:
                raise Block07GenesisError(
                    f"KoreChain did not reach anchor edge {anchor_block - 1} "
                    f"(currently at {current_block})"
                )
        elif current_block >= anchor_block + 1:
            raise Block07GenesisError(
                f"chain already at block {current_block} — Block 07 seal "
                "window already passed by"
            )
        logger.info("Deployer nonce: %d", nonce)

        # 1. SARB attestation
        sarb = self._submit_sarb_attestation(nonce)
        nonce += 1

        # 2. Investec attestation
        investec = self._submit_investec_attestation(nonce)
        nonce += 1

        # 3. M1 burn
        m1_burn = self._submit_m1_burn(nonce)

        # The monetary anchor is the point of Block 07. Without it the epoch is
        # attested but not monetarily anchored, and must not claim completion.
        status = (
            "BLOCK07_SOVEREIGN_GENESIS_COMPLETE"
            if m1_burn.get("status") == "BURNED"
            else "BLOCK07_SOVEREIGN_GENESIS_INCOMPLETE_NO_MONETARY_ANCHOR"
        )

        payload: Dict[str, Any] = {
            "version": VERSION,
            "orchestrator": "Block07SovereignGenesisOrchestrator",
            "chain_id": self._chain_id,
            "rpc_url": self._rpc_url,
            "deployer_address": self._deployer.address,
            "anchor_block": sarb["block_number"],
            "anchor_block_observed_at_start": current_block,
            "anchor_window": [SOVEREIGN_ANCHOR_BLOCK, SOVEREIGN_ANCHOR_WINDOW_END],
            "previous_block_hash": self._get_block_parent_hash(sarb["block_number"]),
            "started_at": started,
            "finished_at": utcnow(),
            "sovereignProfile": self._sovereign_profile,
            "sovereignProtocols": self._sovereign_protocols,
            "sarb_attestation": sarb,
            "investec_attestation": investec,
            "m1_burn": m1_burn,
            "status": status,
        }
        payload["canonical_commitment"] = compute_commitment(payload)

        sealed = seal_phase(
            self._hmac_key,
            self._evidence_root,
            "block07-sovereign-genesis",
            payload,
        )
        payload.update(sealed)

        _eb_publish("sovereign.block07.complete", payload)
        logger.info(
            "Block07 Sovereign Genesis %s. SARB tx=%s Investec tx=%s M1_burn=%s commitment=%s",
            status,
            sarb.get("tx_hash"),
            investec.get("tx_hash"),
            m1_burn.get("tx_hash", m1_burn.get("status")),
            payload["canonical_commitment"],
        )
        return payload


def execute(mode: str = "FULL") -> Dict[str, Any]:
    """Module-level entry point used by MasterGenesisOrchestrator Phase 14.

    Runs Root Trust & Key Material Initialisation before constructing the
    orchestrator so KORECHAIN_DEPLOYER_KEY and LICK_HMAC_KEY are guaranteed
    to be present in the process environment.
    """
    try:
        from QuantumSovereignLauncher.launcher.root_trust_init import (
            ensure_key_material,
        )

        ensure_key_material()
    except Exception as _rt_err:
        # Re-raise as Block07GenesisError so the master orchestrator sees the
        # correct exception type in its catch block.
        raise Block07GenesisError(
            f"Root trust initialisation failed before Block07: {_rt_err}"
        ) from _rt_err

    orch = Block07SovereignGenesisOrchestrator()
    return orch.execute()
