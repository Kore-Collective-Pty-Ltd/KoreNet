"""Tenant portal for usance LC trade finance."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from typing import Any, Dict

from .payment_trade_finance_usance_lc_manager_r467 import TradeFinanceUsanceLCManagerR467


class TradeFinanceUsanceLCPortalR467:
    """Tenant portal facade for submitting and monitoring usance LC flows."""

    def __init__(self, manager: TradeFinanceUsanceLCManagerR467 | None = None) -> None:
        self._manager = manager or TradeFinanceUsanceLCManagerR467()

    def submit_application(self, **kwargs: Any):
        return self._manager.issue_lc(**kwargs)

    def acknowledge_documents(self, record_id: str, **kwargs: Any):
        return self._manager.accept_documents(record_id, **kwargs)

    def get_portal_state(self) -> Dict[str, Any]:
        dashboard = self._manager.get_dashboard()
        dashboard["service"] = "TradeFinanceUsanceLCPortalR467"
        return dashboard


__all__ = ["TradeFinanceUsanceLCPortalR467"]