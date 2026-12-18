"""KoreRouter Connector for TymeBank Limited (R302)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone

from korenet_infrastructure.services.scaffold_persistence import (
    ScaffoldPersistedDict,
    ScaffoldPersistedRecords,
)


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Record:
    record_id: str = field(
        default_factory=lambda: f"RTR-{uuid.uuid4().hex[:12].upper()}"
    )
    bank_name: str = "TymeBank Limited"
    service_type: str = "KoreRouter Connector"
    bic: str = "CBZAZAJJ"
    status: str = "ACTIVE"
    created_at: str = field(default_factory=_utcnow)


class SystemKoreRouterTymeConnectorR302:
    """TymeBank Limited KoreRouter Connector."""

    def __init__(self) -> None:
        self._records = ScaffoldPersistedRecords(
            "system_kore_router_tyme_connector_r302", Record, id_field="record_id"
        )

    def create(self, **kwargs) -> Record:
        rec = Record()
        self._records.append(rec)
        return rec

    def get_dashboard(self) -> dict:
        return {
            "bank": "TymeBank Limited",
            "service_type": "KoreRouter Connector",
            "bic": "CBZAZAJJ",
            "total_records": len(self._records),
            "status": "ACTIVE",
        }
