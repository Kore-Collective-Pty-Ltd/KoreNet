"""
Scheduled Report Generator - Round 13 Feature 4.
Automated periodic report generation with templates.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class ReportFrequency(Enum):
    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    QUARTERLY = "QUARTERLY"

class ReportFormat(Enum):
    JSON = "JSON"
    CSV = "CSV"
    PDF = "PDF"

class ReportStatus(Enum):
    SCHEDULED = "SCHEDULED"
    GENERATING = "GENERATING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

@dataclass
class ReportSchedule:
    schedule_id: str = field(default_factory=lambda: f"RSC-{uuid.uuid4().hex[:10]}")
    name: str = ""
    template: str = ""
    frequency: ReportFrequency = ReportFrequency.DAILY
    format_type: ReportFormat = ReportFormat.JSON
    recipients: List[str] = field(default_factory=list)
    tenant_id: str = ""
    enabled: bool = True
    last_run_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"schedule_id": self.schedule_id, "name": self.name, "template": self.template, "frequency": self.frequency.value, "format": self.format_type.value, "recipients": self.recipients, "tenant_id": self.tenant_id, "enabled": self.enabled, "last_run_at": self.last_run_at, "created_at": self.created_at}

@dataclass
class GeneratedReport:
    report_id: str = field(default_factory=lambda: f"RPT-{uuid.uuid4().hex[:10]}")
    schedule_id: str = ""
    name: str = ""
    status: ReportStatus = ReportStatus.SCHEDULED
    format_type: ReportFormat = ReportFormat.JSON
    content: str = ""
    row_count: int = 0
    generated_at: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"report_id": self.report_id, "schedule_id": self.schedule_id, "name": self.name, "status": self.status.value, "format": self.format_type.value, "row_count": self.row_count, "generated_at": self.generated_at, "created_at": self.created_at}

class ScheduledReportGenerator:
    """Automated periodic report generation."""
    def __init__(self) -> None:
        self._schedules: Dict[str, ReportSchedule] = {}
        self._reports: List[GeneratedReport] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_schedule(self, name: str, template: str = "default", frequency: str = "DAILY", format_type: str = "JSON", recipients: Optional[List[str]] = None, tenant_id: str = "") -> ReportSchedule:
        schedule = ReportSchedule(name=name, template=template, frequency=ReportFrequency(frequency), format_type=ReportFormat(format_type), recipients=recipients or [], tenant_id=tenant_id)
        self._schedules[schedule.schedule_id] = schedule
        return schedule

    def generate_report(self, schedule_id: str, data: Optional[List[Dict[str, Any]]] = None) -> GeneratedReport:
        if schedule_id not in self._schedules: raise ValueError(f"Schedule {schedule_id} not found")
        schedule = self._schedules[schedule_id]
        report = GeneratedReport(schedule_id=schedule_id, name=schedule.name, format_type=schedule.format_type, status=ReportStatus.GENERATING)
        rows = data or []
        report.row_count = len(rows)
        if schedule.format_type == ReportFormat.JSON:
            import json
            report.content = json.dumps(rows, default=str)
        elif schedule.format_type == ReportFormat.CSV:
            if rows:
                headers = ",".join(rows[0].keys())
                lines = [headers] + [",".join(str(v) for v in r.values()) for r in rows]
                report.content = "\n".join(lines)
        report.status = ReportStatus.COMPLETED
        report.generated_at = datetime.now(timezone.utc).isoformat()
        schedule.last_run_at = report.generated_at
        self._reports.append(report)
        return report

    def get_schedule(self, schedule_id: str) -> Optional[ReportSchedule]:
        return self._schedules.get(schedule_id)

    def list_schedules(self, tenant_id: Optional[str] = None) -> List[ReportSchedule]:
        schedules = list(self._schedules.values())
        if tenant_id: schedules = [s for s in schedules if s.tenant_id == tenant_id]
        return schedules

    def list_reports(self, schedule_id: Optional[str] = None, limit: int = 50) -> List[GeneratedReport]:
        reports = self._reports
        if schedule_id: reports = [r for r in reports if r.schedule_id == schedule_id]
        return reports[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        return {"total_schedules": len(self._schedules), "enabled_schedules": sum(1 for s in self._schedules.values() if s.enabled), "total_reports": len(self._reports), "completed_reports": sum(1 for r in self._reports if r.status == ReportStatus.COMPLETED), "initialized_at": self._initialized_at}
