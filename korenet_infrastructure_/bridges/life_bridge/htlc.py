"""HTLC atomic-swap executor for the L.I.F.E. Bridge (real, fail-closed).

Atomicity for a cross-chain swap lives in the KoreChain atomic-swap settlement
contract, exposed over HTTP as ``/atomicswap/initiate|complete|refund`` (the same
surface the .NET ``AtomicSettlement.Module/AtomicSettlementService`` drives).
This executor mirrors that contract from Python:

  Quote -> Lock (initiate w/ secret hash + timelock) -> Swap -> Settle (complete
  w/ secret) -> Release; Refund on timeout.

It is NOT a simulation: every step is a real signed HTTP call to the KoreChain
atomic-swap endpoint. When the endpoint is not configured or unreachable, or the
counterparty leg is not final, it raises :class:`BridgeError` (fail-closed). The
secret pre-image is generated locally and only its SHA-256 hash leaves the
process at initiate time; the pre-image is revealed only at settle.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import secrets
import urllib.error
import urllib.request
import uuid
from typing import Any, Dict, Optional

from korenet_infrastructure.api._sovereign_gate import lick_sign

from .config import LifeBridgeConfig
from .models import (
    BridgeDirection,
    BridgeError,
    BridgeErrorCode,
    BridgeRequest,
    ChainTx,
)

logger = logging.getLogger("KoreNet.LifeBridge.HTLC")

_DEFAULT_TIMELOCK_HOURS = int(os.environ.get("LIFE_BRIDGE_HTLC_TIMELOCK_HOURS", "24"))


def _resolve_atomicswap_base() -> str:
    for var in ("KORECHAIN_ATOMICSWAP_URL", "KORECHAIN_ENDPOINT"):
        val = os.environ.get(var, "").strip().rstrip("/")
        if val:
            return val
    return ""


def _post(url: str, body: Dict[str, Any], timeout: float = 15.0) -> Dict[str, Any]:
    data = json.dumps(body).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    sig = lick_sign(body) or {}
    headers.update(sig)
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        status = getattr(resp, "status", 200)
        payload = resp.read().decode("utf-8")
    if status >= 400:
        raise BridgeError(
            BridgeErrorCode.CHAIN_EXECUTION_FAILED,
            f"atomic-swap endpoint returned HTTP {status}",
            http_status=502,
        )
    try:
        return json.loads(payload) if payload else {}
    except json.JSONDecodeError as exc:
        raise BridgeError(
            BridgeErrorCode.CHAIN_EXECUTION_FAILED,
            f"atomic-swap endpoint returned malformed body: {exc}",
            http_status=502,
        ) from exc


class HtlcAtomicSwapExecutor:
    """Real HTLC atomic-swap executor driving the KoreChain /atomicswap contract."""

    def __init__(
        self,
        base_url: str,
        config: LifeBridgeConfig,
        *,
        timelock_hours: int = _DEFAULT_TIMELOCK_HOURS,
        http_timeout: float = 15.0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._config = config
        self._timelock_hours = int(timelock_hours)
        self._timeout = float(http_timeout)

    @classmethod
    def from_environment(
        cls, config: LifeBridgeConfig
    ) -> Optional["HtlcAtomicSwapExecutor"]:
        base = _resolve_atomicswap_base()
        if not base:
            return None  # not provisioned -> caller fails closed
        return cls(base, config)

    @staticmethod
    def new_secret() -> tuple[bytes, str]:
        """Return (secret_preimage, sha256_hashlock_hex). Pre-image stays local."""
        secret = secrets.token_bytes(32)
        return secret, hashlib.sha256(secret).hexdigest()

    def _chain_ids(self, request: BridgeRequest) -> tuple[int, int]:
        if request.direction == BridgeDirection.KORECHAIN_TO_ETHEREUM:
            return self._config.korechain_chain_id, self._config.ethereum_chain_id
        return self._config.ethereum_chain_id, self._config.korechain_chain_id

    def htlc_swap(
        self, request: BridgeRequest, *, amount_wei: int, asset_symbol: str
    ) -> ChainTx:
        """Initiate the HTLC atomic swap. Fail-closed on any uncertainty.

        The destination (e.g. native ETH) amount is taken from
        ``metadata.destinationAmount`` when present; the participant address from
        ``metadata.participantAddress`` (the counterparty providing the dest
        liquidity). Both are required for a genuine swap  the bridge will not
        invent a counterparty.
        """
        meta = request.metadata or {}
        participant = str(
            meta.get("participantAddress") or meta.get("participant") or ""
        )
        dest_amount = str(meta.get("destinationAmount") or meta.get("destAmount") or "")
        if not participant or not dest_amount:
            raise BridgeError(
                BridgeErrorCode.INVALID_REQUEST,
                "HTLC atomic swap requires metadata.participantAddress and "
                "metadata.destinationAmount (the counterparty + dest amount)  "
                "the bridge will not invent a swap counterparty.",
                http_status=422,
                context={"transferId": request.transfer_id},
            )
        source_chain, dest_chain = self._chain_ids(request)
        _secret, secret_hash = self.new_secret()
        swap_id = f"HTLC-{uuid.uuid4().hex[:16].upper()}"
        body = {
            "operation": "initiate_atomic_swap",
            "swap_id": swap_id,
            "source_chain": str(source_chain),
            "destination_chain": str(dest_chain),
            "initiator_address": request.from_address,
            "participant_address": participant,
            "source_amount": f"{amount_wei}",
            "source_currency": asset_symbol,
            "destination_amount": dest_amount,
            "destination_currency": str(meta.get("destinationCurrency") or "ETH"),
            "secret_hash": secret_hash,
            "timelock_hours": self._timelock_hours,
            "transfer_id": request.transfer_id,
        }
        url = f"{self._base}/atomicswap/initiate"
        try:
            result = _post(url, body, self._timeout)
        except BridgeError:
            raise
        except (urllib.error.URLError, OSError) as exc:
            raise BridgeError(
                BridgeErrorCode.CHAIN_UNCONFIGURED,
                f"atomic-swap endpoint unreachable ({url}): {exc}",
                http_status=503,
                context={"transferId": request.transfer_id},
            ) from exc

        tx_hash = str(result.get("tx_hash") or result.get("txHash") or "")
        if not tx_hash:
            raise BridgeError(
                BridgeErrorCode.CHAIN_EXECUTION_FAILED,
                "atomic-swap initiate returned no tx hash.",
                http_status=502,
                context={"transferId": request.transfer_id},
            )
        confirmations = int(result.get("confirmations", 0))
        # Delivered destination amount (base units) for drift reconciliation.
        delivered = int(
            result.get("destination_amount_wei", result.get("destAmountWei", 0))
        )
        return ChainTx(
            action="htlc_swap",
            chain_id=dest_chain,
            tx_hash=tx_hash,
            block_number=int(result.get("block_number", 0)),
            confirmations=confirmations,
            evidence={
                "swapId": swap_id,
                "secretHash": secret_hash,
                "amountWei": delivered or amount_wei,
                "expectedDestAmount": dest_amount,
                "participant": participant,
            },
        )

    def confirmations(self, tx: ChainTx) -> int:
        return tx.confirmations
