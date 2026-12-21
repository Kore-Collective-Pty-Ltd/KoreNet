"""Benjii Prime runtime — Break-Glass manager.

Controlled, time-limited emergency mode. Break-glass relaxes standing approval
requirements for KNOWN, eligible action paths only — it never permits unknown
actions, never disables the audit trail, never disables EventBus publication,
and never suppresses critical notifications. Every activation/deactivation is
audited and TTL-bounded with auto-expiry.

State is held in-process and, when ``BREAK_GLASS_PATH`` points at a persistent
volume, mirrored to disk so an active window survives a pod restart (it still
auto-expires at ``expires_at``). Fail-closed: a persistence error is raised.
"""

from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timedelta
from typing import Optional

from benjii_runtime_domain import BreakGlassState, iso, new_id, utcnow

__all__ = ["BreakGlassError", "BreakGlassManager"]


class BreakGlassError(Exception):
    """Raised on an invalid break-glass operation."""


class BreakGlassManager:
    def __init__(
        self,
        *,
        default_ttl_seconds: Optional[int] = None,
        max_ttl_seconds: Optional[int] = None,
        path: Optional[str] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._state = BreakGlassState()
        self._default_ttl = int(
            default_ttl_seconds
            if default_ttl_seconds is not None
            else int(os.getenv("BREAK_GLASS_DEFAULT_TTL", "900"))
        )
        self._max_ttl = int(
            max_ttl_seconds
            if max_ttl_seconds is not None
            else int(os.getenv("BREAK_GLASS_MAX_TTL", "3600"))
        )
        self._path = (
            path if path is not None else os.getenv("BREAK_GLASS_PATH", "")
        ).strip() or None
        if self._path and os.path.exists(self._path):
            self._restore()

    # --------------------------------------------------------------- activate
    def activate(
        self,
        *,
        activated_by: str,
        reason: str,
        correlation_id: str,
        ttl_seconds: Optional[int] = None,
    ) -> BreakGlassState:
        if not activated_by or not reason:
            raise BreakGlassError(
                "break-glass activation requires activated_by and reason"
            )
        ttl = int(ttl_seconds if ttl_seconds is not None else self._default_ttl)
        if ttl <= 0:
            raise BreakGlassError("break-glass TTL must be positive")
        if ttl > self._max_ttl:
            raise BreakGlassError(
                f"break-glass TTL {ttl}s exceeds max {self._max_ttl}s (time-limited by policy)"
            )
        now = utcnow()
        with self._lock:
            self._state = BreakGlassState(
                active=True,
                activated_by=activated_by,
                reason=reason,
                activated_at=now,
                expires_at=now + timedelta(seconds=ttl),
                correlation_id=correlation_id or new_id("cor"),
            )
            self._persist()
            return self._state

    def deactivate(
        self, *, deactivated_by: str, correlation_id: str = ""
    ) -> BreakGlassState:
        now = utcnow()
        with self._lock:
            prev = self._state
            self._state = BreakGlassState(
                active=False,
                activated_by=prev.activated_by,
                reason=prev.reason,
                activated_at=prev.activated_at,
                expires_at=prev.expires_at,
                correlation_id=correlation_id or prev.correlation_id,
                deactivated_by=deactivated_by,
                deactivated_at=now,
            )
            self._persist()
            return self._state

    # ------------------------------------------------------------------ query
    def is_active(self) -> bool:
        with self._lock:
            active = self._state.is_active()
            # Auto-expire lazily so state reflects the TTL.
            if self._state.active and not active:
                self._state.active = False
                self._persist()
            return active

    def state(self) -> BreakGlassState:
        with self._lock:
            self.is_active()  # normalise expiry
            return self._state

    # ------------------------------------------------------------- persistence
    def _persist(self) -> None:
        if not self._path:
            return
        try:
            tmp = f"{self._path}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self._state.to_dict(), fh, separators=(",", ":"))
            os.replace(tmp, self._path)
        except Exception as exc:  # noqa: BLE001 - fail-closed
            raise BreakGlassError(
                f"break-glass persistence to '{self._path}' failed: {exc}"
            ) from exc

    def _restore(self) -> None:
        try:
            with open(self._path, "r", encoding="utf-8") as fh:  # type: ignore[arg-type]
                d = json.load(fh)
            self._state = BreakGlassState(
                active=bool(d.get("active")),
                activated_by=d.get("activated_by"),
                reason=d.get("reason"),
                activated_at=(
                    datetime.fromisoformat(d["activated_at"])
                    if d.get("activated_at")
                    else None
                ),
                expires_at=(
                    datetime.fromisoformat(d["expires_at"])
                    if d.get("expires_at")
                    else None
                ),
                correlation_id=d.get("correlation_id"),
                deactivated_by=d.get("deactivated_by"),
                deactivated_at=(
                    datetime.fromisoformat(d["deactivated_at"])
                    if d.get("deactivated_at")
                    else None
                ),
            )
        except Exception as exc:  # noqa: BLE001 - fail-closed
            raise BreakGlassError(
                f"break-glass restore from '{self._path}' failed: {exc}"
            ) from exc
