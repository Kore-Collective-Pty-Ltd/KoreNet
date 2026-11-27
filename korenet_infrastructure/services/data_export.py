# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Data Export & Reporting — Round 9 Feature 7.

CSV/Excel/PDF export of transactions, audit logs, compliance reports,
scheduled exports, and export job management.
"""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import csv
import io
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class ExportFormat(Enum):
    CSV = "CSV"
    JSON = "JSON"
    PDF = "PDF"
    EXCEL = "EXCEL"


class ExportType(Enum):
    TRANSACTIONS = "TRANSACTIONS"
    AUDIT_LOGS = "AUDIT_LOGS"
    COMPLIANCE = "COMPLIANCE"
    SETTLEMENTS = "SETTLEMENTS"
    DISPUTES = "DISPUTES"
    SLA_REPORT = "SLA_REPORT"
    CUSTOM = "CUSTOM"


class ExportStatus(Enum):
    QUEUED = "QUEUED"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


@dataclass
class ExportJob:
    job_id: str
    export_type: ExportType
    export_format: ExportFormat
    status: ExportStatus = ExportStatus.QUEUED
    filters: Dict[str, Any] = field(default_factory=dict)
    row_count: int = 0
    file_size_bytes: int = 0
    file_path: str = ""
    content: str = ""
    requested_by: str = ""
    created_at: str = ""
    completed_at: str = ""
    expires_at: str = ""
    error_message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "job_id": self.job_id,
            "export_type": self.export_type.value,
            "export_format": self.export_format.value,
            "status": self.status.value,
            "filters": self.filters,
            "row_count": self.row_count,
            "file_size_bytes": self.file_size_bytes,
            "file_path": self.file_path,
            "requested_by": self.requested_by,
            "created_at": self.created_at,
            "completed_at": self.completed_at,
            "expires_at": self.expires_at,
            "error_message": self.error_message,
        }


@dataclass
class ScheduledExport:
    schedule_id: str
    name: str
    export_type: ExportType
    export_format: ExportFormat
    cron_expression: str = "0 0 * * *"
    filters: Dict[str, Any] = field(default_factory=dict)
    recipients: List[str] = field(default_factory=list)
    enabled: bool = True
    last_run_at: str = ""
    next_run_at: str = ""
    created_at: str = ""
    total_runs: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "schedule_id": self.schedule_id,
            "name": self.name,
            "export_type": self.export_type.value,
            "export_format": self.export_format.value,
            "cron_expression": self.cron_expression,
            "filters": self.filters,
            "recipients": self.recipients,
            "enabled": self.enabled,
            "last_run_at": self.last_run_at,
            "next_run_at": self.next_run_at,
            "created_at": self.created_at,
            "total_runs": self.total_runs,
        }


class DataExportManager:
    """Manages data export jobs, scheduled exports, and report generation."""

    def __init__(self) -> None:
        self._jobs: Dict[str, ExportJob] = {}
        self._schedules: Dict[str, ScheduledExport] = {}
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_export(
        self,
        export_type: str,
        export_format: str = "CSV",
        filters: Optional[Dict[str, Any]] = None,
        requested_by: str = "",
        data: Optional[List[Dict[str, Any]]] = None,
    ) -> ExportJob:
        jid = f"EXP-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        job = ExportJob(
            job_id=jid,
            export_type=ExportType(export_type),
            export_format=ExportFormat(export_format),
            filters=filters or {},
            requested_by=requested_by,
            created_at=now,
        )

        if data is not None:
            self._process_export(job, data)
        else:
            job.status = ExportStatus.PROCESSING

        self._jobs[jid] = job
        return job

    def _process_export(self, job: ExportJob, data: List[Dict[str, Any]]) -> None:
        now = datetime.now(timezone.utc).isoformat()
        job.row_count = len(data)

        if job.export_format == ExportFormat.CSV:
            if data:
                output = io.StringIO()
                writer = csv.DictWriter(output, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
                job.content = output.getvalue()
            else:
                job.content = ""
        elif job.export_format == ExportFormat.JSON:
            job.content = json.dumps(data, indent=2)
        else:
            job.content = json.dumps({"format": job.export_format.value, "rows": len(data), "data": data})

        job.file_size_bytes = len(job.content.encode("utf-8"))
        job.file_path = f"/exports/{job.job_id}.{job.export_format.value.lower()}"
        job.status = ExportStatus.COMPLETED
        job.completed_at = now

    def complete_export(
        self,
        job_id: str,
        data: List[Dict[str, Any]],
    ) -> ExportJob:
        if job_id not in self._jobs:
            raise ValueError(f"Export job {job_id} not found")
        job = self._jobs[job_id]
        self._process_export(job, data)
        return job

    def fail_export(self, job_id: str, error_message: str) -> ExportJob:
        if job_id not in self._jobs:
            raise ValueError(f"Export job {job_id} not found")
        job = self._jobs[job_id]
        job.status = ExportStatus.FAILED
        job.error_message = error_message
        job.completed_at = datetime.now(timezone.utc).isoformat()
        return job

    def get_export(self, job_id: str) -> ExportJob:
        if job_id not in self._jobs:
            raise ValueError(f"Export job {job_id} not found")
        return self._jobs[job_id]

    def download_export(self, job_id: str) -> str:
        if job_id not in self._jobs:
            raise ValueError(f"Export job {job_id} not found")
        job = self._jobs[job_id]
        if job.status != ExportStatus.COMPLETED:
            raise ValueError(f"Export {job_id} is not completed (status: {job.status.value})")
        return job.content

    def list_exports(
        self,
        status: Optional[str] = None,
        export_type: Optional[str] = None,
    ) -> List[ExportJob]:
        jobs = list(self._jobs.values())
        if status:
            jobs = [j for j in jobs if j.status.value == status]
        if export_type:
            jobs = [j for j in jobs if j.export_type.value == export_type]
        return jobs

    def create_schedule(
        self,
        name: str,
        export_type: str,
        export_format: str = "CSV",
        cron_expression: str = "0 0 * * *",
        filters: Optional[Dict[str, Any]] = None,
        recipients: Optional[List[str]] = None,
    ) -> ScheduledExport:
        sid = f"EXS-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        schedule = ScheduledExport(
            schedule_id=sid,
            name=name,
            export_type=ExportType(export_type),
            export_format=ExportFormat(export_format),
            cron_expression=cron_expression,
            filters=filters or {},
            recipients=recipients or [],
            created_at=now,
        )
        self._schedules[sid] = schedule
        return schedule

    def toggle_schedule(self, schedule_id: str, enabled: bool) -> ScheduledExport:
        if schedule_id not in self._schedules:
            raise ValueError(f"Schedule {schedule_id} not found")
        schedule = self._schedules[schedule_id]
        schedule.enabled = enabled
        return schedule

    def delete_schedule(self, schedule_id: str) -> ScheduledExport:
        if schedule_id not in self._schedules:
            raise ValueError(f"Schedule {schedule_id} not found")
        return self._schedules.pop(schedule_id)

    def list_schedules(self) -> List[ScheduledExport]:
        return list(self._schedules.values())

    def get_schedule(self, schedule_id: str) -> ScheduledExport:
        if schedule_id not in self._schedules:
            raise ValueError(f"Schedule {schedule_id} not found")
        return self._schedules[schedule_id]

    def get_dashboard(self) -> Dict[str, Any]:
        return {
            "total_exports": len(self._jobs),
            "completed": sum(1 for j in self._jobs.values() if j.status == ExportStatus.COMPLETED),
            "failed": sum(1 for j in self._jobs.values() if j.status == ExportStatus.FAILED),
            "processing": sum(1 for j in self._jobs.values() if j.status == ExportStatus.PROCESSING),
            "total_rows_exported": sum(j.row_count for j in self._jobs.values()),
            "total_bytes_exported": sum(j.file_size_bytes for j in self._jobs.values()),
            "total_schedules": len(self._schedules),
            "active_schedules": sum(1 for s in self._schedules.values() if s.enabled),
            "initialized_at": self._initialized_at,
        }
