"""Usance LC gateway for trade finance v2."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

from typing import Any, Dict

from .payment_trade_finance_usance_lc_engine_r467 import TradeFinanceUsanceLCEngineR467


class TradeFinanceUsanceLCGatewayR467:
    """Gateway facade for inbound usance LC operations."""

    def __init__(self, engine: TradeFinanceUsanceLCEngineR467 | None = None) -> None:
        self._engine = engine or TradeFinanceUsanceLCEngineR467()

    def submit_issuance(self, **kwargs: Any):
        return self._engine.issue_lc(**kwargs)

    def submit_document_acceptance(self, record_id: str, **kwargs: Any):
        return self._engine.accept_documents(record_id, **kwargs)

    def submit_settlement(self, record_id: str, **kwargs: Any):
        return self._engine.settle(record_id, **kwargs)

    def get_dashboard(self) -> Dict[str, Any]:
        dashboard = self._engine.get_dashboard()
        dashboard["service"] = "TradeFinanceUsanceLCGatewayR467"
        return dashboard


__all__ = ["TradeFinanceUsanceLCGatewayR467"]