"""KoreBridge relay loop: lock -> mint and burn -> release."""
from __future__ import annotations

import json
import logging
import os
import time
from typing import Any

from eth_account import Account
from eth_utils import to_checksum_address
from web3 import Web3

from .abis import ESCROW_VAULT_ABI, LOCKMINT_BRIDGE_ABI, WRAPPED_ASSET_ABI
from .config import RelayerConfig
from .digests import (
    asset_key,
    burn_key,
    bytes32_to_address,
    lock_key,
    mint_digest,
    release_digest,
)
from .federation import FederationSigner, build_signer
from .orchestrator import OrchestratorClient

logger = logging.getLogger("korebridge.relayer")

ZERO_ADDRESS = "0x0000000000000000000000000000000000000000"


class KoreBridgeRelayer:
    def __init__(self, config: RelayerConfig) -> None:
        self.cfg = config

        self.w3_source = Web3(Web3.HTTPProvider(config.source_rpc_url))
        self.w3_dest = Web3(Web3.HTTPProvider(config.dest_rpc_url))

        self.account = Account.from_key(config.relayer_private_key)

        self.vault = self.w3_source.eth.contract(
            address=to_checksum_address(config.escrow_vault_address),
            abi=ESCROW_VAULT_ABI,
        )
        self.bridge = self.w3_dest.eth.contract(
            address=to_checksum_address(config.lockmint_bridge_address),
            abi=LOCKMINT_BRIDGE_ABI,
        )

        self.federation: FederationSigner = build_signer(
            config.federation_mode,
            config.federation_threshold,
            local_keys=config.federation_local_keys,
            remote_url=config.remote_signer_url,
            remote_token=config.remote_signer_token,
        )
        self.orchestrator = OrchestratorClient(config.orchestrator_url, config.orchestrator_token)

        self._state = self._load_state()

    # ?? state cursor ?????????????????????????????????????????????????
    def _load_state(self) -> dict[str, int]:
        if self.cfg.state_path and os.path.exists(self.cfg.state_path):
            try:
                with open(self.cfg.state_path, encoding="utf-8") as fh:
                    return json.load(fh)
            except (OSError, ValueError):
                logger.warning("could not read state file; starting from configured start blocks")
        return {}

    def _save_state(self) -> None:
        if not self.cfg.state_path:
            return
        try:
            tmp = self.cfg.state_path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._state, fh)
            os.replace(tmp, self.cfg.state_path)
        except OSError as exc:  # pragma: no cover - defensive
            logger.warning("could not persist state: %s", exc)

    def _cursor(self, key: str, default_start: int | None, w3: Web3) -> int:
        if key in self._state:
            return int(self._state[key])
        if default_start is not None:
            return default_start
        # default: current head (only relay events from now forward)
        return max(w3.eth.block_number - self.cfg.confirmations, 0)

    @staticmethod
    def _confirmed_head(w3: Web3, confirmations: int) -> int:
        return max(w3.eth.block_number - confirmations, 0)

    # ?? lock -> mint ?????????????????????????????????????????????????
    def process_locks(self) -> None:
        from_block = self._cursor("source_block", self.cfg.source_start_block, self.w3_source) + 1
        to_block = self._confirmed_head(self.w3_source, self.cfg.confirmations)
        if to_block < from_block:
            return
        events = self.vault.events.Locked().get_logs(fromBlock=from_block, toBlock=to_block)
        for ev in events:
            try:
                self.handle_lock(ev)
            except Exception:  # noqa: BLE001 - keep the loop alive; log full trace
                logger.exception("error handling Locked event %s", ev.get("transactionHash"))
        self._state["source_block"] = to_block
        self._save_state()

    def handle_lock(self, ev: Any) -> None:
        args = ev["args"]
        lock_id = int(args["lockId"])
        asset = to_checksum_address(args["asset"])
        amount = int(args["amount"])
        dest_chain_id = int(args["destChainId"])
        recipient = bytes32_to_address(args["destRecipient"])
        origin_chain_id = self.cfg.source_chain_id
        lock_tx = ev["transactionHash"].hex()

        if dest_chain_id != self.cfg.dest_chain_id:
            logger.info("lock %s targets chain %s, not our corridor; skipping", lock_id, dest_chain_id)
            return

        a_key = asset_key(origin_chain_id, asset)
        reg = self.bridge.functions.registrations(a_key).call()
        wrapped, _origin_chain, _origin_token, enabled = reg[0], reg[1], reg[2], reg[3]
        if wrapped == ZERO_ADDRESS or int(wrapped, 16) == 0:
            logger.error("lock %s: asset %s not registered on destination bridge; skipping", lock_id, asset)
            return
        if not enabled:
            logger.error("lock %s: asset %s registration disabled; skipping", lock_id, asset)
            return

        l_key = lock_key(origin_chain_id, lock_id)
        if self.bridge.functions.consumedLocks(l_key).call():
            logger.info("lock %s already consumed on destination; skipping", lock_id)
            return

        digest = mint_digest(
            self.cfg.dest_chain_id,
            self.cfg.lockmint_bridge_address,
            origin_chain_id,
            lock_id,
            to_checksum_address(wrapped),
            recipient,
            amount,
        )
        signatures = self.federation.sign(digest)

        if self.cfg.dry_run:
            logger.info(
                "[DRY_RUN] would mintFromLock origin=%s lockId=%s asset=%s recipient=%s amount=%s sigs=%s",
                origin_chain_id, lock_id, asset, recipient, amount, len(signatures),
            )
            self.orchestrator.report_bridge_event(self._lock_event_payload(
                lock_id, asset, recipient, amount, lock_tx, dest_tx=None, dry_run=True))
            return

        fn = self.bridge.functions.mintFromLock(origin_chain_id, lock_id, asset, recipient, amount, signatures)
        dest_tx = self._send_tx(self.w3_dest, fn, self.cfg.dest_chain_id)
        logger.info("minted lock %s on destination tx=%s", lock_id, dest_tx)
        self.orchestrator.report_bridge_event(self._lock_event_payload(
            lock_id, asset, recipient, amount, lock_tx, dest_tx=dest_tx, dry_run=False))

    # ?? burn -> release ??????????????????????????????????????????????
    def process_burns(self) -> None:
        from_block = self._cursor("dest_block", self.cfg.dest_start_block, self.w3_dest) + 1
        to_block = self._confirmed_head(self.w3_dest, self.cfg.confirmations)
        if to_block < from_block:
            return
        events = self.bridge.events.BurnForUnlock().get_logs(fromBlock=from_block, toBlock=to_block)
        for ev in events:
            try:
                self.handle_burn(ev)
            except Exception:  # noqa: BLE001
                logger.exception("error handling BurnForUnlock event %s", ev.get("transactionHash"))
        self._state["dest_block"] = to_block
        self._save_state()

    def handle_burn(self, ev: Any) -> None:
        args = ev["args"]
        burn_id = int(args["burnId"])
        wrapped = to_checksum_address(args["wrapped"])
        amount = int(args["amount"])
        origin_chain_id = int(args["originChainId"])
        recipient = bytes32_to_address(args["originRecipient"])
        burn_tx = ev["transactionHash"].hex()

        if origin_chain_id != self.cfg.source_chain_id:
            logger.info("burn %s targets origin chain %s, not our corridor; skipping", burn_id, origin_chain_id)
            return

        wrapped_contract = self.w3_dest.eth.contract(address=wrapped, abi=WRAPPED_ASSET_ABI)
        asset = to_checksum_address(wrapped_contract.functions.originToken().call())

        b_key = burn_key(self.cfg.dest_chain_id, burn_id)
        if self.vault.functions.releasedBurns(b_key).call():
            logger.info("burn %s already released on source; skipping", burn_id)
            return

        digest = release_digest(
            self.cfg.source_chain_id,
            self.cfg.escrow_vault_address,
            self.cfg.dest_chain_id,
            burn_id,
            asset,
            recipient,
            amount,
        )
        signatures = self.federation.sign(digest)

        if self.cfg.dry_run:
            logger.info(
                "[DRY_RUN] would releaseFromBurn destChain=%s burnId=%s asset=%s recipient=%s amount=%s sigs=%s",
                self.cfg.dest_chain_id, burn_id, asset, recipient, amount, len(signatures),
            )
            self.orchestrator.report_bridge_event(self._burn_event_payload(
                burn_id, asset, recipient, amount, burn_tx, release_tx=None, dry_run=True))
            return

        fn = self.vault.functions.releaseFromBurn(
            self.cfg.dest_chain_id, burn_id, asset, recipient, amount, signatures
        )
        source_tx = self._send_tx(self.w3_source, fn, self.cfg.source_chain_id)
        logger.info("released burn %s on source tx=%s (burnTx=%s)", burn_id, source_tx, burn_tx)
        self.orchestrator.report_bridge_event(self._burn_event_payload(
            burn_id, asset, recipient, amount, burn_tx, release_tx=source_tx, dry_run=False))

    # ?? tx submission ????????????????????????????????????????????????
    def _send_tx(self, w3: Web3, fn: Any, chain_id: int) -> str:
        tx = fn.build_transaction({
            "from": self.account.address,
            "nonce": w3.eth.get_transaction_count(self.account.address),
            "chainId": chain_id,
        })
        signed = self.account.sign_transaction(tx)
        raw = getattr(signed, "raw_transaction", None) or getattr(signed, "rawTransaction")
        tx_hash = w3.eth.send_raw_transaction(raw)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt.status != 1:
            raise RuntimeError(f"transaction reverted: {tx_hash.hex()}")
        return tx_hash.hex()

    def _lock_event_payload(
        self, lock_id: int, asset: str, recipient: str, amount: int,
        lock_tx: str, dest_tx: str | None, dry_run: bool,
    ) -> dict[str, Any]:
        return {
            "type": "lock_to_mint",
            "originChainId": self.cfg.source_chain_id,
            "destChainId": self.cfg.dest_chain_id,
            "lockId": lock_id,
            "asset": asset,
            "recipient": recipient,
            "amount": str(amount),
            "source_tx_hash": lock_tx if lock_tx.startswith("0x") else "0x" + lock_tx,
            "dest_tx_hash": dest_tx,
            "dryRun": dry_run,
        }

    def _burn_event_payload(
        self, burn_id: int, asset: str, recipient: str, amount: int,
        burn_tx: str, release_tx: str | None, dry_run: bool,
    ) -> dict[str, Any]:
        return {
            "type": "burn_to_release",
            "originChainId": self.cfg.source_chain_id,
            "destChainId": self.cfg.dest_chain_id,
            "burnId": burn_id,
            "asset": asset,
            "recipient": recipient,
            "amount": str(amount),
            "burn_tx_hash": burn_tx if burn_tx.startswith("0x") else "0x" + burn_tx,
            "source_tx_hash": release_tx,
            "dryRun": dry_run,
        }

    # ?? main loop ????????????????????????????????????????????????????
    def run_forever(self) -> None:
        logger.info(
            "KoreBridge relayer started corridor %s -> %s (dry_run=%s, federation=%s, threshold=%s)",
            self.cfg.source_chain_id, self.cfg.dest_chain_id, self.cfg.dry_run,
            self.cfg.federation_mode, self.cfg.federation_threshold,
        )
        while True:
            try:
                self.process_locks()
                self.process_burns()
            except Exception:  # noqa: BLE001 - never let the loop die
                logger.exception("relay cycle error")
            time.sleep(self.cfg.poll_interval_s)
