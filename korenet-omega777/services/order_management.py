"""Order Management System — Tracks open orders across all exchanges.

Manages the lifecycle of orders placed by the arbitrage, liquidity, and routing bots:
- Order submission → confirmation → fill → settlement
- Partial fill tracking
- Timeout/cancel management
- P&L attribution per strategy
"""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class OrderState(str, Enum):
    PENDING = "pending"
    OPEN = "open"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    REJECTED = "rejected"


class Strategy(str, Enum):
    ARBITRAGE = "arbitrage"
    LIQUIDITY = "liquidity"
    ROUTING = "routing"
    REBALANCE = "rebalance"
    CORRIDOR = "corridor"


@dataclass
class ManagedOrder:
    order_id: str
    exchange: str
    symbol: str
    side: str
    qty: Decimal
    price: Decimal
    strategy: Strategy
    state: OrderState = OrderState.PENDING
    filled_qty: Decimal = Decimal("0")
    avg_fill_price: Decimal = Decimal("0")
    fees_paid: Decimal = Decimal("0")
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    exchange_order_id: str | None = None
    ttl_s: int = 300  # 5 min default

    @property
    def fill_pct(self) -> Decimal:
        if self.qty == 0:
            return Decimal("0")
        return (self.filled_qty / self.qty) * 100

    @property
    def is_terminal(self) -> bool:
        return self.state in (OrderState.FILLED, OrderState.CANCELLED, OrderState.EXPIRED, OrderState.REJECTED)

    @property
    def is_expired(self) -> bool:
        return not self.is_terminal and (time.time() - self.created_at) > self.ttl_s

    @property
    def notional_usd(self) -> Decimal:
        return self.qty * self.price

    @property
    def realized_pnl(self) -> Decimal:
        if self.filled_qty == 0:
            return Decimal("0")
        if self.side == "buy":
            return (self.price - self.avg_fill_price) * self.filled_qty - self.fees_paid
        else:
            return (self.avg_fill_price - self.price) * self.filled_qty - self.fees_paid


class OrderManagementSystem:
    """Centralized order tracking for all Omega777 strategies."""

    def __init__(self, max_open_orders: int = 500) -> None:
        self._max_open = max_open_orders
        self._orders: dict[str, ManagedOrder] = {}
        self._order_counter: int = 0

    def submit(self, exchange: str, symbol: str, side: str, qty: Decimal,
               price: Decimal, strategy: Strategy, ttl_s: int = 300) -> ManagedOrder:
        """Submit a new order for tracking."""
        open_count = sum(1 for o in self._orders.values() if not o.is_terminal)
        if open_count >= self._max_open:
            raise ValueError(f"max open orders ({self._max_open}) reached")

        self._order_counter += 1
        order_id = f"OMG-{self._order_counter:06d}"
        order = ManagedOrder(
            order_id=order_id, exchange=exchange, symbol=symbol,
            side=side, qty=qty, price=price, strategy=strategy, ttl_s=ttl_s,
        )
        self._orders[order_id] = order
        logger.info("order_submitted", order_id=order_id, exchange=exchange, strategy=strategy.value)
        return order

    def confirm(self, order_id: str, exchange_order_id: str) -> None:
        """Mark order as confirmed/open on exchange."""
        order = self._get(order_id)
        order.state = OrderState.OPEN
        order.exchange_order_id = exchange_order_id
        order.updated_at = time.time()

    def fill(self, order_id: str, filled_qty: Decimal, fill_price: Decimal, fee: Decimal = Decimal("0")) -> None:
        """Record a fill (partial or complete)."""
        order = self._get(order_id)
        prev_filled = order.filled_qty
        order.filled_qty += filled_qty
        order.fees_paid += fee

        # Recalculate VWAP fill price
        if order.filled_qty > 0:
            order.avg_fill_price = (
                (prev_filled * order.avg_fill_price + filled_qty * fill_price) / order.filled_qty
            )

        if order.filled_qty >= order.qty:
            order.state = OrderState.FILLED
        else:
            order.state = OrderState.PARTIAL

        order.updated_at = time.time()
        logger.info("order_filled", order_id=order_id, filled=str(filled_qty), total_filled=str(order.filled_qty))

    def cancel(self, order_id: str) -> None:
        order = self._get(order_id)
        if order.is_terminal:
            return
        order.state = OrderState.CANCELLED
        order.updated_at = time.time()

    def expire_stale(self) -> list[str]:
        """Expire orders past their TTL. Returns expired order IDs."""
        expired: list[str] = []
        for order in self._orders.values():
            if order.is_expired:
                order.state = OrderState.EXPIRED
                order.updated_at = time.time()
                expired.append(order.order_id)
        if expired:
            logger.info("orders_expired", count=len(expired))
        return expired

    def get_open_orders(self, exchange: str | None = None, strategy: Strategy | None = None) -> list[ManagedOrder]:
        return [
            o for o in self._orders.values()
            if not o.is_terminal
            and (exchange is None or o.exchange == exchange)
            and (strategy is None or o.strategy == strategy)
        ]

    def get_pnl_by_strategy(self) -> dict[str, Decimal]:
        pnl: dict[str, Decimal] = defaultdict(Decimal)
        for order in self._orders.values():
            if order.state == OrderState.FILLED:
                pnl[order.strategy.value] += order.realized_pnl
        return dict(pnl)

    def get_stats(self) -> dict:
        total = len(self._orders)
        open_orders = [o for o in self._orders.values() if not o.is_terminal]
        filled = [o for o in self._orders.values() if o.state == OrderState.FILLED]
        return {
            "total_orders": total,
            "open_orders": len(open_orders),
            "filled_orders": len(filled),
            "total_volume_usd": str(sum(o.notional_usd for o in filled)),
            "total_fees_usd": str(sum(o.fees_paid for o in self._orders.values())),
            "pnl_by_strategy": {k: str(v) for k, v in self.get_pnl_by_strategy().items()},
            "orders_by_exchange": {
                ex: sum(1 for o in open_orders if o.exchange == ex)
                for ex in set(o.exchange for o in open_orders)
            },
        }

    def _get(self, order_id: str) -> ManagedOrder:
        order = self._orders.get(order_id)
        if not order:
            raise ValueError(f"order {order_id} not found")
        return order
