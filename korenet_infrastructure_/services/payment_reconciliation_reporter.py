"""
Payment Reconciliation Reporter - Round 13 Feature 6.
Reconciliation summary reports with discrepancy analysis.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class ReconciliationStatus(Enum):
    MATCHED = "MATCHED"
    UNMATCHED = "UNMATCHED"
    DISCREPANCY = "DISCREPANCY"
    PENDING = "PENDING"

@dataclass
class ReconciliationItem:
    item_id: str = field(default_factory=lambda: f"RCI-{uuid.uuid4().hex[:10]}")
    kore_id: str = ""
    internal_amount: float = 0.0
    external_amount: float = 0.0
    status: ReconciliationStatus = ReconciliationStatus.PENDING
    discrepancy_zar: float = 0.0
    source: str = ""
    notes: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"item_id": self.item_id, "kore_id": self.kore_id, "internal_amount": round(self.internal_amount, 2), "external_amount": round(self.external_amount, 2), "status": self.status.value, "discrepancy_zar": round(self.discrepancy_zar, 2), "source": self.source, "created_at": self.created_at}

@dataclass
class ReconciliationReport:
    report_id: str = field(default_factory=lambda: f"RCR-{uuid.uuid4().hex[:10]}")
    period: str = ""
    items: List[ReconciliationItem] = field(default_factory=list)
    total_matched: int = 0
    total_unmatched: int = 0
    total_discrepancies: int = 0
    total_discrepancy_zar: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"report_id": self.report_id, "period": self.period, "total_items": len(self.items), "total_matched": self.total_matched, "total_unmatched": self.total_unmatched, "total_discrepancies": self.total_discrepancies, "total_discrepancy_zar": round(self.total_discrepancy_zar, 2), "created_at": self.created_at}

class PaymentReconciliationReporter:
    """Reconciliation summary reports with discrepancy analysis."""
    def __init__(self) -> None:
        self._reports: Dict[str, ReconciliationReport] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_report(self, period: str, items: Optional[List[Dict[str, Any]]] = None) -> ReconciliationReport:
        report = ReconciliationReport(period=period)
        for item_data in (items or []):
            item = ReconciliationItem(kore_id=item_data.get("kore_id", ""), internal_amount=float(item_data.get("internal_amount", 0)), external_amount=float(item_data.get("external_amount", 0)), source=item_data.get("source", ""))
            diff = abs(item.internal_amount - item.external_amount)
            if diff < 0.01:
                item.status = ReconciliationStatus.MATCHED
                report.total_matched += 1
            elif item.external_amount == 0:
                item.status = ReconciliationStatus.UNMATCHED
                report.total_unmatched += 1
            else:
                item.status = ReconciliationStatus.DISCREPANCY
                item.discrepancy_zar = round(diff, 2)
                report.total_discrepancies += 1
                report.total_discrepancy_zar += diff
            report.items.append(item)
        report.total_discrepancy_zar = round(report.total_discrepancy_zar, 2)
        self._reports[report.report_id] = report
        return report

    def get_report(self, report_id: str) -> Optional[ReconciliationReport]:
        return self._reports.get(report_id)

    def list_reports(self, limit: int = 50) -> List[ReconciliationReport]:
        return sorted(self._reports.values(), key=lambda r: r.created_at, reverse=True)[:limit]

    def get_dashboard(self) -> Dict[str, Any]:
        all_r = list(self._reports.values())
        return {"total_reports": len(all_r), "total_items_reconciled": sum(len(r.items) for r in all_r), "total_matched": sum(r.total_matched for r in all_r), "total_discrepancies": sum(r.total_discrepancies for r in all_r), "total_discrepancy_zar": round(sum(r.total_discrepancy_zar for r in all_r), 2), "initialized_at": self._initialized_at}
