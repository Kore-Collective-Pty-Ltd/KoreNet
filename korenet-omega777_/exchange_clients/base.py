"""Base exchange client interface."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from typing import Any


@dataclass
class OrderBook:
    exchange: str
    symbol: str
    bids: list[tuple[Decimal, Decimal]]  # (price, qty)
    asks: list[tuple[Decimal, Decimal]]
    timestamp: float

    @property
    def best_bid(self) -> Decimal:
        return self.bids[0][0] if self.bids else Decimal("0")

    @property
    def best_ask(self) -> Decimal:
        return self.asks[0][0] if self.asks else Decimal("0")

    @property
    def bid_depth_usd(self) -> Decimal:
        return sum(p * q for p, q in self.bids)

    @property
    def ask_depth_usd(self) -> Decimal:
        return sum(p * q for p, q in self.asks)


@dataclass
class TradeResult:
    exchange: str
    order_id: str
    symbol: str
    side: str
    filled_qty: Decimal
    avg_price: Decimal
    fee: Decimal
    status: str
    raw: dict[str, Any]


class BaseExchangeClient(ABC):
    """Abstract base for all exchange clients."""

    def __init__(self, exchange_name: str, api_key: str, api_secret: str) -> None:
        self._exchange = exchange_name
        self._api_key = api_key
        self._api_secret = api_secret

    @property
    def name(self) -> str:
        return self._exchange

    @abstractmethod
    async def get_order_book(self, symbol: str, depth: int = 20) -> OrderBook:
        ...

    @abstractmethod
    async def place_order(
        self, symbol: str, side: str, qty: Decimal, price: Decimal | None = None
    ) -> TradeResult:
        ...

    @abstractmethod
    async def cancel_order(self, order_id: str) -> bool:
        ...

    @abstractmethod
    async def get_balance(self, asset: str) -> Decimal:
        ...
