"""KoreHQ executive command-centre adapter for KoreAcademy.

This thin, fail-open adapter pushes KoreAcademy operational telemetry into
KoreHQ (the executive command centre) and exposes a dashboard feed derived
from the most recently composed SITREP envelopes.

Design contract (see ``integrations/__init__.py``):
  * Construct cheaply; never raise on import; degrade gracefully.
  * Every outbound call carries a ``correlationId``.
  * Never store, log, or transmit secrets or PII.
  * Configuration is read from environment variables only
    (``KOREHQ_URL`` - optional executive command-centre ingest endpoint).

When ``KOREHQ_URL`` is configured the SITREP is POSTed to KoreHQ with the
correlation id propagated as a header. When it is unset (or the HTTP path is
unavailable / fails) the SITREP is buffered into a small in-memory ring so the
dashboard feed still has fresh data - the service never blocks on KoreHQ.
"""

from __future__ import annotations

import os
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any, Deque, Dict, List, Optional

# Guarded optional dependency: the adapter must import and operate with zero
# environment and no third-party packages installed. ``requests`` is only used
# on the (optional) HTTP publish path.
try:  # pragma: no cover - exercised only when requests is installed
    import requests as _requests
except Exception:  # pragma: no cover - fail-open when requests is unavailable
    _requests = None  # type: ignore[assignment]

# Structured JSON logging, guarded so a missing/observability-free environment
# still imports cleanly (fail-open per AGENTS.md).
try:  # pragma: no cover - depends on service layout
    from korenet_observability import KoreSovereignLogger  # type: ignore
except Exception:  # pragma: no cover - degrade to a no-op logger
    KoreSovereignLogger = None  # type: ignore[assignment]

__all__ = [
    "KoreHQClient",
    "get_korehq_client",
    "korehq_status",
]

_SERVICE_NAME = "koreacademy"
_RING_SIZE = 32
_HTTP_TIMEOUT_S = 5


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_correlation_id() -> str:
    return uuid.uuid4().hex


class _NullLogger:
    """No-op logger used when the observability module is unavailable."""

    def info(self, *args: Any, **kwargs: Any) -> None:
        return None

    def warning(self, *args: Any, **kwargs: Any) -> None:
        return None

    def error(self, *args: Any, **kwargs: Any) -> None:
        return None


def _make_logger() -> Any:
    if KoreSovereignLogger is None:
        return _NullLogger()
    try:
        return KoreSovereignLogger(_SERVICE_NAME)
    except Exception:
        return _NullLogger()


