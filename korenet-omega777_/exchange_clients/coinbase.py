"""Coinbase exchange client."""

from __future__ import annotations

from decimal import Decimal

import httpx
import structlog

from .base import BaseExchangeClient, OrderBook, TradeResult

logger = structlog.get_logger(__name__)


class CoinbaseClient(BaseExchangeClient):
    """Coinbase exchange client implementation."""

    API_BASE = "https://api.coinbase.com"

    def __init__(self, api_key: str, api_secret: str) -> None:
        super().__init__("coinbase", api_key, api_secret)

    async def get_order_book(self, symbol: str, depth: int = 20) -> OrderBook:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.API_BASE}/api/v3/brokerage/market/product_book", params={"product_id": symbol})
            resp.raise_for_status()
            data = resp.json()

        import time

        pricebook = data.get("pricebook", {})
        return OrderBook(
            exchange=self._exchange,
            symbol=symbol,
            bids=[(Decimal(b["price"]), Decimal(b["size"])) for b in pricebook.get("bids", [])[:depth]],
            asks=[(Decimal(a["price"]), Decimal(a["size"])) for a in pricebook.get("asks", [])[:depth]],
            timestamp=time.time(),
        )

    async def place_order(
        self, symbol: str, side: str, qty: Decimal, price: Decimal | None = None
    ) -> TradeResult:
        logger.info("coinbase_order", symbol=symbol, side=side, qty=str(qty))
        return TradeResult(
            exchange=self._exchange, order_id="", symbol=symbol, side=side,
            filled_qty=Decimal("0"), avg_price=Decimal("0"), fee=Decimal("0"),
            status="pending", raw={},
        )

    async def cancel_order(self, order_id: str) -> bool:
        return True

    async def get_balance(self, asset: str) -> Decimal:
        return Decimal("0")
