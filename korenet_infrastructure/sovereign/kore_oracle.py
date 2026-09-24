"""
KoreNet KoreOracle — Sovereign Data Oracle Layer

Provides authoritative sovereign data feeds:
- FX rate oracles with LICK evidence sealing
- Settlement price feeds
- Compliance data oracles
- Real-time sovereign data queries

Kill-switch: KOREORACLE-KILL-OVERRIDE-OMEGA
VERSION: 7.7.7
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign._evidence import (
    SovereignEvidenceError,
    evidence_dir,
    load_hmac_key_from_env,
    resolve_lick_hmac_key,
    seal_phase,
    utcnow,
)

logger = logging.getLogger("KoreNet.Sovereign.KoreOracle")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KOREORACLE-KILL-OVERRIDE-OMEGA"

KOREORACLE_API_URL = os.environ.get(
    "KOREORACLE_API_URL",
    "https://api.korenet.cloud/api/v1/oracle",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [kore_oracle]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [kore_oracle]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class OracleDataPoint:
    data_id: str
    feed_type: str
    symbol: str
    value: float
    currency: str
    source: str
    ts: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class OracleFeedSnapshot:
    snapshot_id: str
    feed_type: str
    data_points: int
    status: str
    generated_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


class KoreOracle:
    """
    KoreNet sovereign data oracle — authoritative data feeds with LICK sealing.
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
        self._data_points: Dict[str, OracleDataPoint] = {}

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KOREORACLE_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreOracle halted")

    def publish_data_point(
        self,
        feed_type: str,
        symbol: str,
        value: float,
        currency: str = "USD",
        source: str = "KORENET_SOVEREIGN",
    ) -> OracleDataPoint:
        """Publish a sovereign oracle data point."""
        self._kill_check()
        data_id = f"ORC-{uuid.uuid4().hex.upper()[:12]}"

        dp = OracleDataPoint(
            data_id=data_id,
            feed_type=feed_type,
            symbol=symbol,
            value=value,
            currency=currency,
            source=source,
        )
        sealed = self._seal(
            f"oracle_dp_{data_id}",
            {
                "data_id": data_id,
                "feed_type": feed_type,
                "symbol": symbol,
                "value": value,
                "currency": currency,
                "source": source,
                "version": VERSION,
            },
        )
        dp.canonical_sha256 = sealed.get("canonical_sha256", "")
        dp.lick_signature_hex = sealed.get("lick_signature_hex", "")
        dp.evidence_path = sealed.get("evidence_path", "")
        self._data_points[data_id] = dp

        _eb_publish("koreoracle-events", {
            "event": "data_point_published",
            "data_id": data_id,
            "feed_type": feed_type,
            "symbol": symbol,
            "value": value,
            "version": VERSION,
            "ts": utcnow(),
        })
        return dp

    def query_feed(self, feed_type: str) -> OracleFeedSnapshot:
        """Query all data points for a specific feed type."""
        self._kill_check()
        snapshot_id = f"SNAP-{uuid.uuid4().hex.upper()[:12]}"
        relevant = [dp for dp in self._data_points.values() if dp.feed_type == feed_type]

        snapshot = OracleFeedSnapshot(
            snapshot_id=snapshot_id,
            feed_type=feed_type,
            data_points=len(relevant),
            status="OK",
        )
        sealed = self._seal(
            f"oracle_snapshot_{snapshot_id}",
            {"snapshot_id": snapshot_id, "feed_type": feed_type, "data_points": len(relevant), "version": VERSION},
        )
        snapshot.canonical_sha256 = sealed.get("canonical_sha256", "")
        snapshot.lick_signature_hex = sealed.get("lick_signature_hex", "")
        snapshot.evidence_path = sealed.get("evidence_path", "")

        _eb_publish("koreoracle-events", {
            "event": "feed_queried",
            "snapshot_id": snapshot_id,
            "feed_type": feed_type,
            "data_points": len(relevant),
            "version": VERSION,
            "ts": utcnow(),
        })
        return snapshot

    def get_latest(self, symbol: str) -> Optional[OracleDataPoint]:
        """Get the latest data point for a symbol."""
        self._kill_check()
        matches = [dp for dp in self._data_points.values() if dp.symbol == symbol]
        if not matches:
            return None
        return max(matches, key=lambda d: d.ts)


if __name__ == "__main__":
    oracle = KoreOracle()
    dp = oracle.publish_data_point("FX", "USD/ZAR", 18.42)
    print(json.dumps(asdict(dp), indent=2))
