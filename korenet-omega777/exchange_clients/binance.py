"""Binance exchange client."""

from __future__ import annotations

from decimal import Decimal

import httpx
import structlog

from .base import BaseExchangeClient, OrderBook, TradeResult

logger = structlog.get_logger(__name__)


class BinanceClient(BaseExchangeClient):
    """Binance exchange client implementation."""

    API_BASE = "https://api.binance.com"

    def __init__(self, api_key: str, api_secret: str) -> None:
        super().__init__("binance", api_key, api_secret)

    async def get_order_book(self, symbol: str, depth: int = 20) -> OrderBook:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.API_BASE}/api/v3/depth",
                params={"symbol": symbol, "limit": depth},
            )
            resp.raise_for_status()
            data = resp.json()

        import time

        return OrderBook(
            exchange=self._exchange,
            symbol=symbol,
            bids=[(Decimal(p), Decimal(q)) for p, q in data["bids"]],
            asks=[(Decimal(p), Decimal(q)) for p, q in data["asks"]],
            timestamp=time.time(),
        )

    async def place_order(
        self, symbol: str, side: str, qty: Decimal, price: Decimal | None = None
    ) -> TradeResult:
        # Production implementation would sign and submit to Binance API
        logger.info("binance_order", symbol=symbol, side=side, qty=str(qty))
        return TradeResult(
            exchange=self._exchange,
            order_id="",
            symbol=symbol,
            side=side,
            filled_qty=Decimal("0"),
            avg_price=Decimal("0"),
            fee=Decimal("0"),
            status="pending",
            raw={},
        )

    async def cancel_order(self, order_id: str) -> bool:
        logger.info("binance_cancel", order_id=order_id)
        return True

    async def get_balance(self, asset: str) -> Decimal:
        # Would call /api/v3/account with signature
        return Decimal("0")
