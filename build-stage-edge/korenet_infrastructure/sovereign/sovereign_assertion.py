"""
KoreNet Sovereign Assertion Engine — v7.7.7
===========================================
Absolute, irrevocable, multi-nation sovereignty assertion across all 54 African
nations plus global correspondent hubs.  Broadcasts sovereignty declarations,
enforces LICK-signed proof-of-sovereignty records, and perpetually re-asserts
at a configurable cadence to ensure no gap in sovereign coverage.

Kill-switch: ASSERTION-KILL-OVERRIDE-OMEGA
Evidence:     deployments/sovereign_evidence/sovereign_assertion/
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.SovereignAssertion")

try:
    from korenet_infrastructure.middleware.event_bus_singleton import (
        _publish as _eb_publish,
        _emergency_eh_publish as _eh_emergency,
    )
except ImportError as _sa_import_err:
    import json as _json_sa
    import os as _os_sa
    logger.critical(
        "FAIL-GATE [sovereign_assertion]: event_bus_singleton import failed — "
        "sovereignty events will NOT be published. Error: %s",
        _sa_import_err,
    )
    _conn_sa = _os_sa.environ.get("KORENET_EVENTHUB_CONNECTION_STRING", "")
    _hub_sa = _os_sa.environ.get("KORENET_EVENTHUB_ERROR_HUB", "korenet-infrastructure-errors")
    if _conn_sa:
        try:
            from azure.eventhub import EventHubProducerClient as _P_sa, EventData as _D_sa  # type: ignore
            _pl_sa = _json_sa.dumps({
                "event_type": "SOVEREIGN_ASSERTION_IMPORT_FAILURE",
                "severity": "CRITICAL",
                "error": str(_sa_import_err),
                "source": "sovereign_assertion",
            }).encode()
            with _P_sa.from_connection_string(_conn_sa, eventhub_name=_hub_sa) as _c_sa:
                _b_sa = _c_sa.create_batch()
                _b_sa.add(_D_sa(_pl_sa))
                _c_sa.send_batch(_b_sa)
        except Exception:
            pass  # Absolute last-resort EH emit — cannot log further here

    def _eb_publish(topic: str, payload: dict) -> None:  # type: ignore[misc]
        logger.error(
            "FAIL-GATE [sovereign_assertion]: _eb_publish dropped topic=%s "
            "(event_bus_singleton unavailable)",
            topic,
        )

    def _eh_emergency(event_type: str, details: dict) -> None:  # type: ignore[misc]
        pass

VERSION = "7.7.7"
SOVEREIGN_API = "https://api.korenet.cloud"
KILL_SWITCH_CODE = "ASSERTION-KILL-OVERRIDE-OMEGA"
PERPETUAL_INTERVAL = 120  # seconds between full re-assertion sweeps

# All 54 African sovereign nations (ISO 3166-1 alpha-2)
AFRICAN_NATIONS: List[str] = [
    "DZ", "AO", "BJ", "BW", "BF", "BI", "CM", "CV", "CF", "TD",
    "KM", "CG", "CD", "CI", "DJ", "EG", "GQ", "ER", "SZ", "ET",
    "GA", "GM", "GH", "GN", "GW", "KE", "LS", "LR", "LY", "MG",
    "MW", "ML", "MR", "MU", "MA", "MZ", "NA", "NE", "NG", "RW",
    "ST", "SN", "SL", "SO", "ZA", "SS", "SD", "TZ", "TG", "TN",
    "UG", "ZM", "ZW", "SC",
]

# Global correspondent hubs
GLOBAL_HUBS: List[str] = [
    "US-NYC", "GB-LON", "CH-ZRH", "SG-SIN", "HK-HKG", "AE-DXB",
    "DE-FRA", "LU-LUX", "JP-TKY", "AU-SYD",
]

# Assertion endpoint paths
ASSERTION_ENDPOINTS: List[str] = [
    "/v1/sovereign/assert",
    "/v1/sovereign/declaration",
    "/v1/sovereign/finality/assert",
    "/v1/broadcast/sovereignty",
    "/v1/ull/assert",
    "/v1/ledger/sovereignty-stamp",
]

EVIDENCE_DIR = "deployments/sovereign_evidence/sovereign_assertion"


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _seal(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()


def _lick_sign(payload: Dict[str, Any]) -> str:
    key_env_vars = [
        "UNIVERSAL_LICK_HMAC_KEY",
        "KORE_LICK_HMAC_KEY",
        "LICK_HMAC_SECRET",
    ]
    key = None
    for var in key_env_vars:
        key = os.environ.get(var)
        if key:
            break
    if not key:
        logger.critical(
            "FAIL-GATE [sovereign_assertion._lick_sign]: no LICK HMAC key found in env "
            "(UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY / LICK_HMAC_SECRET unset). "
            "Routing LICK_KEY_MISSING to Event Hub."
        )
        _eh_emergency("LICK_KEY_MISSING", {
            "source": "sovereign_assertion._lick_sign",
            "error": "no LICK HMAC key in env — check UNIVERSAL_LICK_HMAC_KEY / KORE_LICK_HMAC_KEY",
        })
        raise RuntimeError(
            "sovereign_assertion._lick_sign: LICK HMAC key not configured. "
            "Set UNIVERSAL_LICK_HMAC_KEY or KORE_LICK_HMAC_KEY."
        )
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hmac.new(key.encode(), body.encode(), hashlib.sha256).hexdigest()


def _http_post(url: str, payload: Dict[str, Any], timeout: int = 15) -> Dict[str, Any]:
    headers = {
        "Content-Type": "application/json",
        "X-Sovereign-Version": VERSION,
        "X-Lick-Sig": _lick_sign(payload),
        "X-Request-Id": str(uuid.uuid4()),
    }
    jwt = os.environ.get("SUPERADMIN_JWT_TOKEN", "")
    if jwt:
        headers["Authorization"] = f"Bearer {jwt}"

    try:
        import requests as _req
        resp = _req.post(url, json=payload, headers=headers, timeout=timeout)
        return {"status_code": resp.status_code, "ok": resp.ok, "body": resp.text}
    except Exception as _req_exc:
        logger.warning("_http_post requests failed for %s: %s — trying urllib", url, _req_exc)

    try:
        import urllib.request as _ur
        data = json.dumps(payload).encode()
        req = _ur.Request(url, data=data, headers=headers, method="POST")
        with _ur.urlopen(req, timeout=timeout) as r:
            return {"status_code": r.status, "ok": r.status < 400, "body": r.read().decode()}
    except Exception as exc:
        logger.error("_http_post urllib fallback also failed for %s: %s", url, exc)
        _eb_publish("korenet-infrastructure-errors", {
            "event_type": "SOVEREIGN_HTTP_POST_FAILED",
            "severity": "ERROR",
            "url": url,
            "error": str(exc),
            "source": "sovereign_assertion._http_post",
        })
        return {"status_code": 0, "ok": False, "body": str(exc)}


def _save_evidence(name: str, data: Dict[str, Any]) -> None:
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    path = os.path.join(EVIDENCE_DIR, f"{name}.json")
    try:
        with open(path, "w") as fh:
            json.dump(data, fh, indent=2)
    except Exception as exc:
        logger.warning("Evidence save failed: %s", exc)


# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class NationAssertionResult:
    nation: str
    asserted: bool
    endpoint: str
    status_code: int
    timestamp: str
    seal_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal(self.nation, str(self.asserted), self.timestamp)


@dataclass
class SovereignAssertionReport:
    assertion_id: str
    timestamp: str
    total_nations: int
    successful_assertions: int
    failed_assertions: int
    nation_results: List[NationAssertionResult]
    global_hub_results: List[NationAssertionResult]
    fully_sovereign: bool
    seal_hash: str = field(default="")

    def __post_init__(self) -> None:
        if not self.seal_hash:
            self.seal_hash = _seal(
                self.assertion_id,
                str(self.fully_sovereign),
                str(self.successful_assertions),
                self.timestamp,
            )


# ---------------------------------------------------------------------------
# SovereignAssertion
# ---------------------------------------------------------------------------

class SovereignAssertion:
    """
    Absolute, irrevocable sovereign assertion engine.

    Broadcasts LICK-signed sovereignty declarations to all 54 African nations
    and global correspondent hubs.  Perpetually re-asserts sovereignty at
    PERPETUAL_INTERVAL seconds.  Cannot be paused — only the kill-switch can
    halt assertion.
    """

    def __init__(self) -> None:
        self.version = VERSION
        self.armed = True
        self.autonomous = True
        self.kill_switch_active = False
        self._perpetual_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._assertion_count = 0
        self._last_report: Optional[SovereignAssertionReport] = None
        logger.info("[SovereignAssertion] v%s armed — ABSOLUTE SOVEREIGNTY MODE", VERSION)

    # ------------------------------------------------------------------
    # Kill-switch
    # ------------------------------------------------------------------

    def activate_kill_switch(self, code: str) -> bool:
        if code == KILL_SWITCH_CODE:
            with self._lock:
                self.kill_switch_active = True
            logger.critical("[SovereignAssertion] KILL SWITCH ACTIVATED — assertions halted")
            return True
        logger.error("[SovereignAssertion] Invalid kill-switch code")
        return False

    def deactivate_kill_switch(self, code: str) -> bool:
        if code == KILL_SWITCH_CODE:
            with self._lock:
                self.kill_switch_active = False
            logger.info("[SovereignAssertion] Kill switch deactivated — resuming assertions")
            return True
        return False

    # ------------------------------------------------------------------
    # Core assertion logic
    # ------------------------------------------------------------------

    def _assert_nation(self, nation: str) -> NationAssertionResult:
        ts = _utcnow()
        payload = {
            "assertion_id": str(uuid.uuid4()),
            "nation": nation,
            "sovereignty": "ABSOLUTE",
            "irrevocable": True,
            "version": VERSION,
            "timestamp": ts,
            "kill_switch": KILL_SWITCH_CODE,
        }
        # Try each endpoint; first OK wins
        for ep in ASSERTION_ENDPOINTS:
            url = f"{SOVEREIGN_API}{ep}"
            result = _http_post(url, payload)
            if result["ok"]:
                return NationAssertionResult(
                    nation=nation,
                    asserted=True,
                    endpoint=ep,
                    status_code=result["status_code"],
                    timestamp=ts,
                )
        # Last endpoint result even if failed
        url = f"{SOVEREIGN_API}{ASSERTION_ENDPOINTS[-1]}"
        result = _http_post(url, payload)
        return NationAssertionResult(
            nation=nation,
            asserted=result["ok"],
            endpoint=ASSERTION_ENDPOINTS[-1],
            status_code=result["status_code"],
            timestamp=ts,
        )

    def _assert_hub(self, hub: str) -> NationAssertionResult:
        ts = _utcnow()
        payload = {
            "assertion_id": str(uuid.uuid4()),
            "hub": hub,
            "sovereignty": "GLOBAL_CORRESPONDENT",
            "irrevocable": True,
            "version": VERSION,
            "timestamp": ts,
        }
        url = f"{SOVEREIGN_API}/v1/sovereign/hub/assert"
        result = _http_post(url, payload)
        return NationAssertionResult(
            nation=hub,
            asserted=result["ok"],
            endpoint="/v1/sovereign/hub/assert",
            status_code=result["status_code"],
            timestamp=ts,
        )

    def assert_full_sovereignty(self) -> SovereignAssertionReport:
        """Assert sovereignty across all 54 nations + 10 global hubs."""
        if self.kill_switch_active:
            raise RuntimeError("Kill switch active — sovereignty assertion halted")

        assertion_id = str(uuid.uuid4())
        ts = _utcnow()

        import concurrent.futures
        nation_results: List[NationAssertionResult] = []
        hub_results: List[NationAssertionResult] = []

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as ex:
            nation_futures = {ex.submit(self._assert_nation, n): n for n in AFRICAN_NATIONS}
            hub_futures = {ex.submit(self._assert_hub, h): h for h in GLOBAL_HUBS}

            for f in concurrent.futures.as_completed(nation_futures):
                try:
                    nation_results.append(f.result())
                except Exception as exc:
                    nation = nation_futures[f]
                    nation_results.append(NationAssertionResult(
                        nation=nation, asserted=False,
                        endpoint="error", status_code=0, timestamp=ts,
                    ))
                    logger.warning("[SovereignAssertion] Nation %s error: %s", nation, exc)

            for f in concurrent.futures.as_completed(hub_futures):
                try:
                    hub_results.append(f.result())
                except Exception as exc:
                    hub = hub_futures[f]
                    hub_results.append(NationAssertionResult(
                        nation=hub, asserted=False,
                        endpoint="error", status_code=0, timestamp=ts,
                    ))
                    logger.warning("[SovereignAssertion] Hub %s error: %s", hub, exc)

        successful = sum(1 for r in nation_results if r.asserted) + sum(1 for r in hub_results if r.asserted)
        failed = len(nation_results) + len(hub_results) - successful
        fully_sovereign = (failed == 0)

        with self._lock:
            self._assertion_count += 1

        report = SovereignAssertionReport(
            assertion_id=assertion_id,
            timestamp=ts,
            total_nations=len(AFRICAN_NATIONS),
            successful_assertions=successful,
            failed_assertions=failed,
            nation_results=nation_results,
            global_hub_results=hub_results,
            fully_sovereign=fully_sovereign,
        )

        self._last_report = report
        _save_evidence(f"assertion_{assertion_id[:8]}", {
            "assertion_id": assertion_id,
            "timestamp": ts,
            "successful": successful,
            "failed": failed,
            "fully_sovereign": fully_sovereign,
            "seal_hash": report.seal_hash,
        })

        logger.info(
            "[SovereignAssertion] Assertion %s complete — %d/%d asserted | fully_sovereign=%s",
            assertion_id[:8], successful, len(AFRICAN_NATIONS) + len(GLOBAL_HUBS), fully_sovereign,
        )
        _eb_publish("enforcement-events", {
            "event_type": "SOVEREIGNTY_ASSERTION_COMPLETE",
            "assertion_id": assertion_id,
            "successful_assertions": successful,
            "failed_assertions": failed,
            "fully_sovereign": fully_sovereign,
            "severity": "CRITICAL" if not fully_sovereign else "INFO",
            "sovereign_version": VERSION,
        })
        _eb_publish("control-plane-events", {
            "event_type": "SOVEREIGNTY_ASSERTION_COMPLETE",
            "assertion_id": assertion_id,
            "fully_sovereign": fully_sovereign,
            "severity": "INFO",
        })
        return report

    # ------------------------------------------------------------------
    # Perpetual loop
    # ------------------------------------------------------------------

    def start_perpetual(self) -> None:
        """Start perpetual sovereignty assertion daemon thread."""
        if self._perpetual_thread and self._perpetual_thread.is_alive():
            logger.info("[SovereignAssertion] Perpetual loop already running")
            return

        def _loop() -> None:
            logger.info("[SovereignAssertion] Perpetual loop started — interval=%ds", PERPETUAL_INTERVAL)
            while True:
                if not self.kill_switch_active:
                    try:
                        self.assert_full_sovereignty()
                    except Exception as exc:
                        logger.error("[SovereignAssertion] Perpetual iteration error: %s", exc)
                time.sleep(PERPETUAL_INTERVAL)

        self._perpetual_thread = threading.Thread(
            target=_loop, name="SovereignAssertionPerpetual", daemon=True,
        )
        self._perpetual_thread.start()
        logger.info("[SovereignAssertion] Perpetual daemon armed — %ds cadence", PERPETUAL_INTERVAL)

    # ------------------------------------------------------------------
    # Status
    # ------------------------------------------------------------------

    def status(self) -> Dict[str, Any]:
        last = self._last_report
        return {
            "version": VERSION,
            "armed": self.armed,
            "autonomous": self.autonomous,
            "kill_switch_active": self.kill_switch_active,
            "assertion_count": self._assertion_count,
            "perpetual_running": bool(self._perpetual_thread and self._perpetual_thread.is_alive()),
            "last_fully_sovereign": last.fully_sovereign if last else None,
            "last_assertion_id": last.assertion_id if last else None,
            "last_timestamp": last.timestamp if last else None,
        }


# ---------------------------------------------------------------------------
# Singleton & convenience
# ---------------------------------------------------------------------------

_sovereign_assertion_instance: Optional[SovereignAssertion] = None
_singleton_lock = threading.Lock()


def get_sovereign_assertion() -> SovereignAssertion:
    global _sovereign_assertion_instance
    with _singleton_lock:
        if _sovereign_assertion_instance is None:
            _sovereign_assertion_instance = SovereignAssertion()
    return _sovereign_assertion_instance


def assert_full_sovereignty() -> SovereignAssertionReport:
    """Top-level convenience: assert sovereignty and return report."""
    return get_sovereign_assertion().assert_full_sovereignty()
