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
- **Settlement handoff** raises on missing identity, TLS or policy failures.
- **Other reads.** Transport/HTTP errors return ``None`` (or ``[]`` for
  list surfaces) so an ops-plane outage never breaks a caller — the same
  posture as ``presence_client`` / ``korenet_prime_client``.
- **Identity when provisioned.** When ``KORENET_FLEET_JWT`` is set the client
  attaches ``Authorization: Bearer``; when a LICK key resolves
  (``LICK_KEY_<AGENT>`` then ``KORENET_LICK_HMAC_KEY``) it signs every request
  per the fleet contract (``timestamp.nonce.sha256(body)`` HMAC-SHA256).
  Keys come from env/Key Vault — never hardcoded.
"""

from __future__ import annotations

import http.client
import re
import ssl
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


def fleet_tls_context() -> ssl.SSLContext:
    """Use the workload's current CA and client certificate on each new connection."""
    ctx = ssl.create_default_context(cafile=os.environ["KORENET_FLEET_CA_FILE"])
    ctx.minimum_version = ssl.TLSVersion.TLSv1_3
    ctx.load_cert_chain(os.environ["KORENET_FLEET_CERT_FILE"], os.environ["KORENET_FLEET_KEY_FILE"])
    return ctx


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

    def settlement_handoff(self, reference: str, *, mode: str = "unified",
                           correlation_id: str, policy_revision: str) -> Dict[str, Any]:
        """Verify an exact route over fleet mTLS. No submission or fallback.

        The caller supplies an existing STL reference. Keep it out of query
        logs and use it as the mandate-bound Node Desk reference on handoff.
        """
        if mode not in ("unified", "slt") or not re.fullmatch(r"STL-[A-Za-z0-9][A-Za-z0-9._-]{0,155}", reference):
            raise ValueError("INVALID_SETTLEMENT_SELECTOR")
        if not re.fullmatch(r"[0-9a-f]{12}", policy_revision):
            raise ValueError("INVALID_POLICY_REVISION")
        correlation = str(uuid.UUID(correlation_id))
        tenant = str(uuid.UUID(os.environ["KORENET_TENANT_ID"]))
        if not self.jwt_token or not self.lick_key or not self.agent_id or self.agent_id == "fleet-agent":
            raise ValueError("FLEET_IDENTITY_REQUIRED")
        # Operator-configured origin only. Do not use the TOS base URL or follow redirects.
        origin = urllib.parse.urlsplit(os.environ["KORENET_NATIVE_ROUTE_ORIGIN"])
        if (origin.scheme != "https" or not origin.hostname or origin.username is not None
                or origin.path not in ("", "/") or origin.query or origin.fragment):
            raise ValueError("INVALID_NATIVE_ROUTE_ORIGIN")
        context = fleet_tls_context()
        headers = {
            **self._sign(b""), "Authorization": f"Bearer {self.jwt_token}",
            "X-Tenant-Id": tenant, "X-Correlation-ID": correlation, "Accept": "application/json",
        }
        query = urllib.parse.urlencode({"rail": "USETTL", "mode": mode, "policyRevision": policy_revision})
        conn = http.client.HTTPSConnection(origin.hostname, origin.port, context=context, timeout=self.timeout)
        try:
            conn.request("GET", "/api/unified-settlement/native-route?" + query, headers=headers)
            response = conn.getresponse()
            if response.status != 200 or response.headers.get_content_type() != "application/json":
                raise RuntimeError(f"NATIVE_ROUTE_UNAVAILABLE_{response.status}")
            raw = response.read(16385)
            if len(raw) > 16384:
                raise ValueError("NATIVE_ROUTE_TOO_LARGE")
            data = json.loads(raw)
        finally:
            conn.close()
        expected = {"network": "USETTL", "pipeline": "UNIVERSAL_SETTLEMENT",
                    "engine": "UNIFIED_SETTLEMENT", "mode": mode}
        if (not isinstance(data, dict) or data.get("combination") != expected
                or data.get("revision") != policy_revision or data.get("scope") != "MEMBER_LEDGER_ONLY"
                or data.get("state") != "NODE_DESK_HANDOFF_REQUIRED"
                or data.get("nextTool") != "nodedesk.crossing_create"
                or data.get("submitted") is not False or data.get("settled") is not False):
            raise ValueError("NATIVE_ROUTE_MISMATCH")
        return {"reference": reference, "settlementMode": mode, "policyRevision": policy_revision,
                "correlationId": correlation, "state": "NODE_DESK_HANDOFF_REQUIRED",
                "scope": "MEMBER_LEDGER_ONLY", "submitted": False, "settled": False}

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
