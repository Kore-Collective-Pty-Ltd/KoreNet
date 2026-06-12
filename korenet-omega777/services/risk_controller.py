"""Risk Controller — Pre-trade and system-level risk management.

Stop system if:
- NAV mismatch (calculated vs reported)
- Reserve breach (ratio < minimum)
- Liquidity collapse (depth below threshold)

Before any trade:
- Validate balances
- Enforce slippage limits
- Enforce max order size
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import Enum

import structlog

logger = structlog.get_logger(__name__)


class RiskLevel(str, Enum):
    NORMAL = "normal"
    ELEVATED = "elevated"
    CRITICAL = "critical"
    HALTED = "halted"


@dataclass
class RiskCheck:
    name: str
    passed: bool
    message: str
    level: RiskLevel = RiskLevel.NORMAL


class RiskController:
    """System-wide risk management for Omega777."""

    def __init__(
        self,
        max_slippage_bps: int = 50,
        max_order_size_usd: Decimal = Decimal("10_000_000"),
        min_reserve_ratio: Decimal = Decimal("1.0"),
        min_liquidity_depth_usd: Decimal = Decimal("500_000"),
        max_nav_deviation_bps: int = 100,
    ) -> None:
        self._max_slippage_bps = max_slippage_bps
        self._max_order_size_usd = max_order_size_usd
        self._min_reserve_ratio = min_reserve_ratio
        self._min_liquidity_depth_usd = min_liquidity_depth_usd
        self._max_nav_deviation_bps = max_nav_deviation_bps
        self._halted = False
        self._risk_level = RiskLevel.NORMAL

    @property
    def is_halted(self) -> bool:
        return self._halted

    @property
    def risk_level(self) -> RiskLevel:
        return self._risk_level

    def check_pre_trade(
        self,
        order_size_usd: Decimal,
        available_balance_usd: Decimal,
        estimated_slippage_bps: int,
    ) -> list[RiskCheck]:
        """Run pre-trade risk checks."""
        checks: list[RiskCheck] = []

        # System halt check
        if self._halted:
            checks.append(RiskCheck("system_halt", False, "system is halted", RiskLevel.HALTED))
            return checks

        # Balance check
        if order_size_usd > available_balance_usd:
            checks.append(RiskCheck(
                "balance", False,
                f"insufficient balance: {available_balance_usd} < {order_size_usd}",
                RiskLevel.CRITICAL,
            ))
        else:
            checks.append(RiskCheck("balance", True, "sufficient balance"))

        # Max order size
        if order_size_usd > self._max_order_size_usd:
            checks.append(RiskCheck(
                "max_order_size", False,
                f"order {order_size_usd} exceeds max {self._max_order_size_usd}",
                RiskLevel.ELEVATED,
            ))
        else:
            checks.append(RiskCheck("max_order_size", True, "within size limits"))

        # Slippage
        if estimated_slippage_bps > self._max_slippage_bps:
            checks.append(RiskCheck(
                "slippage", False,
                f"slippage {estimated_slippage_bps}bps exceeds max {self._max_slippage_bps}bps",
                RiskLevel.ELEVATED,
            ))
        else:
            checks.append(RiskCheck("slippage", True, "within slippage limits"))

        return checks

    def check_system_health(
        self,
        reserve_ratio: Decimal,
        total_liquidity_depth_usd: Decimal,
        nav_calculated: Decimal,
        nav_reported: Decimal,
    ) -> list[RiskCheck]:
        """Run system-level health checks."""
        checks: list[RiskCheck] = []

        # Reserve ratio
        if reserve_ratio < self._min_reserve_ratio:
            checks.append(RiskCheck(
                "reserve_breach", False,
                f"reserve ratio {reserve_ratio} < minimum {self._min_reserve_ratio}",
                RiskLevel.CRITICAL,
            ))
            self._trigger_halt("reserve breach")
        else:
            checks.append(RiskCheck("reserve_ratio", True, f"ratio={reserve_ratio}"))

        # Liquidity depth
        if total_liquidity_depth_usd < self._min_liquidity_depth_usd:
            checks.append(RiskCheck(
                "liquidity_collapse", False,
                f"depth {total_liquidity_depth_usd} < min {self._min_liquidity_depth_usd}",
                RiskLevel.CRITICAL,
            ))
            self._trigger_halt("liquidity collapse")
        else:
            checks.append(RiskCheck("liquidity_depth", True, "adequate depth"))

        # NAV mismatch
        if nav_reported > 0:
            deviation_bps = int(abs(nav_calculated - nav_reported) / nav_reported * 10000)
            if deviation_bps > self._max_nav_deviation_bps:
                checks.append(RiskCheck(
                    "nav_mismatch", False,
                    f"NAV deviation {deviation_bps}bps exceeds max {self._max_nav_deviation_bps}bps",
                    RiskLevel.CRITICAL,
                ))
                self._trigger_halt("NAV mismatch")
            else:
                checks.append(RiskCheck("nav_consistency", True, f"deviation={deviation_bps}bps"))

        return checks

    def _trigger_halt(self, reason: str) -> None:
        self._halted = True
        self._risk_level = RiskLevel.HALTED
        logger.critical("system_halted", reason=reason)

    def resume(self) -> None:
        self._halted = False
        self._risk_level = RiskLevel.NORMAL
        logger.info("system_resumed")

    def get_status(self) -> dict:
        return {
            "halted": self._halted,
            "risk_level": self._risk_level,
            "limits": {
                "max_slippage_bps": self._max_slippage_bps,
                "max_order_size_usd": str(self._max_order_size_usd),
                "min_reserve_ratio": str(self._min_reserve_ratio),
                "min_liquidity_depth_usd": str(self._min_liquidity_depth_usd),
                "max_nav_deviation_bps": self._max_nav_deviation_bps,
            },
        }
