"""Universal Operations & Treasury Operations SDK (OmegaPrime Wave 005).

One stdlib client surface for the Treasury Operating System
(``omega10-treasury-os``) read/propose API — positions, liquidity coverage,
funding gaps, concentration risk, gated funding-runbook proposals and
history. Any fleet service can ``import treasury_ops_sdk`` (the shared
Dockerfile pattern COPYs ``services/shared`` flat into images) and get a
uniform, fail-open client.

Doctrine:

- **Read + propose only.** The SDK exposes the same read-only/propose-only
  surface as the service — it cannot execute funding, settlement or any
  financial action. ``proposals()`` returns gated runbook drafts; execution
  stays behind the runbook gate + confirmation phrase.
- **Fail-open reads.** Transport/HTTP errors return ``None`` (or ``[]`` for
  list surfaces) so an ops-plane outage never breaks a caller — the same
  posture as ``presence_client`` / ``korenet_prime_client``.
- **Identity when provisioned.** When ``KORENET_FLEET_JWT`` is set the client
  attaches ``Authorization: Bearer``; when a LICK key resolves
  (``LICK_KEY_<AGENT>`` then ``KORENET_LICK_HMAC_KEY``) it signs every request
  per the fleet contract (``timestamp.nonce.sha256(body)`` HMAC-SHA256).
  Keys come from env/Key Vault — never hardcoded.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Dict, List, Optional


def _lick_key(agent_id: str) -> Optional[str]:
    """Resolve the per-agent LICK key (env material, populated from Key Vault)."""
    if agent_id:
        safe = "".join(c if c.isalnum() else "_" for c in agent_id).upper()
        v = os.getenv(f"LICK_KEY_{safe}")
        if v:
            return v
    return os.getenv("KORENET_LICK_HMAC_KEY") or None


class TreasuryOpsClient:
    """Fail-open client over the treasury-os HTTP API."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        *,
        agent_id: str = "fleet-agent",
        jwt_token: Optional[str] = None,
        lick_key: Optional[str] = None,
        timeout: float = 8.0,
    ) -> None:
        self.base_url = (
            base_url
            if base_url is not None
            else os.getenv("TOS_BASE_URL", "").strip()
        ).rstrip("/")
        self.agent_id = agent_id
        self.jwt_token = (
            jwt_token
            if jwt_token is not None
            else os.getenv("KORENET_FLEET_JWT", "").strip() or None
        )
        self.lick_key = lick_key if lick_key is not None else _lick_key(agent_id)
        self.timeout = timeout
        self.last_error: Optional[str] = None

    # ------------------------------------------------------------- plumbing

    def configured(self) -> bool:
        return bool(self.base_url)

    def _sign(self, body: bytes) -> Dict[str, str]:
        """LICK signature headers per the fleet contract (NO_SIGNATURE_NO_TRUST
        is enforced server-side; we only sign when a key is provisioned)."""
        if not self.lick_key:
            return {}
        ts = str(int(time.time()))
        nonce = uuid.uuid4().hex
        body_hash = hashlib.sha256(body or b"").hexdigest()
        sig = hmac.new(
            self.lick_key.encode("utf-8"),
            f"{ts}.{nonce}.{body_hash}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return {
            "x-kore-agent-id": self.agent_id,
            "x-kore-lick-signature": sig,
            "x-kore-lick-timestamp": ts,
            "x-kore-lick-nonce": nonce,
        }

    def _request(
        self,
        method: str,
        path: str,
        body: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        if not self.base_url:
            self.last_error = "TOS_BASE_URL unset"
            return None
        url = f"{self.base_url}{path}"
        if params:
            qs = urllib.parse.urlencode(
                {k: v for k, v in params.items() if v is not None}
            )
            if qs:
                url += f"?{qs}"
        data = json.dumps(body).encode("utf-8") if body is not None else b""
        headers = {
            "accept": "application/json",
            **self._sign(data),
        }
        if data:
            headers["content-type"] = "application/json"
        if self.jwt_token:
            headers["authorization"] = f"Bearer {self.jwt_token}"
        req = urllib.request.Request(url, data=data or None, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw = resp.read().decode("utf-8")
            self.last_error = None
            return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            self.last_error = f"HTTP {exc.code} on {method} {path}"
            return None
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as exc:
            self.last_error = f"{type(exc).__name__}: {exc}"
            return None

    # --------------------------------------------------------------- surface

    def health(self) -> Optional[Dict[str, Any]]:
        return self._request("GET", "/health")

    def report(self, persist: bool = True) -> Optional[Dict[str, Any]]:
        return self._request("GET", "/api/v1/tos/report", params={"persist": persist})

    def positions(self) -> Optional[Dict[str, Any]]:
        return self._request("GET", "/api/v1/tos/positions")

    def liquidity_coverage(self) -> Optional[Dict[str, Any]]:
        return self._request("GET", "/api/v1/tos/liquidity-coverage")

    def funding_gaps(self) -> Optional[Dict[str, Any]]:
        return self._request("GET", "/api/v1/tos/funding-gaps")

    def concentration(self) -> Optional[Dict[str, Any]]:
        return self._request("GET", "/api/v1/tos/concentration")

    def proposals(self) -> List[Dict[str, Any]]:
        """Gated funding-runbook proposals. Read-only output — execution stays
        behind the runbook gate; this never moves value."""
        out = self._request("GET", "/api/v1/tos/proposals")
        if not out:
            return []
        items = out.get("proposals")
        return items if isinstance(items, list) else []

    def history(self, limit: int = 50) -> List[Dict[str, Any]]:
        out = self._request("GET", "/api/v1/tos/history", params={"limit": limit})
        if not out:
            return []
        items = out.get("history") or out.get("items") or out.get("reports")
        return items if isinstance(items, list) else []

    def analyze(self, snapshot: Dict[str, Any], persist: bool = False) -> Optional[Dict[str, Any]]:
        """POST an upstream treasury snapshot for analysis (read/propose only)."""
        return self._request("POST", "/api/v1/tos/analyze", body=snapshot,
                             params={"persist": persist})


def client_from_env(agent_id: Optional[str] = None) -> TreasuryOpsClient:
    """Build a client from environment — unconfigured clients still construct
    (``configured() == False``) so callers can probe without env wiring."""
    return TreasuryOpsClient(
        agent_id=agent_id or os.getenv("KORENET_AGENT_ID", "fleet-agent")
    )
