"""Best-effort client binding Benjii Prime to the KoreNet Prime Agent OS.

Lets Benjii register itself in the Agent OS fleet registry and read the unified
operational posture (Command Centre rollup). Stdlib-only (urllib) so it adds no
dependency, and **fail-open by design**: every call swallows errors and returns
a falsy result, so an Agent-OS outage can NEVER block or break Benjii Prime.

Activates only when ``KORENET_PRIME_URL`` is set (in-cluster:
``http://korenet-prime``). When unset, ``client_from_env()`` returns ``None`` and
all wiring is a no-op.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional


class KorenetPrimeClient:
    def __init__(self, base_url: str, timeout: float = 3.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _request(self, method: str, path: str,
                 body: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}{path}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"accept": "application/json"}
        if data is not None:
            headers["content-type"] = "application/json"
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
        except (urllib.error.URLError, TimeoutError, ValueError, OSError):
            # Fail-open: the caller treats None/False as "Agent OS unavailable".
            return None

    def register(self, agent_id: str, display_name: str,
                 capabilities: List[str], tier: int) -> bool:
        """Register (idempotent upsert) this agent in the Agent OS registry."""
        result = self._request(
            "POST",
            "/api/v1/agents/register",
            {
                "agentId": agent_id,
                "displayName": display_name,
                "capabilities": capabilities,
                "tier": tier,
            },
        )
        return bool(result and result.get("registered"))

    def get_overview(self) -> Optional[Dict[str, Any]]:
        """Read the unified operational posture (fleet/threat/compliance/risk)."""
        return self._request("GET", "/api/v1/gadget/overview")


def client_from_env() -> Optional[KorenetPrimeClient]:
    """Return a client if ``KORENET_PRIME_URL`` is configured, else ``None``."""
    base = os.getenv("KORENET_PRIME_URL", "").strip()
    if not base:
        return None
    try:
        timeout = float(os.getenv("KORENET_PRIME_TIMEOUT", "3.0"))
    except ValueError:
        timeout = 3.0
    return KorenetPrimeClient(base, timeout=timeout)
