"""Tenant dashboard for usance LC trade finance."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from typing import Any, Dict

from .payment_trade_finance_usance_lc_manager_r467 import TradeFinanceUsanceLCManagerR467


class TradeFinanceUsanceLCDashboardR467:
    """Tenant-facing dashboard summary for usance LC records."""

    def __init__(self, manager: TradeFinanceUsanceLCManagerR467 | None = None) -> None:
        self._manager = manager or TradeFinanceUsanceLCManagerR467()

    def render(self) -> Dict[str, Any]:
        dashboard = self._manager.get_dashboard()
        dashboard.update(
            {
                "service": "TradeFinanceUsanceLCDashboardR467",
                "tenant_summary": {
                    "open_cases": dashboard["total"] - dashboard["status_breakdown"].get("SETTLED", 0),
                    "settled_cases": dashboard["status_breakdown"].get("SETTLED", 0),
                },
            }
        )
        return dashboard


__all__ = ["TradeFinanceUsanceLCDashboardR467"]