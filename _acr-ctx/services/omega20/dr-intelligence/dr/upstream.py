"""Upstream DR inventory client.

Read-only. Fetches a DR inventory snapshot from the configured upstream API and parses
it into a :class:`DrInventory`. All calls are GET only; the client mints a short-lived
HS256 service token when a static bearer is not supplied.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List

import httpx
import jwt

from .config import Settings
from .models import DrInventory, ProtectedResource

_INVENTORY_PATH = "/api/v1/dr-readiness/inventory"


class UpstreamError(Exception):
    """Raised when the upstream inventory API cannot be reached or parsed."""

    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class UpstreamClient:
    """Read-only client for the upstream DR inventory API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return bool(self._settings.inventory_api_base_url)

    def _bearer(self) -> str:
        if self._settings.inventory_api_bearer:
            return self._settings.inventory_api_bearer
        if self._settings.korenet_jwt_secret:
            now = int(time.time())
            payload = {
                "sub": self._settings.korenet_jwt_subject,
                "iss": self._settings.korenet_jwt_issuer,
                "aud": self._settings.korenet_jwt_audience,
                "iat": now,
                "exp": now + 300,
            }
            return jwt.encode(
                payload, self._settings.korenet_jwt_secret, algorithm="HS256"
            )
        return ""

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {
            "Accept": "application/json",
            "X-Correlation-Id": correlation_id,
        }
        bearer = self._bearer()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    def snapshot(self, correlation_id: str) -> DrInventory:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "The upstream DR inventory API base URL is not configured.",
                http_status=503,
            )
        url = self._settings.inventory_api_base_url.rstrip("/") + _INVENTORY_PATH
        try:
            response = httpx.get(
                url,
                headers=self._headers(correlation_id),
                timeout=self._settings.upstream_timeout_seconds,
            )
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"The upstream DR inventory API is unreachable: {exc}",
                http_status=502,
            ) from exc

        if response.status_code >= 400:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Upstream returned HTTP {response.status_code}.",
                http_status=502,
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                "Upstream returned a non-JSON payload.",
                http_status=502,
            ) from exc

        return self.parse_inventory(payload)

    @staticmethod
    def parse_inventory(payload: Any) -> DrInventory:
        if isinstance(payload, list):
            resources = [ProtectedResource.model_validate(item) for item in payload]
            return DrInventory(resources=resources)
        if isinstance(payload, dict):
            raw = payload.get("resources", payload.get("data", []))
            if not isinstance(raw, list):
                raise UpstreamError(
                    "UPSTREAM_HTTP_ERROR",
                    "Upstream inventory payload has no resource list.",
                    http_status=502,
                )
            resources = [ProtectedResource.model_validate(item) for item in raw]
            return DrInventory(
                captured_at=payload.get("capturedAt"),
                source=payload.get("source"),
                resources=resources,
            )
        raise UpstreamError(
            "UPSTREAM_HTTP_ERROR",
            "Upstream inventory payload is neither a list nor an object.",
            http_status=502,
        )
