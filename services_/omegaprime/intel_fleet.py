"""Financial + sovereign/jurisdictional intelligence fleet (OmegaPrime W012).

Read-only fleet surface over the deployed intelligence services: the
omega30 financial-intelligence fleet (aml, fraud, kyc, sanctions,
surveillance, settlement-risk, liquidity, recon, regreporting,
counterparty) and the sovereign/jurisdictional identity anchors
(koreid, korekyc, korenet-sovereign-core, licksovereign).

Each entry is probed at ``http://<svc>.default.svc.cluster.local/health``
with a short timeout; unreachable services report DOWN — the fleet view
never hides a dead service. Read-only: no credentials, no writes.
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

SCHEMA = "korenet.intelligence-fleet/v1"
NAMESPACE = "default"
PROBE_TIMEOUT = 3.0

FINANCIAL_FLEET: List[Dict[str, str]] = [
    {"id": "aml-intelligence", "domain": "financial",
     "jurisdictional": False},
    {"id": "counterparty-intelligence", "domain": "financial",
     "jurisdictional": False},
    {"id": "fraud-intelligence", "domain": "financial",
     "jurisdictional": False},
    {"id": "kyc-intelligence", "domain": "financial",
     "jurisdictional": True},
    {"id": "liquidity-intelligence", "domain": "financial",
     "jurisdictional": False},
    {"id": "recon-intelligence", "domain": "financial",
     "jurisdictional": False},
    {"id": "regreporting-intelligence", "domain": "financial",
     "jurisdictional": True},
    {"id": "sanctions-intelligence", "domain": "financial",
     "jurisdictional": True},
    {"id": "settlement-risk-intelligence", "domain": "financial",
     "jurisdictional": False},
    {"id": "surveillance-intelligence", "domain": "financial",
     "jurisdictional": False},
]

SOVEREIGN_FLEET: List[Dict[str, str]] = [
    {"id": "koreid", "domain": "sovereign-jurisdictional",
     "jurisdictional": True},
    {"id": "korekyc", "domain": "sovereign-jurisdictional",
     "jurisdictional": True},
    {"id": "korenet-sovereign-core", "domain": "sovereign-jurisdictional",
     "jurisdictional": True},
    {"id": "licksovereign", "domain": "sovereign-jurisdictional",
     "jurisdictional": True},
]


def _service_name(entry: Dict[str, str]) -> str:
    """omega30 entries deploy as omega30-<id>; sovereign anchors keep their id."""
    if entry["domain"] == "financial":
        return f"omega30-{entry['id']}"
    return entry["id"]


def _health_url(entry: Dict[str, str]) -> str:
    return (f"http://{_service_name(entry)}.{NAMESPACE}.svc.cluster.local"
            "/health")


def probe_entry(entry: Dict[str, str],
                timeout: float = PROBE_TIMEOUT) -> Dict[str, Any]:
    url = _health_url(entry)
    started = time.monotonic()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            body = resp.read(4096)
            latency_ms = round((time.monotonic() - started) * 1000, 1)
            status = "UP" if 200 <= resp.status < 300 else "DEGRADED"
            detail: Dict[str, Any] = {"httpStatus": resp.status}
            try:
                parsed = json.loads(body.decode("utf-8", "replace"))
                for k in ("status", "version", "service"):
                    if k in parsed:
                        detail[k] = parsed[k]
            except (ValueError, UnicodeDecodeError):
                pass
            return {**entry, "service": _service_name(entry), "url": url,
                    "status": status, "latencyMs": latency_ms,
                    "detail": detail}
    except urllib.error.HTTPError as exc:
        latency_ms = round((time.monotonic() - started) * 1000, 1)
        return {**entry, "service": _service_name(entry), "url": url,
                "status": "DEGRADED", "latencyMs": latency_ms,
                "detail": {"httpStatus": exc.code, "error": str(exc)[:120]}}
    except Exception as exc:  # URLError, timeout, DNS — honest DOWN
        latency_ms = round((time.monotonic() - started) * 1000, 1)
        return {**entry, "service": _service_name(entry), "url": url,
                "status": "DOWN", "latencyMs": latency_ms,
                "detail": {"error": f"{type(exc).__name__}: {exc}"[:160]}}


def fleet_overview(timeout: float = PROBE_TIMEOUT) -> Dict[str, Any]:
    groups: Dict[str, List[Dict[str, str]]] = {
        "financial": FINANCIAL_FLEET,
        "sovereign-jurisdictional": SOVEREIGN_FLEET,
    }
    out_groups: Dict[str, Any] = {}
    total_up = total = 0
    for gname, entries in groups.items():
        probed = [probe_entry(e, timeout) for e in entries]
        up = sum(1 for p in probed if p["status"] == "UP")
        total_up += up
        total += len(probed)
        out_groups[gname] = {
            "count": len(probed),
            "up": up,
            "down": sum(1 for p in probed if p["status"] == "DOWN"),
            "degraded": sum(1 for p in probed if p["status"] == "DEGRADED"),
            "services": probed,
        }
    return {
        "schema": SCHEMA,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "scope": "in-cluster service health probes; intelligence payloads "
                 "remain on each service's own API",
        "totals": {"services": total, "up": total_up,
                   "availabilityPct": round(100.0 * total_up / total, 1)
                   if total else 0.0},
        "fleets": out_groups,
    }


def fleet_detail(service_id: str,
                 timeout: float = PROBE_TIMEOUT) -> Optional[Dict[str, Any]]:
    for e in FINANCIAL_FLEET + SOVEREIGN_FLEET:
        if e["id"] == service_id:
            return probe_entry(e, timeout)
    return None
