"""Upstream observability-inventory client.

Fetches the observability estate from the configured inventory API. Authentication is
either a static bearer (``OBS_INVENTORY_API_BEARER``) or a freshly minted HS256
service token (using ``KORENET_JWT_SECRET``). Read-only: this client only performs
GET requests and never mutates upstream state.
"""

from __future__ import annotations

import time
from typing import Any, Dict

import httpx
import jwt

from .config import Settings
from .models import ObservabilityInventory

_INVENTORY_PATH = "/api/v1/obs-coverage/inventory"


class UpstreamError(Exception):
    """Raised when the upstream inventory API cannot be reached or errors."""

    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class UpstreamClient:
    """Read-only client for the observability inventory API."""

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
            claims = {
                "iss": self._settings.korenet_jwt_issuer,
                "aud": self._settings.korenet_jwt_audience,
                "sub": self._settings.korenet_jwt_subject,
                "iat": now,
                "exp": now + 300,
            }
            return jwt.encode(
                claims, self._settings.korenet_jwt_secret, algorithm="HS256"
            )
        return ""

    def _headers(self) -> Dict[str, str]:
        headers = {"Accept": "application/json"}
        bearer = self._bearer()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    async def snapshot(self, correlation_id: str) -> ObservabilityInventory:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "Inventory API base URL is not configured.",
                http_status=503,
            )
        url = self._settings.inventory_api_base_url.rstrip("/") + _INVENTORY_PATH
        headers = self._headers()
        headers["X-Correlation-Id"] = correlation_id
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                response = await client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Inventory API unreachable: {exc}",
                http_status=502,
            ) from exc
        if response.status_code >= 400:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Inventory API returned HTTP {response.status_code}.",
                http_status=502,
            )
        return self.parse_inventory(response.json())

    @staticmethod
    def parse_inventory(body: Any) -> ObservabilityInventory:
        if isinstance(body, list):
            return ObservabilityInventory(entities=body)
        if isinstance(body, dict):
            return ObservabilityInventory.model_validate(body)
        raise UpstreamError(
            "UPSTREAM_HTTP_ERROR",
            "Inventory API returned an unexpected payload shape.",
            http_status=502,
        )
