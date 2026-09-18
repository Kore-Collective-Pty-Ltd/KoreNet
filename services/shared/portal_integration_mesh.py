"""
Cross-portal integration mesh - shared probe and federation status for layer-3 portals.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:
    from .portal_sovereign_profile import (
        CANONICAL_PASSPORT_TIER,
        build_sovereign_ui_config,
        merge_health_payload,
        sovereign_activation_flags,
    )
else:
    from portal_sovereign_profile import (
        CANONICAL_PASSPORT_TIER,
        build_sovereign_ui_config,
        merge_health_payload,
        sovereign_activation_flags,
    )

_file = Path(__file__).resolve()
try:
    _REPO_ROOT = _file.parents[2]
except IndexError:
    _REPO_ROOT = _file.parent

_REGISTRY_PATH = _REPO_ROOT / "config" / "fleet" / "portal-ecosystem-registry.yaml"
if not _REGISTRY_PATH.is_file():
    _alt = Path("/app/repo/config/fleet/portal-ecosystem-registry.yaml")
    if _alt.is_file():
        _REGISTRY_PATH = _alt

_DEFAULT_HOSTS: dict[str, str] = {
    "ncd": "ncd.korenet.cloud",
    "crm": "crm.korenet.cloud",
    "admin": "admin.korenet.cloud",
    "superadmin": "superadmin.korenet.cloud",
    "academy": "academy.korenet.cloud",
    "suite": "suite.korenet.cloud",
    "one": "one.korenet.cloud",
    "cards": "cards.korenet.cloud",
    "cardpairing": "cardpairing.korenet.cloud",
    "omniview": "omniview.korenet.cloud",
    "korehq": "korehq.korenet.cloud",
    "omega777": "omega777.korenet.cloud",
}


def _load_registry() -> dict[str, Any]:
    if not _REGISTRY_PATH.is_file():
        return {}
    try:
        import yaml

        with _REGISTRY_PATH.open(encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except Exception:
        return {}


def portal_host(key: str) -> str:
    env_key = f"{key.upper().replace('-', '_')}_PORTAL_PUBLIC_URL"
    raw = os.environ.get(env_key) or os.environ.get(f"{key.upper()}_URL")
    if raw:
        return raw.rstrip("/").replace("https://", "").replace("http://", "")
    reg = _load_registry()
    for entry in reg.get("portals") or []:
        if entry.get("key") == key:
            return str(entry.get("host") or _DEFAULT_HOSTS.get(key, ""))
    for entry in reg.get("externalHubs") or []:
        if entry.get("key") == key:
            return str(entry.get("host") or _DEFAULT_HOSTS.get(key, ""))
    return _DEFAULT_HOSTS.get(key, f"{key}.korenet.cloud")


def _http_get(url: str, *, timeout: float = 4.0) -> dict[str, Any] | None:
    try:
        req = urllib.request.Request(
            url, method="GET", headers={"Accept": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(8192).decode("utf-8", errors="replace")
            if "application/json" in (resp.headers.get("Content-Type") or ""):
                payload = json.loads(body)
                if not isinstance(payload, dict):
                    payload = {"value": payload}
            else:
                payload = {"status": "ok", "bodyPreview": body[:200]}
            payload["_httpStatus"] = resp.status
            return payload
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read(4096).decode("utf-8", errors="replace")
            payload = json.loads(body)
            if not isinstance(payload, dict):
                payload = {"value": payload}
        except Exception:
            payload = {"status": "error", "error": str(exc.reason)}
        payload["_httpStatus"] = exc.code
        payload["_httpError"] = True
        return payload
    except Exception:
        return None


def probe_portal(
    key: str,
    *,
    path: str = "/health",
    timeout: float = 4.0,
    use_https: bool = True,
) -> dict[str, Any]:
    host = portal_host(key)
    scheme = "https" if use_https else "http"
    url = f"{scheme}://{host}{path}"
    payload = _http_get(url, timeout=timeout)
    http_status = int(payload.get("_httpStatus", 0)) if payload is not None else 0
    reported_status = str((payload or {}).get("status", "")).strip().lower()
    healthy = (
        payload is not None
        and 200 <= http_status < 300
        and reported_status not in {"degraded", "error", "failed", "unhealthy"}
    )
    return {
        "key": key,
        "host": host,
        "url": url,
        "reachable": payload is not None,
        "healthy": healthy,
        "httpStatus": http_status,
        "error": (
            None
            if healthy
            else (payload or {}).get("error") or reported_status or "unreachable"
        ),
        "payload": payload or {},
    }


def peer_keys_for(portal_key: str) -> list[str]:
    reg = _load_registry()
    for entry in reg.get("portals") or []:
        if entry.get("key") == portal_key:
            return list(entry.get("peers") or [])
    defaults: dict[str, list[str]] = {
        "ncd": ["crm", "admin", "superadmin", "one", "suite", "academy"],
        "crm": ["ncd", "admin", "superadmin", "one", "suite", "academy"],
        "admin": ["superadmin", "one", "crm", "ncd", "suite", "academy"],
        "superadmin": ["admin", "one", "crm", "ncd", "suite", "academy", "cards"],
        "academy": ["one", "korehq", "admin", "suite", "crm", "ncd"],
        "suite": ["one", "admin", "superadmin", "academy"],
        "one": ["admin", "superadmin", "suite", "academy", "crm", "ncd", "korehq"],
    }
    return defaults.get(portal_key, ["one", "admin"])


def build_integration_status(
    portal_key: str,
    *,
    service_name: str = "",
    public_url: str = "",
    no_recurse: bool = False,
    extra_peers: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build /api/apex/integration-status payload for any portal."""
    host = portal_host(portal_key)
    if not public_url:
        public_url = f"https://{host}"
    profile = build_sovereign_ui_config(
        portal_key,
        public_url=public_url,
        korenet_api_url=os.environ.get("KORENET_API_URL", "https://api.korenet.cloud"),
    )
    peers: dict[str, Any] = {}
    for peer in peer_keys_for(portal_key):
        if no_recurse:
            peers[peer] = probe_portal(peer, path="/health")
        else:
            probe = probe_portal(peer, path="/api/apex/integration-status")
            if not probe["reachable"]:
                probe = probe_portal(peer, path="/health")
            peers[peer] = probe

    api_url = os.environ.get("KORENET_API_URL", "https://api.korenet.cloud").rstrip("/")
    api_health = _http_get(f"{api_url}/health") or _http_get(
        f"{api_url}/api/v1/suite/health"
    )
    peers["korenet_api"] = {
        "url": api_url,
        "reachable": api_health is not None,
        "healthy": (api_health or {}).get("status") in ("healthy", "ok"),
        "payload": api_health or {},
    }

    if extra_peers:
        peers.update(extra_peers)

    reachable = sum(1 for p in peers.values() if p.get("reachable"))
    healthy = sum(1 for p in peers.values() if p.get("healthy"))
    return {
        "portal": portal_key,
        "service": service_name or portal_key,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sovereign_profile": profile,
        "passport_tier": CANONICAL_PASSPORT_TIER,
        "activation": sovereign_activation_flags(),
        "peers": peers,
        "peer_reachable": reachable,
        "peer_healthy": healthy,
        "peer_total": len(peers),
        "federation_grade": profile["apex_grade"],
        "mesh_status": "OPERATIONAL" if healthy == len(peers) else "DEGRADED",
    }


def probe_all_portals(*, integration: bool = True) -> list[dict[str, Any]]:
    reg = _load_registry()
    keys = [p.get("key") for p in reg.get("portals") or [] if p.get("key")]
    if not keys:
        keys = list(_DEFAULT_HOSTS.keys())
    results = []
    for key in keys:
        path = "/api/apex/integration-status" if integration else "/health"
        for p in reg.get("portals") or []:
            if p.get("key") == key:
                path = p.get("integrationPath") or path
                break
        results.append(probe_portal(key, path=path))
    return results


def merge_portal_health(
    base: dict[str, Any], portal_key: str, **url_kwargs: str
) -> dict[str, Any]:
    return merge_health_payload(base, portal_key, **url_kwargs)
