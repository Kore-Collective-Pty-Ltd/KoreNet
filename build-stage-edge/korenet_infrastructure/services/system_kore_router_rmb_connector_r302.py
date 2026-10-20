"""KoreRouter Connector for Rand Merchant Bank (R302)."""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
from dataclasses import dataclass, field
from datetime import datetime, timezone
import uuid


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Record:
    record_id: str = field(default_factory=lambda: f"RTR-{uuid.uuid4().hex[:12].upper()}")
    bank_name: str = "Rand Merchant Bank"
    service_type: str = "KoreRouter Connector"
    bic: str = "RMBKZAJJ"
    status: str = "ACTIVE"
    created_at: str = field(default_factory=_utcnow)


class SystemKoreRouterRMBConnectorR302:
    """Rand Merchant Bank KoreRouter Connector."""

    def __init__(self) -> None:
        self._records = ScaffoldPersistedRecords('system_kore_router_rmb_connector_r302', Record, id_field='record_id')
    def create(self, **kwargs) -> Record:
        rec = Record()
        self._records.append(rec)
        return rec

    def get_dashboard(self) -> dict:
        return {"bank": "Rand Merchant Bank", "service_type": "KoreRouter Connector", "bic": "RMBKZAJJ", "total_records": len(self._records), "status": "ACTIVE"}
