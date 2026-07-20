"""EventBus silence detection (Phase 4).

Per-stream liveness watchdog. The per-instance sweep in :mod:`consumer` already
turns a PENDING instance into a GAP once its own deadline passes. This module
adds the complementary *stream-level* check: if a monitored event stream
(identified by workflow type) stops producing ANY activity for longer than its
heartbeat threshold, that silence is itself a control signal — an upstream
emitter may be down, a topic mis-wired, or a whole corridor stalled. Consistent
with the fail-closed doctrine, "no news" is never treated as success.

Pure + deterministic: :meth:`SilenceDetector.record` stamps the last-activity
time per stream and :meth:`SilenceDetector.evaluate` returns silence/recovery
*transitions* (de-duplicated). No I/O, fully unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Dict, List, Optional

SILENCE_EVENT = "korenet.compliance.stream.silence.v1"
RECOVERED_EVENT = "korenet.compliance.stream.recovered.v1"

# A stream is considered silent if no activity is seen for longer than this many
# seconds (overridable per stream). 15 minutes is a conservative default for the
# regulated workflows this monitor watches.
DEFAULT_HEARTBEAT_SECONDS = 900


@dataclass(frozen=True)
class SilenceAlert:
    """Immutable record of a stream silence/recovery transition."""

    stream: str
    state: str  # "SILENT" | "RECOVERED"
    silent_seconds: int
    threshold_seconds: int
    last_seen: Optional[str]
    at: str

    def to_dict(self) -> Dict[str, object]:
        return {
            "stream": self.stream,
            "state": self.state,
            "silentSeconds": self.silent_seconds,
            "thresholdSeconds": self.threshold_seconds,
            "lastSeen": self.last_seen,
            "at": self.at,
        }


class SilenceDetector:
    """Tracks last-activity per stream and reports silence/recovery transitions.

    ``thresholds`` maps a stream name to its heartbeat window in seconds; streams
    without an explicit threshold use ``default_seconds``.
    """

    def __init__(
        self,
        thresholds: Optional[Dict[str, int]] = None,
        default_seconds: int = DEFAULT_HEARTBEAT_SECONDS,
    ) -> None:
        self._thresholds = {k: max(1, int(v)) for k, v in (thresholds or {}).items()}
        self._default = max(1, int(default_seconds))
        self._last_seen: Dict[str, datetime] = {}
        self._silent: Dict[str, bool] = {}

    def threshold_for(self, stream: str) -> int:
        return self._thresholds.get(stream, self._default)

    def record(self, stream: str, at: Optional[datetime] = None) -> None:
        """Stamp activity for ``stream`` (keeps the latest timestamp seen)."""
        if not stream:
            return
        at = at or datetime.now(timezone.utc)
        if at.tzinfo is None:
            at = at.replace(tzinfo=timezone.utc)
        prev = self._last_seen.get(stream)
        if prev is None or at > prev:
            self._last_seen[stream] = at

    def streams(self) -> List[str]:
        return sorted(set(self._last_seen) | set(self._thresholds))

    def evaluate(self, now: Optional[datetime] = None) -> List[SilenceAlert]:
        """Return SILENT/RECOVERED transitions since the previous evaluation.

        Only *transitions* are returned so a persistently silent stream does not
        re-fan-out on every sweep.
        """
        now = now or datetime.now(timezone.utc)
        alerts: List[SilenceAlert] = []
        for stream in self.streams():
            last = self._last_seen.get(stream)
            if last is None:
                # Never seen any activity — cannot distinguish "not started yet"
                # from "silent" deterministically, so we do not alert.
                continue
            threshold = self.threshold_for(stream)
            silent_seconds = int((now - last).total_seconds())
            is_silent = silent_seconds > threshold
            was_silent = self._silent.get(stream, False)
            if is_silent and not was_silent:
                self._silent[stream] = True
                alerts.append(
                    SilenceAlert(
                        stream=stream,
                        state="SILENT",
                        silent_seconds=silent_seconds,
                        threshold_seconds=threshold,
                        last_seen=last.isoformat(),
                        at=now.isoformat(),
                    )
                )
            elif not is_silent and was_silent:
                self._silent[stream] = False
                alerts.append(
                    SilenceAlert(
                        stream=stream,
                        state="RECOVERED",
                        silent_seconds=silent_seconds,
                        threshold_seconds=threshold,
                        last_seen=last.isoformat(),
                        at=now.isoformat(),
                    )
                )
        return alerts

    def snapshot(self, now: Optional[datetime] = None) -> Dict[str, object]:
        """Point-in-time liveness view for the dashboard / status endpoints."""
        now = now or datetime.now(timezone.utc)
        streams: Dict[str, object] = {}
        for stream in self.streams():
            last = self._last_seen.get(stream)
            threshold = self.threshold_for(stream)
            silent_seconds = int((now - last).total_seconds()) if last else None
            streams[stream] = {
                "lastSeen": last.isoformat() if last else None,
                "silentSeconds": silent_seconds,
                "thresholdSeconds": threshold,
                "silent": bool(self._silent.get(stream, False)),
            }
        return {"streams": streams}


def build_silence_envelope(alert: SilenceAlert) -> Dict[str, object]:
    """Deterministic event envelope for a silence/recovery transition."""
    is_silent = alert.state == "SILENT"
    return {
        "eventType": SILENCE_EVENT if is_silent else RECOVERED_EVENT,
        "severity": "HIGH" if is_silent else "INFO",
        "source": "event-compliance-monitor",
        "topic": "korenet-compliance-errors",
        "correlationId": "",
        "timestampUtc": alert.at,
        "silence": alert.to_dict(),
    }
