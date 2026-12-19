"""Read-only upstream aggregation for Arena.

Arena reads from Payment Confirmation Fabric (ledger truth / twins /
confirmation) and the Continental Bridge control plane (topology / routes /
connectors / health). Every call is bounded by timeout + circuit breaker and
returns a structured result:

    {"available": True,  "data": ...}
    {"available": False, "error": {"code": ..., "detail": ...}}

UNAVAILABLE is a first-class answer — Arena never fabricates upstream state.
Outbound calls carry LICK signatures when the fleet key is provisioned.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

from .config import ArenaConfig
from .security import FleetSecurity

logger = logging.getLogger("arena.upstreams")


class _Breaker:
    def __init__(self, failure_threshold: int, reset_s: int) -> None:
        self._threshold = failure_threshold
        self._reset_s = reset_s
        self._failures = 0
        self._opened_at: Optional[float] = None

    @property
    def open(self) -> bool:
        if self._opened_at is None:
            return False
        if time.monotonic() - self._opened_at >= self._reset_s:
            return False  # half-open probe allowed
        return True

    def success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def failure(self) -> None:
        self._failures += 1
        if self._failures >= self._threshold:
            self._opened_at = time.monotonic()


class Upstreams:
    """Bounded, honest reader over PCF + Continental Bridge."""

    def __init__(self, config: ArenaConfig, security: FleetSecurity) -> None:
        self._cfg = config
        self._security = security
        self._breakers = {
            "pcf": _Breaker(config.upstream_breaker_failures, config.upstream_breaker_reset_s),
            "bridge": _Breaker(config.upstream_breaker_failures, config.upstream_breaker_reset_s),
        }

    def _base(self, upstream: str) -> Optional[str]:
        return {
            "pcf": self._cfg.pcf_base_url,
            "bridge": self._cfg.bridge_base_url,
        }.get(upstream) or None

    def get(self, upstream: str, path: str) -> Dict[str, Any]:
        base = self._base(upstream)
        if not base:
            return {"available": False, "error": {"code": "UPSTREAM_NOT_CONFIGURED",
                                                  "detail": f"{upstream} base URL not configured"}}
        breaker = self._breakers[upstream]
        if breaker.open:
            return {"available": False, "error": {"code": "UPSTREAM_CIRCUIT_OPEN",
                                                  "detail": f"{upstream} circuit breaker open"}}
        url = f"{base}{path}"
        headers = {"Accept": "application/json"}
        try:
            # The inbound convention binds METHOD + path only (no query) —
            # strip any query string before signing.
            headers.update(
                self._security.lick.sign_request("GET", path.split("?", 1)[0]).as_headers()
            )
        except Exception:
            pass  # report-only signing — never blocks a read
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self._cfg.upstream_timeout_s) as resp:
                breaker.success()
                return {"available": True, "data": json.loads(resp.read().decode("utf-8"))}
        except urllib.error.HTTPError as exc:
            breaker.success()  # reached the service; HTTP error is a real answer
            try:
                detail = json.loads(exc.read().decode("utf-8"))
            except Exception:
                detail = str(exc)
            return {"available": True, "data": None, "httpStatus": exc.code,
                    "error": {"code": "UPSTREAM_HTTP_ERROR", "detail": detail}}
        except Exception as exc:
            breaker.failure()
            logger.warning("upstream %s GET %s failed: %s", upstream, path, exc)
            return {"available": False, "error": {"code": "UPSTREAM_UNREACHABLE", "detail": str(exc)[:300]}}

    # ---- PCF read surface ----
    def pcf_health(self) -> Dict[str, Any]:
        return self.get("pcf", "/health")

    def pcf_readyz(self) -> Dict[str, Any]:
        return self.get("pcf", "/readyz")

    def payment_confirmation(self, payment_id: str) -> Dict[str, Any]:
        return self.get("pcf", f"/payments/{payment_id}/confirmation")

    def payment_twin(self, payment_id: str) -> Dict[str, Any]:
        return self.get("pcf", f"/payments/{payment_id}/twin")

    def payment_convergence(self, payment_id: str) -> Dict[str, Any]:
        return self.get("pcf", f"/payments/{payment_id}/convergence")

    def payment_ledger_truth(self, payment_id: str) -> Dict[str, Any]:
        return self.get("pcf", f"/payments/{payment_id}/ledger-truth")

    def ledger_events(self, uetr: str = "", payment_id: str = "", correlation_id: str = "") -> Dict[str, Any]:
        params = []
        if uetr:
            params.append(f"uetr={uetr}")
        if payment_id:
            params.append(f"paymentId={payment_id}")
        if correlation_id:
            params.append(f"correlationId={correlation_id}")
        return self.get("pcf", "/ledger/events" + (f"?{'&'.join(params)}" if params else ""))

    def ledger_sources(self) -> Dict[str, Any]:
        return self.get("pcf", "/ledger/sources")

    def ledger_topics(self) -> Dict[str, Any]:
        return self.get("pcf", "/ledger/topics")

    def watch_status(self) -> Dict[str, Any]:
        return self.get("pcf", "/watch/status")

    # ---- Continental Bridge read surface ----
    def bridge_health(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/health")

    def bridge_status(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/status")

    def bridge_topology(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/topology")

    def bridge_banks(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/banks")

    def bridge_nodes(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/nodes/catalog")

    def bridge_routes(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/routes")

    def bridge_connectors(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/connectors")

    def bridge_connector_state(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/connectors/state")

    def bridge_readiness(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/readiness")

    def bridge_gaps(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/gaps")

    def bridge_discovery(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/discovery")

    def bridge_map(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/map")

    def bridge_events(self) -> Dict[str, Any]:
        return self.get("bridge", "/api/v1/bridge/events")

    def status_summary(self) -> Dict[str, Any]:
        """Aggregate upstream health — every leg reported truthfully."""
        pcf = self.pcf_health()
        bridge = self.bridge_health()
        return {
            "pcf": {"available": pcf.get("available"), "detail": pcf.get("data") or pcf.get("error")},
            "continentalBridge": {"available": bridge.get("available"),
                                  "detail": bridge.get("data") or bridge.get("error")},
        }
