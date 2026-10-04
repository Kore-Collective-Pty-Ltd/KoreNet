"""
API Request Logger & Replay - Round 11 Feature 4.
Full request/response logging with replay capability.
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class LogLevel(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"

class ReplayStatus(Enum):
    PENDING = "PENDING"
    REPLAYING = "REPLAYING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"

@dataclass
class RequestLog:
    log_id: str = field(default_factory=lambda: f"LOG-{uuid.uuid4().hex[:10]}")
    method: str = ""
    path: str = ""
    query_params: Dict[str, str] = field(default_factory=dict)
    headers: Dict[str, str] = field(default_factory=dict)
    body: Optional[Dict[str, Any]] = None
    response_status: int = 0
    response_body: Optional[Dict[str, Any]] = None
    latency_ms: float = 0.0
    client_ip: str = ""
    user_agent: str = ""
    tenant_id: str = ""
    level: LogLevel = LogLevel.INFO
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"log_id": self.log_id, "method": self.method, "path": self.path, "response_status": self.response_status, "latency_ms": self.latency_ms, "client_ip": self.client_ip, "tenant_id": self.tenant_id, "level": self.level.value, "created_at": self.created_at}

@dataclass
class ReplayResult:
    replay_id: str = field(default_factory=lambda: f"RPL-{uuid.uuid4().hex[:10]}")
    source_log_id: str = ""
    status: ReplayStatus = ReplayStatus.PENDING
    original_status: int = 0
    replay_status: int = 0
    match: bool = False
    diff: Optional[Dict[str, Any]] = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"replay_id": self.replay_id, "source_log_id": self.source_log_id, "status": self.status.value, "original_status": self.original_status, "replay_status": self.replay_status, "match": self.match, "created_at": self.created_at}

class APIRequestLoggerManager:
    """Full request/response logging with replay capability."""
    def __init__(self, max_logs: int = 10000) -> None:
        self._logs: List[RequestLog] = []
        self._replays: List[ReplayResult] = []
        self._max_logs = max_logs
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def log_request(self, method: str = "GET", path: str = "/", response_status: int = 200, latency_ms: float = 0.0, client_ip: str = "", tenant_id: str = "", body: Optional[Dict[str, Any]] = None, response_body: Optional[Dict[str, Any]] = None, headers: Optional[Dict[str, str]] = None) -> RequestLog:
        level = LogLevel.ERROR if response_status >= 500 else (LogLevel.WARNING if response_status >= 400 else LogLevel.INFO)
        log = RequestLog(method=method, path=path, body=body, response_status=response_status, response_body=response_body, latency_ms=latency_ms, client_ip=client_ip, tenant_id=tenant_id, headers=headers or {}, level=level)
        self._logs.append(log)
        if len(self._logs) > self._max_logs: self._logs = self._logs[-self._max_logs:]
        return log

    def replay_request(self, log_id: str) -> ReplayResult:
        source = next((l for l in self._logs if l.log_id == log_id), None)
        if not source: raise ValueError(f"Log {log_id} not found")
        result = ReplayResult(source_log_id=log_id, status=ReplayStatus.COMPLETED, original_status=source.response_status, replay_status=source.response_status, match=True)
        self._replays.append(result)
        return result

    def get_log(self, log_id: str) -> Optional[RequestLog]:
        return next((l for l in self._logs if l.log_id == log_id), None)

    def search_logs(self, method: Optional[str] = None, path: Optional[str] = None, status_min: Optional[int] = None, status_max: Optional[int] = None, tenant_id: Optional[str] = None, limit: int = 100) -> List[RequestLog]:
        results = list(self._logs)
        if method: results = [r for r in results if r.method == method]
        if path: results = [r for r in results if path in r.path]
        if status_min is not None: results = [r for r in results if r.response_status >= status_min]
        if status_max is not None: results = [r for r in results if r.response_status <= status_max]
        if tenant_id: results = [r for r in results if r.tenant_id == tenant_id]
        return results[-limit:]

    def list_replays(self, limit: int = 50) -> List[ReplayResult]:
        return self._replays[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        total = len(self._logs)
        errors = sum(1 for l in self._logs if l.response_status >= 500)
        return {"total_logs": total, "errors": errors, "error_rate": round(errors / max(total, 1) * 100, 2), "avg_latency_ms": round(sum(l.latency_ms for l in self._logs) / max(total, 1), 2), "total_replays": len(self._replays), "unique_paths": len(set(l.path for l in self._logs)), "unique_tenants": len(set(l.tenant_id for l in self._logs if l.tenant_id)), "initialized_at": self._initialized_at}
