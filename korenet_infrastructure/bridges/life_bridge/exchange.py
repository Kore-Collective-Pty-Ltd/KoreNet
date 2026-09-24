"""Vale + ExchangeLiquidity + Kraken execution lane for the L.I.F.E. Bridge.

Route pattern:
  Quote -> Lock (source escrow) -> Exchange Convert/Fill -> Withdraw ETH ->
  Finality -> Reconcile evidence -> Anchor -> Release

Fail-closed on any exchange, withdrawal, or finality uncertainty.
"""

from __future__ import annotations

import logging
import os
import time
from decimal import Decimal
from typing import Any, Callable, Dict, Optional

from .config import LifeBridgeConfig, resolve_ethereum_rpc
from .ethereum_finality import EthereumFinalityWatcher
from .exchange_client import ExchangeLiquidityClient, get_exchange_client
from . import metrics as bridge_metrics
from .models import (
    BridgeError,
    BridgeErrorCode,
    BridgeRequest,
    ChainTx,
)
from .state import BridgeStateStore, BridgeTransferStatus, get_state_store

logger = logging.getLogger("KoreNet.LifeBridge.Exchange")

_EXCHANGE_VENUE = "kraken"
_ORDER_POLL_INTERVAL_S = float(os.environ.get("LIFE_BRIDGE_ORDER_POLL_S", "2"))
_ORDER_POLL_MAX = int(os.environ.get("LIFE_BRIDGE_ORDER_POLL_MAX", "60"))
_WITHDRAWAL_POLL_INTERVAL_S = float(os.environ.get("LIFE_BRIDGE_WITHDRAWAL_POLL_S", "5"))
_WITHDRAWAL_POLL_MAX = int(os.environ.get("LIFE_BRIDGE_WITHDRAWAL_POLL_MAX", "120"))


