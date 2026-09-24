"""
KoreNet KoreNow — Sovereign Real-Time Event Stream

Provides sovereign real-time event publication and subscription:
- Publish real-time sovereign events
- Subscribe to sovereign event streams
- Capture point-in-time sovereign snapshots

Kill-switch: KORENOW-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.KoreNow")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KORENOW-KILL-OVERRIDE-OMEGA"

KORENOW_API_URL = os.environ.get(
    "KORENOW_API_URL",
    "https://api.korenet.cloud/api/v1/now",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [kore_now]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [kore_now]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class NowEvent:
    event_id: str
    event_type: str
    payload: Dict[str, Any]
    topic: str
    published_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class NowSnapshot:
    snapshot_id: str
    event_count: int
    topics: List[str]
    captured_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class KoreNow:
    """
    KoreNet sovereign real-time event stream — KoreNow.
    """

    def __init__(self, hmac_key=None, env=None, evidence_root=None) -> None:
        self._env = dict(env if env is not None else os.environ)
        if isinstance(hmac_key, (bytes, bytearray)):
            self._hmac_key = bytes(hmac_key)
        elif hmac_key:
            self._hmac_key = resolve_lick_hmac_key(hmac_key)
        else:
            self._hmac_key = load_hmac_key_from_env(self._env)
        self._evidence_root = evidence_root or evidence_dir(self._env)
        self._events: List[NowEvent] = []
        self._subscribers: Dict[str, List[Callable]] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KORENOW_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreNow halted")

    def publish(self, event_type: str, payload: Dict[str, Any], topic: str = "korenow-events") -> NowEvent:
        """Publish a sovereign real-time event."""
        self._kill_check()
        event_id = f"NOW-{uuid.uuid4().hex.upper()[:12]}"
        event = NowEvent(
            event_id=event_id,
            event_type=event_type,
            payload=payload,
            topic=topic,
        )
        sealed = self._seal(
            f"korenow_{event_id}",
            {"event_id": event_id, "event_type": event_type, "topic": topic, "version": VERSION},
        )
        event.canonical_sha256 = sealed.get("canonical_sha256", "")
        event.lick_signature_hex = sealed.get("lick_signature_hex", "")
        event.evidence_path = sealed.get("evidence_path", "")
        self._events.append(event)

        _eb_publish(topic, {
            "event_id": event_id,
            "event_type": event_type,
            "payload": payload,
            "version": VERSION,
            "ts": utcnow(),
        })

        # Notify subscribers
        for fn in self._subscribers.get(topic, []):
            try:
                fn(event)
            except Exception as exc:
                logger.error("KoreNow: subscriber error on topic %s: %s", topic, exc)

        logger.debug("KoreNow: event %s published to %s", event_id, topic)
        return event

    def subscribe(self, topic: str, callback: Callable) -> None:
        """Subscribe to a sovereign event topic."""
        self._kill_check()
        self._subscribers.setdefault(topic, []).append(callback)

    def snapshot(self) -> NowSnapshot:
        """Capture a point-in-time snapshot of the sovereign event stream."""
        self._kill_check()
        snapshot_id = f"SNAP-{uuid.uuid4().hex.upper()[:12]}"
        topics = list({e.topic for e in self._events})

        snap = NowSnapshot(
            snapshot_id=snapshot_id,
            event_count=len(self._events),
            topics=topics,
        )
        sealed = self._seal(
            f"korenow_snapshot_{snapshot_id}",
            {"snapshot_id": snapshot_id, "event_count": len(self._events), "topics": topics, "version": VERSION},
        )
        snap.canonical_sha256 = sealed.get("canonical_sha256", "")
        snap.lick_signature_hex = sealed.get("lick_signature_hex", "")
        snap.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("korenow-events", {
            "event": "snapshot_captured",
            "snapshot_id": snapshot_id,
            "event_count": len(self._events),
            "version": VERSION,
            "ts": utcnow(),
        })
        return snap

    def get_events(self, topic: Optional[str] = None) -> List[NowEvent]:
        """Return all events, optionally filtered by topic."""
        self._kill_check()
        if topic:
            return [e for e in self._events if e.topic == topic]
        return list(self._events)


if __name__ == "__main__":
    kn = KoreNow()
    event = kn.publish("SOVEREIGN_ACTIVATION", {"system": "KoreNet", "version": VERSION})
    print(json.dumps(asdict(event), indent=2))
