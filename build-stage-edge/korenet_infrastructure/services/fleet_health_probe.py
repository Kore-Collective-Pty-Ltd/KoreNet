"""Live fleet health probes from Option 3 service inventory - no simulated status."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import concurrent.futures
import json
import logging
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.FleetHealthProbe")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_INVENTORY_PATH = _REPO_ROOT / "config" / "fleet" / "service-inventory.option3.yaml"


def _load_inventory() -> List[Dict[str, Any]]:
    try:
        import yaml
    except ImportError:
        return []

    if not _INVENTORY_PATH.is_file():
        return []
    with _INVENTORY_PATH.open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh) or {}
    return list(data.get("services") or [])


def _probe_url(url: str, timeout: float = 6.0) -> Dict[str, Any]:
    started = time.perf_counter()
    try:
        req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(512).decode("utf-8", errors="replace")
            latency_ms = int((time.perf_counter() - started) * 1000)
            return {
                "url": url,
                "statusCode": resp.status,
                "latencyMs": latency_ms,
                "healthy": 200 <= resp.status < 300,
                "bodyPreview": body[:120],
            }
    except urllib.error.HTTPError as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return {
            "url": url,
            "statusCode": exc.code,
            "latencyMs": latency_ms,
            "healthy": False,
            "error": str(exc.reason),
        }
    except Exception as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return {
            "url": url,
            "statusCode": 0,
            "latencyMs": latency_ms,
            "healthy": False,
            "error": str(exc),
        }


def probe_service(service: Dict[str, Any], *, path: str = "/health") -> Dict[str, Any]:
    host = str(service.get("host") or "").strip()
    key = str(service.get("key") or host)
    domain = str(service.get("domain") or "")
    expected = service.get("expected") or {}
    expected_health = int(expected.get("health") or 200)

    if not host:
        return {
            "service": key,
            "domain": domain,
            "healthy": False,
            "error": "missing_host",
            "dataSource": "fleet_inventory",
        }

    url = f"https://{host}{path}"
    result = _probe_url(url)
    accepted = {expected_health, 200, 404} if expected_health == 404 else {expected_health, 200}
    healthy = result.get("statusCode") in accepted or (
        expected_health == 403 and result.get("statusCode") == 403
    )

    return {
        "service": key,
        "host": host,
        "domain": domain,
        "url": url,
        "statusCode": result.get("statusCode"),
        "latencyMs": result.get("latencyMs"),
        "healthy": healthy,
        "expectedHealth": expected_health,
        "error": result.get("error"),
        "dataSource": "live_http_probe",
    }


def probe_services(
    *,
    domain: Optional[str] = None,
    keys: Optional[List[str]] = None,
    max_workers: int = 12,
) -> List[Dict[str, Any]]:
    """Probe fleet services; filter by domain or explicit service keys."""
    inventory = _load_inventory()
    selected: List[Dict[str, Any]] = []
    key_set = set(keys or [])
    for svc in inventory:
        if keys and svc.get("key") not in key_set:
            continue
        if domain and svc.get("domain") != domain:
            continue
        selected.append(svc)

    if not selected:
        return []

    results: List[Dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(probe_service, svc) for svc in selected]
        for fut in concurrent.futures.as_completed(futures):
            try:
                results.append(fut.result())
            except Exception as exc:
                results.append({"healthy": False, "error": str(exc), "dataSource": "probe_error"})

    results.sort(key=lambda r: str(r.get("service", "")))
    return results


def probe_internal_path(base_url: str, path: str) -> Dict[str, Any]:
    """Probe a path on the local/API base (for FastAPI routes during tests)."""
    url = f"{base_url.rstrip('/')}{path}"
    result = _probe_url(url)
    result["service"] = path
    result["dataSource"] = "live_http_probe"
    return result


def probe_summary(results: List[Dict[str, Any]]) -> Dict[str, Any]:
    total = len(results)
    live = sum(1 for r in results if r.get("healthy"))
    return {
        "total": total,
        "live": live,
        "degraded": total - live,
        "allLive": total > 0 and live == total,
    }
