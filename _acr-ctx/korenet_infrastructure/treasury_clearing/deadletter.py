"""Enhancement #27 — Dead-Letter, Retry, Replay & Resync Framework.

Captures failed operations/events, retries them under a bounded exponential
backoff policy through registered handlers, and dead-letters anything that
exhausts its attempts. Provides replay of eligible entries and a resync plan
listing the dead entries that need manual intervention.

This is intentionally handler-driven: the framework never guesses how to redo an
operation — the owning component registers a callable per ``kind`` and the
framework only orchestrates attempts, backoff, status and audit. That keeps
retries governed (a retry runs the same governed path that failed originally).
"""

from __future__ import annotations

import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Callable, Dict, List, Optional

from .telemetry import TelemetryEmitter

Handler = Callable[[dict], None]  # raises on failure


class DeadLetterStatus(str, Enum):
    PENDING = "PENDING"        # captured, awaiting retry
    RETRYING = "RETRYING"
    RESOLVED = "RESOLVED"      # a retry succeeded
    DEAD = "DEAD"              # attempts exhausted -> needs manual resync
    RESYNCED = "RESYNCED"      # manually cleared


@dataclass
class DeadLetterEntry:
    entry_id: str
    kind: str
    correlation_id: str
    payload: dict
    reason: str
    max_attempts: int
    backoff_base_s: float = 2.0
    attempts: int = 0
    status: DeadLetterStatus = DeadLetterStatus.PENDING
    history: List[dict] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def next_backoff_seconds(self) -> float:
        # exponential backoff from the *next* attempt number
        return round(self.backoff_base_s * (2 ** max(0, self.attempts)), 3)

    def to_dict(self) -> dict:
        return {
            "entry_id": self.entry_id,
            "kind": self.kind,
            "correlation_id": self.correlation_id,
            "reason": self.reason,
            "attempts": self.attempts,
            "max_attempts": self.max_attempts,
            "status": self.status.value,
            "next_backoff_seconds": self.next_backoff_seconds(),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "history": list(self.history),
            "payload": self.payload,
        }


class RetryReplayEngine:
    def __init__(self, telemetry: TelemetryEmitter) -> None:
        self._telemetry = telemetry
        self._lock = threading.RLock()
        self._entries: Dict[str, DeadLetterEntry] = {}
        self._handlers: Dict[str, Handler] = {}

    # ── registration ────────────────────────────────────────────────────
    def register_handler(self, kind: str, handler: Handler) -> None:
        with self._lock:
            self._handlers[kind] = handler

    # ── capture ─────────────────────────────────────────────────────────
    def capture(
        self,
        *,
        kind: str,
        payload: dict,
        reason: str,
        correlation_id: str = "",
        max_attempts: int = 3,
        backoff_base_s: float = 2.0,
    ) -> DeadLetterEntry:
        entry = DeadLetterEntry(
            entry_id=uuid.uuid4().hex,
            kind=kind,
            correlation_id=correlation_id or uuid.uuid4().hex,
            payload=payload,
            reason=reason,
            max_attempts=max(1, max_attempts),
            backoff_base_s=backoff_base_s,
        )
        entry.history.append({"event": "captured", "reason": reason, "at": entry.created_at})
        with self._lock:
            self._entries[entry.entry_id] = entry
        self._telemetry.emit(
            "deadletter.captured", correlation_id=entry.correlation_id,
            severity="MEDIUM", payload={"entry_id": entry.entry_id, "kind": kind, "reason": reason},
        )
        return entry

    # ── retry ───────────────────────────────────────────────────────────
    def retry(self, entry_id: str) -> DeadLetterEntry:
        with self._lock:
            entry = self._entries.get(entry_id)
            if entry is None:
                raise KeyError(f"unknown dead-letter entry '{entry_id}'")
            if entry.status in (DeadLetterStatus.RESOLVED, DeadLetterStatus.RESYNCED):
                return entry
            handler = self._handlers.get(entry.kind)
        if handler is None:
            raise KeyError(f"no handler registered for kind '{entry.kind}'")

        entry.status = DeadLetterStatus.RETRYING
        entry.attempts += 1
        now = datetime.now(timezone.utc).isoformat()
        try:
            handler(entry.payload)
        except Exception as exc:  # failed again — apply policy
            entry.updated_at = now
            entry.history.append({"event": "retry_failed", "attempt": entry.attempts,
                                  "error": str(exc), "at": now})
            if entry.attempts >= entry.max_attempts:
                entry.status = DeadLetterStatus.DEAD
                self._telemetry.emit_error(
                    "deadletter.dead", correlation_id=entry.correlation_id,
                    code="DEAD_LETTER", message=f"{entry.kind} exhausted retries: {exc}",
                    category="settlement", severity="HIGH",
                    payload={"entry_id": entry.entry_id, "attempts": entry.attempts},
                )
            else:
                entry.status = DeadLetterStatus.PENDING
                self._telemetry.emit(
                    "deadletter.retry_failed", correlation_id=entry.correlation_id,
                    severity="MEDIUM", payload=entry.to_dict(),
                )
            return entry

        entry.status = DeadLetterStatus.RESOLVED
        entry.updated_at = now
        entry.history.append({"event": "resolved", "attempt": entry.attempts, "at": now})
        self._telemetry.emit(
            "deadletter.resolved", correlation_id=entry.correlation_id,
            payload={"entry_id": entry.entry_id, "attempts": entry.attempts},
        )
        return entry

    # ── replay & resync ─────────────────────────────────────────────────
    def replay(self, *, kind: Optional[str] = None, max_entries: Optional[int] = None) -> List[DeadLetterEntry]:
        with self._lock:
            eligible = [
                e for e in self._entries.values()
                if e.status is DeadLetterStatus.PENDING and (kind is None or e.kind == kind)
            ]
            eligible.sort(key=lambda e: e.created_at)
        results: List[DeadLetterEntry] = []
        for entry in eligible:
            if max_entries is not None and len(results) >= max_entries:
                break
            results.append(self.retry(entry.entry_id))
        return results

    def resync_plan(self) -> dict:
        with self._lock:
            dead = [e.to_dict() for e in self._entries.values() if e.status is DeadLetterStatus.DEAD]
        by_kind: Dict[str, int] = {}
        for e in dead:
            by_kind[e["kind"]] = by_kind.get(e["kind"], 0) + 1
        return {"dead_count": len(dead), "by_kind": by_kind, "entries": dead}

    def mark_resynced(self, entry_id: str, note: str = "") -> DeadLetterEntry:
        with self._lock:
            entry = self._entries.get(entry_id)
            if entry is None:
                raise KeyError(f"unknown dead-letter entry '{entry_id}'")
            entry.status = DeadLetterStatus.RESYNCED
            entry.updated_at = datetime.now(timezone.utc).isoformat()
            entry.history.append({"event": "resynced", "note": note, "at": entry.updated_at})
        self._telemetry.emit(
            "deadletter.resynced", correlation_id=entry.correlation_id,
            payload={"entry_id": entry_id, "note": note},
        )
        return entry

    # ── views ───────────────────────────────────────────────────────────
    def get(self, entry_id: str) -> Optional[DeadLetterEntry]:
        with self._lock:
            return self._entries.get(entry_id)

    def snapshot(self) -> dict:
        with self._lock:
            entries = [e.to_dict() for e in self._entries.values()]
        by_status: Dict[str, int] = {}
        for e in entries:
            by_status[e["status"]] = by_status.get(e["status"], 0) + 1
        return {"total": len(entries), "by_status": by_status, "entries": entries}
