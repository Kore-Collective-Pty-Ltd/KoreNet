"""HTTP client for KoreSafe wallet provisioning (production REST surface)."""

from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from typing import Any, Dict, Optional

logger = logging.getLogger("KoreNet.LifeBridge.KoreSafeClient")


def _base_url() -> str:
    return (
        os.environ.get("KORESAFE_URL")
        or os.environ.get("KORESAFE_API_BASE")
        or "https://koresafe.korenet.cloud"
    ).rstrip("/")


def _request(
    method: str,
    path: str,
    *,
    payload: Optional[Dict[str, Any]] = None,
    timeout: float = 30.0,
) -> Dict[str, Any]:
    url = f"{_base_url()}{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    token = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("KORENET_ACCESS_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {"success": True}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        try:
            parsed = json.loads(detail)
        except json.JSONDecodeError:
            parsed = {"raw": detail[:500]}
        return {
            "success": False,
            "httpStatus": exc.code,
            "error": parsed,
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


def health() -> Dict[str, Any]:
    return _request("GET", "/health")


def create_wallet(
    *,
    name: str,
    security_level: str = "MILITARY",
    supported_chains: Optional[list[str]] = None,
    enable_sovereign: bool = True,
) -> Dict[str, Any]:
    """Create a KoreSafe wallet and return API response including ETH address."""
    chains = supported_chains or ["ETH"]
    payload = {
        "name": name,
        "securityLevel": security_level,
        "supportedChains": chains,
        "enableFiat": False,
        "enableSovereign": enable_sovereign,
        "enableDigital": True,
    }
    return _request("POST", "/wallets/create", payload=payload)


def extract_eth_address(response: Dict[str, Any]) -> str:
    """Parse ETH address from KoreSafe create-wallet response. Fail-closed."""
    if not response.get("success"):
        raise RuntimeError(
            f"KoreSafe wallet creation failed: {response.get('error') or response}"
        )
    addresses = response.get("addresses") or {}
    eth = addresses.get("ETH") or addresses.get("eth") or {}
    if isinstance(eth, dict):
        addr = str(eth.get("address") or "").strip()
    else:
        addr = str(eth or "").strip()
    if not addr.startswith("0x") or len(addr) != 42:
        raise RuntimeError(f"KoreSafe response missing valid ETH address: {response!r}")
    return addr