class ValeExchangeExecutor:
    """Exchange-mediated bridge execution via ExchangeLiquidity.Module + Kraken."""

    def __init__(
        self,
        config: LifeBridgeConfig,
        *,
        client: Optional[ExchangeLiquidityClient] = None,
        state_store: Optional[BridgeStateStore] = None,
        event_publisher: Optional[Callable[..., str]] = None,
    ) -> None:
        self._config = config
        self._client = client or get_exchange_client()
        self._state = state_store or get_state_store()
        self._publish = event_publisher
        self._finality = EthereumFinalityWatcher(
            rpc_url=resolve_ethereum_rpc(),
            min_confirmations=config.corridors.get(
                "KORECHAIN-ETHEREUM"
            ).min_finality_confirmations
            if config.corridors.get("KORECHAIN-ETHEREUM")
            else 12,
        )

    def quote_route(
        self, request: BridgeRequest, *, target_asset: str = "ETH"
    ) -> Dict[str, Any]:
        """Non-binding exchange route quote (rate + liquidity check)."""
        bridge_metrics.record_exchange_request(_EXCHANGE_VENUE)
        rates = self._client.get_exchange_rates(
            request.asset_symbol, target_asset, ["kraken"]
        )
        if not rates.get("success", False):
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_ROUTE_FAILED,
                rates.get("errorMessage") or "Exchange rate lookup failed.",
                http_status=502,
            )
        best_ask = Decimal(str(rates.get("bestAsk") or "0"))
        if best_ask <= 0:
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_ROUTE_FAILED,
                "No valid exchange ask price for route.",
                http_status=422,
            )
        liquidity = self._client.get_kraken_balance(target_asset)
        available = Decimal(str(liquidity.get("availableBalance") or "0"))
        estimated_out = request.amount / best_ask if best_ask else Decimal("0")
        if available < estimated_out:
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_INSUFFICIENT_LIQUIDITY,
                f"Insufficient {target_asset} on Kraken "
                f"(need ~{estimated_out}, have {available}).",
                http_status=422,
                context={"available": str(available), "required": str(estimated_out)},
            )
        return {
            "venue": _EXCHANGE_VENUE,
            "quotedRate": str(best_ask),
            "estimatedOut": str(estimated_out),
            "targetAsset": target_asset,
        }

    def execute(
        self,
        request: BridgeRequest,
        *,
        source_lock_tx: Optional[ChainTx] = None,
        target_asset: str = "ETH",
        network: str = "ethereum",
    ) -> Dict[str, Any]:
        """Full exchange lane: order -> fill -> withdraw -> finality."""
        start = time.monotonic()
        transfer_id = request.transfer_id
        record = self._state.get(transfer_id)
        if record and record.settlement_status == BridgeTransferStatus.SOURCE_LOCKED:
            self._state.transition(transfer_id, BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED)
        elif (
            record
            and record.settlement_status == BridgeTransferStatus.SETTLEMENT_PENDING
        ):
            self._state.transition(
                transfer_id, BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED
            )
        elif record is None or record.settlement_status not in (
            BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED,
            BridgeTransferStatus.SOURCE_LOCKED,
        ):
            self._state.transition(
                transfer_id, BridgeTransferStatus.EXCHANGE_EXECUTION_STARTED
            )
        self._emit("bridge.exchange.execution.started", request, {"venue": _EXCHANGE_VENUE})

        quote = self.quote_route(request, target_asset=target_asset)
        self._state.transition(
            transfer_id,
            BridgeTransferStatus.EXCHANGE_ROUTE_QUOTED,
            updates={"quoted_rate": Decimal(quote["quotedRate"])},
        )
        self._emit(
            "bridge.route.quoted",
            request,
            quote,
        )

        # Place market/limit order to convert source asset exposure to ETH
        client_order_id = f"LIFE-{transfer_id}"
        order_side = "buy" if request.direction.value == "KORECHAIN_TO_ETHEREUM" else "sell"
        volume = request.amount
        with bridge_metrics.timed_exchange_order(_EXCHANGE_VENUE):
            order = self._client.place_kraken_order(
                base_asset=target_asset,
                quote_asset=request.asset_symbol,
                side=order_side,
                order_type=os.environ.get("LIFE_BRIDGE_EXCHANGE_ORDER_TYPE", "market"),
                volume=volume,
                price=None,
                client_order_id=client_order_id,
            )
        if not order.get("success", False):
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_ORDER_REJECTED,
                order.get("errorMessage") or "Kraken order rejected.",
                http_status=422,
            )
        order_id = str(order.get("orderId") or "")
        self._state.transition(
            transfer_id,
            BridgeTransferStatus.EXCHANGE_ORDER_SUBMITTED,
            updates={
                "exchange_order_id": order_id,
                "exchange_order_status": order.get("status", "SUBMITTED"),
                "exchange_venue": _EXCHANGE_VENUE,
            },
        )
        self._emit(
            "bridge.exchange.order.submitted",
            request,
            {"orderId": order_id, "status": order.get("status")},
        )

        filled = self._wait_order_fill(order_id)
        executed_rate = Decimal(str(filled.get("averagePrice") or quote["quotedRate"]))
        eth_amount = Decimal(str(filled.get("filledQuantity") or "0"))
        if eth_amount <= 0:
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_ORDER_REJECTED,
                "Exchange order did not fill.",
                http_status=422,
            )
        self._state.transition(
            transfer_id,
            BridgeTransferStatus.EXCHANGE_ORDER_FILLED,
            updates={
                "exchange_order_status": filled.get("status", "FILLED"),
                "executed_rate": executed_rate,
            },
        )
        self._emit(
            "bridge.exchange.order.filled",
            request,
            {"orderId": order_id, "filledQuantity": str(eth_amount), "rate": str(executed_rate)},
        )

        # Withdraw ETH to destination wallet
        withdrawal_key = os.environ.get(
            "ExchangeLiquidity__Kraken__WithdrawalKey",
            os.environ.get("KRAKEN_ETH_WITHDRAWAL_KEY", ""),
        ).strip() or None
        with bridge_metrics.timed_exchange_withdrawal(_EXCHANGE_VENUE):
            withdrawal = self._client.withdraw_from_kraken(
                asset=target_asset,
                amount=eth_amount,
                destination_address=request.to_address,
                network=network,
                withdrawal_key=withdrawal_key,
            )
        if not withdrawal.get("success", False):
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_WITHDRAWAL_FAILED,
                withdrawal.get("errorMessage") or "Kraken withdrawal failed.",
                http_status=422,
            )
        withdrawal_ref = str(withdrawal.get("withdrawalId") or "")
        self._state.transition(
            transfer_id,
            BridgeTransferStatus.EXCHANGE_WITHDRAWAL_SUBMITTED,
            updates={
                "exchange_withdrawal_ref": withdrawal_ref,
                "exchange_fees": Decimal(str(withdrawal.get("fee") or "0")),
            },
        )
        self._emit(
            "bridge.exchange.withdrawal.submitted",
            request,
            {"withdrawalRef": withdrawal_ref, "amount": str(eth_amount)},
        )

        confirmed = self._wait_withdrawal_confirm(target_asset, withdrawal_ref)
        dest_tx_hash = str(confirmed.get("txHash") or withdrawal.get("txHash") or "")
        if not dest_tx_hash:
            raise BridgeError(
                BridgeErrorCode.EXCHANGE_WITHDRAWAL_TIMEOUT,
                "Withdrawal confirmed without tx hash.",
                http_status=422,
            )
        self._state.transition(
            transfer_id,
            BridgeTransferStatus.EXCHANGE_WITHDRAWAL_CONFIRMED,
            updates={"destination_tx_hash": dest_tx_hash},
        )
        self._emit(
            "bridge.exchange.withdrawal.confirmed",
            request,
            {"withdrawalRef": withdrawal_ref, "txHash": dest_tx_hash},
        )

        # Destination chain finality
        finality = self._finality.wait_for_finality(dest_tx_hash)
        confirmations = int(finality.get("confirmations") or 0)
        self._state.transition(
            transfer_id,
            BridgeTransferStatus.DESTINATION_FINALITY_CONFIRMED,
            updates={"finality_status": f"CONFIRMED:{confirmations}"},
        )
        self._emit(
            "bridge.destination.finality.confirmed",
            request,
            {"txHash": dest_tx_hash, "confirmations": confirmations},
        )

        dest_tx = ChainTx(
            action="exchange_withdraw",
            chain_id=self._config.ethereum_chain_id,
            tx_hash=dest_tx_hash,
            block_number=int(finality.get("blockNumber") or 0),
            confirmations=confirmations,
            evidence={
                "orderId": order_id,
                "withdrawalRef": withdrawal_ref,
                "amountEth": str(eth_amount),
                "executedRate": str(executed_rate),
                "venue": _EXCHANGE_VENUE,
            },
        )
        source_tx = source_lock_tx or ChainTx(
            action="source_lock",
            chain_id=self._config.korechain_chain_id,
            tx_hash=str((request.metadata or {}).get("source_tx_hash") or ""),
            block_number=0,
            confirmations=0,
            evidence={"escrow": True},
        )

        evidence = {
            "quote": quote,
            "orderId": order_id,
            "withdrawalRef": withdrawal_ref,
            "destTxHash": dest_tx_hash,
            "executedRate": str(executed_rate),
            "exchangeFees": str(withdrawal.get("fee") or "0"),
            "confirmations": confirmations,
        }
        bridge_metrics.record_exchange_completed(_EXCHANGE_VENUE, time.monotonic() - start)
        return {
            "sourceTx": source_tx,
            "destTx": dest_tx,
            "confirmations": confirmations,
            "driftBps": 0,
            "evidence": evidence,
        }

    def _wait_order_fill(self, order_id: str) -> Dict[str, Any]:
        for _ in range(_ORDER_POLL_MAX):
            status = self._client.get_kraken_order_status(order_id)
            if not status.get("success", False):
                time.sleep(_ORDER_POLL_INTERVAL_S)
                continue
            st = str(status.get("status") or "").upper()
            filled_qty = Decimal(str(status.get("filledQuantity") or "0"))
            if st in ("CLOSED", "FILLED") or filled_qty > 0:
                return status
            if st in ("CANCELED", "CANCELLED", "REJECTED", "EXPIRED"):
                raise BridgeError(
                    BridgeErrorCode.EXCHANGE_ORDER_REJECTED,
                    f"Order {order_id} ended in state {st}.",
                )
            time.sleep(_ORDER_POLL_INTERVAL_S)
        raise BridgeError(
            BridgeErrorCode.EXCHANGE_ORDER_REJECTED,
            f"Order {order_id} fill timeout.",
            http_status=504,
        )

    def _wait_withdrawal_confirm(self, asset: str, withdrawal_ref: str) -> Dict[str, Any]:
        for _ in range(_WITHDRAWAL_POLL_MAX):
            status = self._client.get_kraken_withdrawal_status(asset, withdrawal_ref)
            if not status.get("success", False):
                time.sleep(_WITHDRAWAL_POLL_INTERVAL_S)
                continue
            st = str(status.get("status") or "").upper()
            if st in ("SUCCESS", "SETTLED", "COMPLETED", "CONFIRMED"):
                return status
            if st in ("FAILED", "CANCELED", "CANCELLED"):
                raise BridgeError(
                    BridgeErrorCode.EXCHANGE_WITHDRAWAL_FAILED,
                    f"Withdrawal {withdrawal_ref} failed: {st}.",
                )
            time.sleep(_WITHDRAWAL_POLL_INTERVAL_S)
        raise BridgeError(
            BridgeErrorCode.EXCHANGE_WITHDRAWAL_TIMEOUT,
            f"Withdrawal {withdrawal_ref} confirmation timeout.",
            http_status=504,
        )

    def _emit(self, event_type: str, request: BridgeRequest, data: Dict[str, Any]) -> None:
        if self._publish is None:
            return
        payload = {
            "transferId": request.transfer_id,
            "correlationId": request.correlation_id,
            **data,
        }
        try:
            self._publish(event_type, payload)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Exchange event publish failed for %s: %s", event_type, exc)
