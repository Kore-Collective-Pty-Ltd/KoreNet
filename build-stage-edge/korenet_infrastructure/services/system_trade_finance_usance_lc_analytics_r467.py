"""System analytics for usance LC trade finance."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from typing import Any, Dict

from .payment_trade_finance_usance_lc_manager_r467 import TradeFinanceUsanceLCManagerR467


class TradeFinanceUsanceLCAnalyticsR467:
    """Analytics view over usance LC operations."""

    def __init__(self, manager: TradeFinanceUsanceLCManagerR467 | None = None) -> None:
        self._manager = manager or TradeFinanceUsanceLCManagerR467()

    def summarize(self) -> Dict[str, Any]:
        dashboard = self._manager.get_dashboard()
        records = self._manager.list_all()
        matured_count = sum(1 for record in records if record.status == "MATURED")
        discrepant_count = sum(1 for record in records if record.status == "DISCREPANT")
        dashboard.update(
            {
                "service": "TradeFinanceUsanceLCAnalyticsR467",
                "matured_count": matured_count,
                "discrepant_count": discrepant_count,
            }
        )
        return dashboard


__all__ = ["TradeFinanceUsanceLCAnalyticsR467"]