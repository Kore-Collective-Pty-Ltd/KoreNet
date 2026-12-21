"""Egress client for FNB, used by the sovereign edge.

Presents the transport credential FNB requires (mutual-TLS client certificate,
or an allowlisted AP/ASN origin) and performs OAuth2 client-credentials auth,
then forwards the caller's request verbatim.

DOCTRINE — this client is a conduit, not a simulator. It never invents a
transfer id, a status, or a balance. Every failure raises FnbUpstreamError and
the caller surfaces it; a refusal is always distinguishable from a success.
"""

from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional, Tuple

import httpx

from config import FnbEdgeConfig
from fnb_transport import FnbTransportError, materialise_client_certificate


class FnbUpstreamError(RuntimeError):
    def __init__(self, message: str, *, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class FnbClient:
    """Fail-closed egress wrapper over the FNB API."""

    def __init__(
        self, config: FnbEdgeConfig, client: Optional[httpx.Client] = None
    ) -> None:
        self._config = config
        self._client = client
        self._token: Optional[str] = None
        self._token_expiry: float = 0.0

    def _http(self) -> httpx.Client:
        if self._client is None:
            cert = materialise_client_certificate(self._config)
            self._client = httpx.Client(timeout=self._config.timeout_s, cert=cert)
        return self._client

    # -- auth ---------------------------------------------------------------
    def _fetch_token(self) -> str:
        resp = self._http().post(
            self._config.auth_url,
            data={
                "grant_type": "client_credentials",
                "client_id": self._config.client_id,
                "client_secret": self._config.client_secret,
            },
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        if resp.status_code != 200:
            raise FnbUpstreamError(
                f"FNB token request failed: HTTP {resp.status_code}",
                status=resp.status_code,
            )
        body = resp.json()
        token = body.get("access_token")
        if not token:
            raise FnbUpstreamError("FNB token response missing access_token")
        self._token = token
        self._token_expiry = time.monotonic() + float(body.get("expires_in", 1800)) - 60
        return token

    def _token_value(self) -> str:
        if self._token and time.monotonic() < self._token_expiry:
            return self._token
        return self._fetch_token()

    # -- oauth passthrough ---------------------------------------------------
    def forward_token_request(
        self,
        body: bytes,
        *,
        content_type: Optional[str] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        """Forward an OAuth token request verbatim to FNB's auth endpoint.

        Callers that hold their own OAuth client credentials (e.g. KoreNet.API
        under UseSovereignStack) still egress through the edge, so the token
        exchange rides the same transport credential as proxied calls.
        """
        if not self._config.transport_configured:
            raise FnbTransportError(
                "FNB transport authentication is not provisioned (fail-closed)"
            )
        # Callers inside KoreNet attach a scope (e.g. "internal_transfer"),
        # which FNB's issued profile does not grant — every scope value is
        # refused. The edge's own token fetch omits scope and succeeds, so the
        # passthrough strips it: scope belongs to the bank's contract, not
        # the caller's.
        if body and content_type and "x-www-form-urlencoded" in content_type:
            try:
                from urllib.parse import parse_qsl, urlencode

                pairs = parse_qsl(body.decode("utf-8"), keep_blank_values=True)
                # FNB's issued profile grants no explicit scope — the edge's own
                # token fetch sends none and succeeds, so strip it for callers too.
                pairs = [(k, v) for k, v in pairs if k != "scope"]
                body = urlencode(pairs).encode("utf-8")
            except (UnicodeDecodeError, ValueError):
                pass  # forward the body verbatim — never block on a parse quirk
        headers = {"Accept": "application/json"}
        if content_type:
            headers["Content-Type"] = content_type

        try:
            resp = self._http().post(
                self._config.auth_url,
                content=body,
                headers=headers,
            )
        except httpx.HTTPError as exc:
            raise FnbUpstreamError(f"FNB token transport failure: {exc}") from exc

        passthrough = {
            key: value
            for key, value in resp.headers.items()
            if key.lower() in {"content-type", "x-request-id", "x-correlation-id"}
        }
        return resp.status_code, passthrough, resp.content

    # -- proxy --------------------------------------------------------------
    def forward(
        self,
        method: str,
        path: str,
        *,
        correlation_id: str,
        body: Optional[bytes] = None,
        content_type: Optional[str] = None,
    ) -> Tuple[int, Dict[str, str], bytes]:
        """Forward one request to FNB. Raises rather than inventing a result."""
        if not self._config.transport_configured:
            raise FnbTransportError(
                "FNB transport authentication is not provisioned (fail-closed)"
            )
        if not self._config.oauth_credentials_present:
            raise FnbUpstreamError("FNB OAuth credentials are not provisioned (fail-closed)")

        headers = {
            "Authorization": f"Bearer {self._token_value()}",
            "Accept": "application/json",
            "X-Correlation-Id": correlation_id,
        }
        if content_type:
            headers["Content-Type"] = content_type
        if self._config.ap_number:
            headers["X-KoreNet-AP-Number"] = self._config.ap_number

        try:
            resp = self._http().request(
                method,
                f"{self._config.api_base}/{path.lstrip('/')}",
                headers=headers,
                content=body,
            )
        except httpx.HTTPError as exc:
            raise FnbUpstreamError(f"FNB request transport failure: {exc}") from exc

        passthrough = {
            key: value
            for key, value in resp.headers.items()
            if key.lower() in {"content-type", "x-correlation-id", "x-request-id"}
        }
        return resp.status_code, passthrough, resp.content
