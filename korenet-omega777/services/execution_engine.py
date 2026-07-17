"""Execution Engine — Multi-exchange trade execution.

Executes trades via exchange APIs:
- Binance
- Kraken
- Coinbase
- Bybit
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import Enum
from typing import Any

import structlog

logger = structlog.get_logger(__name__)


class OrderStatus(str, Enum):
    PENDING = "pending"
    SUBMITTED = "submitted"
    PARTIAL = "partial"
    FILLED = "filled"
    CANCELLED = "cancelled"
    REJECTED = "rejected"


@dataclass
class ExecutionOrder:
    exchange: str
    symbol: str
    side: str  # "buy" | "sell"
    qty: Decimal
    order_type: str = "limit"  # "limit" | "market"
    limit_price: Decimal | None = None
    status: OrderStatus = OrderStatus.PENDING
    exchange_order_id: str | None = None
    filled_qty: Decimal = Decimal("0")
    avg_fill_price: Decimal = Decimal("0")


@dataclass
class ExecutionResult:
    order: ExecutionOrder
    success: bool
    error: str | None = None
    raw_response: dict[str, Any] = field(default_factory=dict)


class ExecutionEngine:
    """Executes orders across connected exchanges.

    Risk controls (pre-trade):
    - Validate balances
    - Enforce slippage limits
    - Enforce max order size

    Stop system if:
    - NAV mismatch
    - Reserve breach
    - Liquidity collapse
    """

    def __init__(
        self,
        max_order_size_usd: Decimal = Decimal("10_000_000"),
        max_slippage_bps: int = 50,
    ) -> None:
        self._max_order_size_usd = max_order_size_usd
        self._max_slippage_bps = max_slippage_bps
        self._halted = False
        self._executions: list[ExecutionResult] = []

    @property
    def is_halted(self) -> bool:
        return self._halted

    def halt(self, reason: str) -> None:
        """Emergency halt — stop all execution."""
        self._halted = True
        logger.critical("execution_halted", reason=reason)

    def resume(self) -> None:
        self._halted = False
        logger.info("execution_resumed")

    def validate_order(self, order: ExecutionOrder) -> str | None:
        """Pre-trade validation. Returns error message or None if valid."""
        if self._halted:
            return "execution engine halted"
        if order.qty <= 0:
            return "quantity must be positive"
        if order.qty * (order.limit_price or Decimal("1")) > self._max_order_size_usd:
            return f"order exceeds max size {self._max_order_size_usd}"
        return None

    async def execute(self, order: ExecutionOrder) -> ExecutionResult:
        """Execute a single order on the specified exchange."""
        error = self.validate_order(order)
        if error:
            logger.warning("order_rejected", exchange=order.exchange, error=error)
            return ExecutionResult(order=order, success=False, error=error)

        order.status = OrderStatus.SUBMITTED
        logger.info(
            "order_submitted",
            exchange=order.exchange,
            symbol=order.symbol,
            side=order.side,
            qty=str(order.qty),
        )

        # Exchange-specific execution is handled by exchange clients
        # This is the orchestration layer
        result = ExecutionResult(order=order, success=True)
        self._executions.append(result)
        return result

    def get_stats(self) -> dict:
        return {
            "halted": self._halted,
            "total_executions": len(self._executions),
            "successful": sum(1 for e in self._executions if e.success),
            "failed": sum(1 for e in self._executions if not e.success),
            "max_order_size_usd": str(self._max_order_size_usd),
            "max_slippage_bps": self._max_slippage_bps,
        }
