"""Ethereum finality watching and receipt verification for the bridge."""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from .config import resolve_ethereum_rpc
from .models import BridgeError, BridgeErrorCode

logger = logging.getLogger("KoreNet.LifeBridge.EthereumFinality")


class EthereumFinalityWatcher:
    """Poll Ethereum JSON-RPC until tx reaches required confirmations."""

    def __init__(
        self,
        *,
        rpc_url: Optional[str] = None,
        min_confirmations: int = 12,
        poll_interval_s: float = 2.0,
        max_polls: int = 120,
    ) -> None:
        self._rpc = (rpc_url or resolve_ethereum_rpc()).strip()
        self._min_confirmations = min_confirmations
        self._poll_interval_s = poll_interval_s
        self._max_polls = max_polls

    @property
    def configured(self) -> bool:
        return bool(self._rpc)

    def wait_for_finality(self, tx_hash: str) -> Dict[str, Any]:
        if not self._rpc:
            raise BridgeError(
                BridgeErrorCode.CHAIN_UNCONFIGURED,
                "Ethereum RPC not configured for finality watch.",
                http_status=503,
            )
        tx_hash = tx_hash.lower()
        if not tx_hash.startswith("0x"):
            tx_hash = "0x" + tx_hash

        receipt = self._get_receipt(tx_hash)
        if receipt is None:
            raise BridgeError(
                BridgeErrorCode.FINALITY_NOT_REACHED,
                f"Transaction receipt not found for {tx_hash}.",
                http_status=422,
            )
        if int(receipt.get("status", 0)) != 1:
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED,
                f"Ethereum transaction {tx_hash} failed on-chain.",
                http_status=422,
            )

        block_number = int(receipt["blockNumber"], 16)
        confirmations = self._confirmations(block_number)
        polls = 0
        while confirmations < self._min_confirmations and polls < self._max_polls:
            import time

            time.sleep(self._poll_interval_s)
            confirmations = self._confirmations(block_number)
            polls += 1

        if confirmations < self._min_confirmations:
            raise BridgeError(
                BridgeErrorCode.FINALITY_NOT_REACHED,
                f"Tx {tx_hash} reached {confirmations}/{self._min_confirmations} confirmations.",
                http_status=422,
                context={"confirmations": confirmations},
            )

        return {
            "txHash": tx_hash,
            "blockNumber": block_number,
            "confirmations": confirmations,
            "receipt": receipt,
        }

    def _rpc_call(self, method: str, params: list) -> Any:
        payload = json.dumps({"jsonrpc": "2.0", "method": method, "params": params, "id": 1})
        req = urllib.request.Request(
            self._rpc,
            data=payload.encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                body = json.loads(resp.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise BridgeError(
                BridgeErrorCode.CHAIN_UNCONFIGURED,
                f"Ethereum RPC error: {exc.reason}",
                http_status=503,
            ) from exc
        if "error" in body:
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED,
                f"Ethereum RPC {method} error: {body['error']}",
                http_status=502,
            )
        return body.get("result")

    def _get_receipt(self, tx_hash: str) -> Optional[Dict[str, Any]]:
        result = self._rpc_call("eth_getTransactionReceipt", [tx_hash])
        return result if result else None

    def _latest_block(self) -> int:
        result = self._rpc_call("eth_blockNumber", [])
        return int(result, 16) if result else 0

    def _confirmations(self, block_number: int) -> int:
        latest = self._latest_block()
        if latest <= 0:
            return 0
        return max(0, latest - block_number + 1)


class EthereumReceiptVerifier:
    """Verify an Ethereum receipt matches expected destination criteria."""

    @staticmethod
    def verify_destination(
        receipt: Dict[str, Any],
        *,
        expected_to: Optional[str] = None,
    ) -> None:
        if int(receipt.get("status", 0)) != 1:
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED,
                "Ethereum receipt status is not success.",
            )
        if expected_to:
            to_addr = (receipt.get("to") or "").lower()
            if to_addr and to_addr != expected_to.lower():
                raise BridgeError(
                    BridgeErrorCode.ACCOUNT_VALIDATION_FAILED,
                    "Ethereum receipt 'to' does not match expected destination.",
                )
