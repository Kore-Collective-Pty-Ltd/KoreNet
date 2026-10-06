"""Arena audit trail — hash-chained, append-only, §17-compliant.

Every action record carries actor, action, target, reason, correlationId,
timestamp and a SHA-256 link to the previous record — tampering with any
record breaks the chain and is detectable via ``verify_chain()``.

Persistence: in-memory ring (always) + optional MSSQL sink via
``ARENA_SQL_DSN`` (pyodbc). When ``ARENA_AUDIT_REQUIRE_PERSISTENCE=true`` and
no sink is configured, ``record()`` raises and the action layer fails closed —
an unaudited action must not run.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("arena.audit")

_GENESIS = "0" * 64


def _hash(record: Dict[str, Any]) -> str:
    canonical = json.dumps(
        {k: v for k, v in record.items() if k != "hash"},
        sort_keys=True, separators=(",", ":"), default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class _MssqlSink:
    """Optional durable sink into arena.AuditEvents (created by migration)."""

    _TOKEN_SCOPE = "https://database.windows.net/.default"
    _ACCESS_TOKEN_ATTR = 1256  # SQL_COPT_SS_ACCESS_TOKEN

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        import pyodbc  # noqa: WPS433 — optional runtime dep

        low = self._dsn.lower()
        if any(k in low for k in ("authentication=", "uid=", "user id=", "pwd=", "password=")):
            return pyodbc.connect(self._dsn, timeout=5)
        # Bare DSN: authenticate with a Workload Identity token (access-token attr).
        import struct

        from azure.identity import DefaultAzureCredential  # noqa: WPS433

        token = DefaultAzureCredential().get_token(self._TOKEN_SCOPE).token
        raw = token.encode("utf-16-le")
        attrs = {self._ACCESS_TOKEN_ATTR: struct.pack(f"<I{len(raw)}s", len(raw), raw)}
        return pyodbc.connect(self._dsn, timeout=5, attrs_before=attrs)

    def write(self, record: Dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO arena.AuditEvents "
                "(AuditId, Seq, TimestampUtc, Actor, Action, Target, Reason, "
                " CorrelationId, Outcome, DetailJson, PrevHash, Hash) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                record["auditId"], record["seq"], record["timestampUtc"],
                record["actor"], record["action"], record.get("target"),
                record.get("reason"), record.get("correlationId"),
                record.get("outcome"), json.dumps(record.get("detail") or {}, default=str),
                record["prevHash"], record["hash"],
            )
            conn.commit()


class AuditTrail:
    def __init__(self, dsn: str = "", require_persistence: bool = False,
                 max_records: int = 100_000) -> None:
        self._lock = threading.Lock()
        self._records: List[Dict[str, Any]] = []
        self._max = max_records
        self._prev = _GENESIS
        self._require = require_persistence
        self._sink: Optional[_MssqlSink] = _MssqlSink(dsn) if dsn else None
        if require_persistence and not self._sink:
            logger.error("ARENA_AUDIT_REQUIRE_PERSISTENCE set but ARENA_SQL_DSN absent — actions will fail closed")

    @property
    def persistent(self) -> bool:
        return self._sink is not None

    def record(self, *, actor: str, action: str, target: Optional[str] = None,
               reason: Optional[str] = None, correlation_id: Optional[str] = None,
               outcome: str = "RECORDED", detail: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if self._require and not self._sink:
            raise RuntimeError("AUDIT_PERSISTENCE_UNAVAILABLE")
        with self._lock:
            rec = {
                "auditId": uuid.uuid4().hex,
                "seq": len(self._records) + 1,
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "actor": actor,
                "action": action,
                "target": target,
                "reason": reason,
                "correlationId": correlation_id or uuid.uuid4().hex,
                "outcome": outcome,
                "detail": detail or {},
                "prevHash": self._prev,
            }
            rec["hash"] = _hash(rec)
            if self._sink:
                try:
                    self._sink.write(rec)
                except Exception as exc:
                    if self._require:
                        raise RuntimeError("AUDIT_PERSISTENCE_WRITE_FAILED") from exc
                    logger.error("audit sink write failed (non-fatal): %s", exc)
            self._records.append(rec)
            self._prev = rec["hash"]
            if len(self._records) > self._max:
                self._records.pop(0)
            return dict(rec)

    def verify_chain(self) -> Dict[str, Any]:
        prev = _GENESIS
        for i, rec in enumerate(self._records):
            if rec["prevHash"] != prev or rec["hash"] != _hash(rec):
                return {"valid": False, "brokenAt": rec["auditId"], "position": i}
            prev = rec["hash"]
        return {"valid": True, "records": len(self._records)}

    def list(self, limit: int = 200, action: str = "", actor: str = "") -> List[Dict[str, Any]]:
        out = [r for r in reversed(self._records)
               if (not action or r["action"] == action) and (not actor or r["actor"] == actor)]
        return out[:limit]