class KoreHQClient:
    """Pushes KoreAcademy telemetry to KoreHQ and serves a dashboard feed.

    The client is safe to construct with no environment and no network. If
    ``KOREHQ_URL`` is set, SITREP envelopes are POSTed to KoreHQ; otherwise
    (or on any HTTP failure) they are buffered in an in-memory ring so the
    dashboard feed always reflects the latest known posture.
    """

    def __init__(self, endpoint: Optional[str] = None, ring_size: int = _RING_SIZE):
        self._endpoint = (
            endpoint if endpoint is not None else os.getenv("KOREHQ_URL")
        ) or ""
        self._ring_size = max(1, int(ring_size))
        self._history: Deque[Dict[str, Any]] = deque(maxlen=self._ring_size)
        self._log = _make_logger()

    # --- Internal helpers ------------------------------------------------

    @property
    def endpoint_set(self) -> bool:
        return bool(self._endpoint)

    def _compose_sitrep(
        self, stats: Dict[str, Any], correlation_id: str
    ) -> Dict[str, Any]:
        """Compose a Fleet-Settlement-SITREP-style telemetry envelope.

        ``stats`` is a best-effort dict from the KoreAcademy portal; every
        field is read defensively so malformed input degrades rather than
        raises.
        """
        stats = stats if isinstance(stats, dict) else {}

        def _int(key: str) -> int:
            try:
                return int(stats.get(key, 0) or 0)
            except (TypeError, ValueError):
                return 0

        top_tracks = stats.get("top_tracks", [])
        if not isinstance(top_tracks, list):
            top_tracks = []

        posture = stats.get("posture")
        if posture not in ("NOMINAL", "DEGRADED"):
            posture = "NOMINAL"

        return {
            "service": _SERVICE_NAME,
            "generated_at": _now_iso(),
            "correlationId": correlation_id,
            "learners": _int("learners"),
            "credentials_issued": _int("credentials_issued"),
            "attempts": _int("attempts"),
            "courses": _int("courses"),
            "top_tracks": list(top_tracks),
            "posture": posture,
        }

    def _post_to_korehq(self, envelope: Dict[str, Any], correlation_id: str) -> bool:
        """Best-effort POST to KoreHQ. Returns True on a 2xx response."""
        if not self._endpoint or _requests is None:
            return False
        try:
            resp = _requests.post(
                self._endpoint,
                json=envelope,
                headers={
                    "Content-Type": "application/json",
                    "X-Correlation-Id": correlation_id,
                },
                timeout=_HTTP_TIMEOUT_S,
            )
            ok = 200 <= getattr(resp, "status_code", 0) < 300
            if not ok:
                self._log.warning(
                    "KoreHQ ingest returned non-2xx",
                    operation="publish_academy_sitrep",
                    correlationId=correlation_id,
                    status_code=getattr(resp, "status_code", None),
                )
            return ok
        except Exception as exc:  # fail-open: never block KoreAcademy on KoreHQ
            self._log.error(
                "KoreHQ ingest failed; buffering SITREP",
                operation="publish_academy_sitrep",
                exc=exc,
                correlationId=correlation_id,
            )
            return False

    # --- Public API ------------------------------------------------------

    def publish_academy_sitrep(
        self, stats: Dict[str, Any], *, correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Compose a SITREP from ``stats`` and publish it to KoreHQ.

        If ``KOREHQ_URL`` is configured the envelope is POSTed and a
        ``{"published": true, ...}`` result is returned. Otherwise (or on HTTP
        failure) the envelope is buffered in the in-memory ring and
        ``{"published": false, "buffered": true, ...}`` is returned.
        """
        cid = correlation_id or _new_correlation_id()
        envelope = self._compose_sitrep(stats, cid)
        self._history.append(envelope)

        published = self._post_to_korehq(envelope, cid)
        if published:
            self._log.info(
                "KoreAcademy SITREP published to KoreHQ",
                operation="publish_academy_sitrep",
                correlationId=cid,
            )
            return {
                "published": True,
                "buffered": False,
                "correlationId": cid,
                "sitrep": envelope,
            }

        return {
            "published": False,
            "buffered": True,
            "correlationId": cid,
            "sitrep": envelope,
        }

    def get_dashboard_feed(self) -> Dict[str, Any]:
        """Return the latest SITREP, recent history, and overall posture."""
        history: List[Dict[str, Any]] = list(self._history)
        latest = history[-1] if history else None
        posture = "NOMINAL"
        if latest is not None and latest.get("posture") == "DEGRADED":
            posture = "DEGRADED"
        return {
            "latest": latest,
            "history": history,
            "posture": posture,
        }

    def status(self) -> Dict[str, Any]:
        """Return adapter configuration / buffer status."""
        return {
            "configured": True,
            "endpoint_set": self.endpoint_set,
            "buffered": len(self._history),
        }


_CLIENT: Optional[KoreHQClient] = None


def get_korehq_client() -> KoreHQClient:
    """Return the process-wide singleton :class:`KoreHQClient`."""
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = KoreHQClient()
    return _CLIENT


def korehq_status() -> Dict[str, Any]:
    """Return a small status dict for the KoreHQ adapter."""
    client = get_korehq_client()
    return client.status()
