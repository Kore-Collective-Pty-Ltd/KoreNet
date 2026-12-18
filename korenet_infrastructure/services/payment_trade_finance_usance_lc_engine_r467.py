"""Usance LC engine for trade finance v2."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from typing import Any, Dict, List, Optional

from .payment_trade_finance_usance_lc_r467 import (
    TradeFinanceUsanceLCR467,
    TradeFinanceUsanceLCRecordR467,
)


class TradeFinanceUsanceLCEngineR467:
    """Processing engine wrapper for usance letters of credit."""

    def __init__(self, service: TradeFinanceUsanceLCR467 | None = None) -> None:
        self._service = service or TradeFinanceUsanceLCR467()

    def issue_lc(self, **kwargs: Any) -> TradeFinanceUsanceLCRecordR467:
        return self._service.issue_lc(**kwargs)

    def accept_documents(self, record_id: str, **kwargs: Any) -> TradeFinanceUsanceLCRecordR467:
        return self._service.accept_documents(record_id, **kwargs)

    def mark_discrepancy(self, record_id: str, reason: str, **kwargs: Any) -> TradeFinanceUsanceLCRecordR467:
        return self._service.mark_discrepancy(record_id, reason, **kwargs)

    def mark_matured(self, record_id: str, **kwargs: Any) -> TradeFinanceUsanceLCRecordR467:
        return self._service.mark_matured(record_id, **kwargs)

    def settle(self, record_id: str, **kwargs: Any) -> TradeFinanceUsanceLCRecordR467:
        return self._service.settle(record_id, **kwargs)

    def get(self, record_id: str) -> Optional[TradeFinanceUsanceLCRecordR467]:
        return self._service.get(record_id)

    def list_all(self) -> List[TradeFinanceUsanceLCRecordR467]:
        return self._service.list_all()

    def get_dashboard(self) -> Dict[str, Any]:
        dashboard = self._service.get_dashboard()
        dashboard.update({
            "service": "TradeFinanceUsanceLCEngineR467",
            "round": 467,
            "theme": "Trade Finance Usance LC",
        })
        return dashboard

    def get_audit_log(self) -> List[Dict[str, Any]]:
        return self._service.get_audit_log()


__all__ = ["TradeFinanceUsanceLCEngineR467"]