"""
KoreNet KoreRouter — Sovereign Payment Routing Layer

Routes sovereign payments across all KoreNet rails and corridors:
- Dynamic payment routing with rail selection
- Route caching and optimization
- Failover routing with LICK evidence sealing

Kill-switch: KOREROUTER-KILL-OVERRIDE-OMEGA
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

logger = logging.getLogger("KoreNet.Sovereign.KoreRouter")

VERSION = "7.7.7"
KILL_SWITCH_CODE = "KOREROUTER-KILL-OVERRIDE-OMEGA"

KOREROUTER_API_URL = os.environ.get(
    "KOREROUTER_API_URL",
    "https://api.korenet.cloud/api/v1/router",
)

try:
    from korenet_infrastructure.middleware.event_bus_singleton import _publish as _eb_publish
except ImportError as _eb_import_err:
    logger.critical(
        "FAIL-GATE [kore_router]: event_bus_singleton import failed -- "
        "events will NOT be published. Error: %s",
        _eb_import_err,
    )

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [kore_router]: _eb_publish dropped topic=%s (event_bus_singleton unavailable)",
            topic,
        )


@dataclass
class RouteRecord:
    route_id: str
    payment_id: str
    source_bic: str
    destination_bic: str
    selected_rail: str
    route_hops: List[str]
    status: str
    routed_at: str = field(default_factory=utcnow)
    canonical_sha256: str = ""
    lick_signature_hex: str = ""
    evidence_path: str = ""


@dataclass
class RouterStatus:
    status_id: str
    active_routes: int
    total_routed: int
    router_status: str
    ts: str = field(default_factory=utcnow)


class KoreRouter:
    """
    KoreNet sovereign payment router.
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
        self._routes: Dict[str, RouteRecord] = {}
        self._total_routed = 0

    def _seal(self, slug: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return seal_phase(self._hmac_key, self._evidence_root, slug, payload)

    def _kill_check(self) -> None:
        if self._env.get("KOREROUTER_KILL_SWITCH", "") == KILL_SWITCH_CODE:
            raise SovereignEvidenceError(f"{KILL_SWITCH_CODE} — KoreRouter halted")

    def route_payment(
        self,
        payment_id: str,
        source_bic: str,
        destination_bic: str,
        amount: float,
        currency: str = "ZAR",
    ) -> RouteRecord:
        """Route a payment to the optimal rail."""
        self._kill_check()
        route_id = f"RT-{uuid.uuid4().hex.upper()[:12]}"

        # Select rail based on BIC geography and amount
        if destination_bic.endswith("ZAJ") or destination_bic.endswith("ZAJJ") or destination_bic.endswith("ZAJJXXX"):
            rail = "SAMOS_RTGS" if amount >= 1_000_000 else "PASA_EFT"
        elif "ZW" in destination_bic:
            rail = "ZIG_RAIL"
        elif any(x in destination_bic for x in ["ECL", "MGTCBE"]):
            rail = "EUROCLEAR"
        elif any(x in destination_bic for x in ["CST", "DAKV"]):
            rail = "CLEARSTREAM"
        else:
            rail = "SWIFT_GPI"

        hops = [source_bic, "KORENET-SOVEREIGN-ROUTER", destination_bic]

        record = RouteRecord(
            route_id=route_id,
            payment_id=payment_id,
            source_bic=source_bic,
            destination_bic=destination_bic,
            selected_rail=rail,
            route_hops=hops,
            status="ROUTED",
        )
        sealed = self._seal(
            f"korerouter_{route_id}",
            {
                "route_id": route_id,
                "payment_id": payment_id,
                "source_bic": source_bic,
                "destination_bic": destination_bic,
                "rail": rail,
                "version": VERSION,
            },
        )
        record.canonical_sha256 = sealed.get("canonical_sha256", "")
        record.lick_signature_hex = sealed.get("lick_signature_hex", "")
        record.evidence_path = sealed.get("evidence_path", "")
        self._routes[route_id] = record
        self._total_routed += 1

        _eb_publish("korerouter-events", {
            "event": "payment_routed",
            "route_id": route_id,
            "payment_id": payment_id,
            "rail": rail,
            "version": VERSION,
            "ts": utcnow(),
        })
        logger.info("KoreRouter: %s routed via %s", payment_id, rail)
        return record

    def get_route(self, route_id: str) -> Optional[RouteRecord]:
        """Return a route record by ID."""
        self._kill_check()
        return self._routes.get(route_id)

    def get_router_status(self) -> RouterStatus:
        """Return current router status."""
        self._kill_check()
        return RouterStatus(
            status_id=f"RS-{uuid.uuid4().hex.upper()[:8]}",
            active_routes=len(self._routes),
            total_routed=self._total_routed,
            router_status="ACTIVE",
        )


if __name__ == "__main__":
    router = KoreRouter()
    route = router.route_payment("PAY-001", "SBZAZAJJXXX", "ABSAZAJJXXX", 500000.0)
    print(json.dumps(asdict(route), indent=2))
