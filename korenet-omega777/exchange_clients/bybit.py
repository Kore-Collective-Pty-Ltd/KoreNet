"""Bybit exchange client."""

from __future__ import annotations

from decimal import Decimal

import httpx
import structlog

from .base import BaseExchangeClient, OrderBook, TradeResult

logger = structlog.get_logger(__name__)


class BybitClient(BaseExchangeClient):
    """Bybit exchange client implementation."""

    API_BASE = "https://api.bybit.com"

    def __init__(self, api_key: str, api_secret: str) -> None:
        super().__init__("bybit", api_key, api_secret)

    async def get_order_book(self, symbol: str, depth: int = 20) -> OrderBook:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.API_BASE}/v5/market/orderbook",
                params={"category": "spot", "symbol": symbol, "limit": depth},
            )
            resp.raise_for_status()
            data = resp.json()

        import time

        result = data.get("result", {})
        return OrderBook(
            exchange=self._exchange,
            symbol=symbol,
            bids=[(Decimal(b[0]), Decimal(b[1])) for b in result.get("b", [])],
            asks=[(Decimal(a[0]), Decimal(a[1])) for a in result.get("a", [])],
            timestamp=time.time(),
        )

    async def place_order(
        self, symbol: str, side: str, qty: Decimal, price: Decimal | None = None
    ) -> TradeResult:
        logger.info("bybit_order", symbol=symbol, side=side, qty=str(qty))
        return TradeResult(
            exchange=self._exchange, order_id="", symbol=symbol, side=side,
            filled_qty=Decimal("0"), avg_price=Decimal("0"), fee=Decimal("0"),
            status="pending", raw={},
        )

    async def cancel_order(self, order_id: str) -> bool:
        return True

    async def get_balance(self, asset: str) -> Decimal:
        return Decimal("0")
