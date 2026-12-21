"""Upstream lineage-inventory client (fail-closed).

Pulls the current lineage inventory from the configured upstream API. When the
API is not configured, unreachable, or returns a malformed payload the client
raises a typed :class:`UpstreamError` rather than fabricating data. A
short-lived HS256 bearer is minted from ``KORENET_JWT_SECRET`` when no static
bearer is supplied.
"""

from __future__ import annotations

import time
from typing import Any, Optional

from .config import Settings
from .models import LineageInventory

try:  # pragma: no cover - import guard exercised only when deps are absent
    import httpx

    _HTTPX_AVAILABLE = True
except Exception:  # pragma: no cover
    httpx = None  # type: ignore[assignment]
    _HTTPX_AVAILABLE = False

try:  # pragma: no cover - import guard exercised only when PyJWT is absent
    import jwt as _pyjwt

    _JWT_AVAILABLE = True
except Exception:  # pragma: no cover
    _pyjwt = None  # type: ignore[assignment]
    _JWT_AVAILABLE = False

_INVENTORY_PATH = "/api/v1/lineage/inventory"
_TOKEN_TTL_SECONDS = 300


class UpstreamError(Exception):
    """Raised on any upstream failure. Carries an HTTP status for the caller."""

    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class UpstreamClient:
    """Read-only client for the upstream lineage inventory API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return bool(self._settings.inventory_api_base_url)

    def _bearer(self) -> Optional[str]:
        if self._settings.inventory_api_bearer:
            return self._settings.inventory_api_bearer
        if not self._settings.korenet_jwt_secret or not _JWT_AVAILABLE:
            return None
        now = int(time.time())
        claims = {
            "iss": self._settings.korenet_jwt_issuer,
            "aud": self._settings.korenet_jwt_audience,
            "sub": self._settings.korenet_jwt_subject,
            "iat": now,
            "exp": now + _TOKEN_TTL_SECONDS,
        }
        return _pyjwt.encode(
            claims, self._settings.korenet_jwt_secret, algorithm="HS256"
        )

    def _headers(self) -> dict:
        headers = {"Accept": "application/json"}
        bearer = self._bearer()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    def snapshot(self, correlation_id: str) -> LineageInventory:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "Upstream lineage inventory API is not configured.",
                http_status=503,
            )
        if not _HTTPX_AVAILABLE:  # pragma: no cover - depends on runtime deps
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "HTTP client is not available.",
                http_status=503,
            )

        url = self._settings.inventory_api_base_url.rstrip("/") + _INVENTORY_PATH
        headers = self._headers()
        headers["X-Correlation-Id"] = correlation_id
        try:  # pragma: no cover - requires a live upstream
            response = httpx.get(
                url,
                headers=headers,
                timeout=self._settings.upstream_timeout_seconds,
            )
        except Exception as exc:  # pragma: no cover
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Upstream lineage inventory API unreachable: {exc}",
                http_status=502,
            ) from exc

        if response.status_code >= 400:  # pragma: no cover - requires upstream
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Upstream returned HTTP {response.status_code}.",
                http_status=502,
            )

        try:  # pragma: no cover - requires a live upstream
            payload = response.json()
        except Exception as exc:  # pragma: no cover
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Upstream returned an unparseable body: {exc}",
                http_status=502,
            ) from exc

        return self.parse_inventory(payload)

    @staticmethod
    def parse_inventory(payload: Any) -> LineageInventory:
        try:
            if isinstance(payload, list):
                return LineageInventory.model_validate({"assets": payload})
            if isinstance(payload, dict):
                return LineageInventory.model_validate(payload)
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Upstream inventory payload is invalid: {exc}",
                http_status=502,
            ) from exc
        raise UpstreamError(
            "UPSTREAM_HTTP_ERROR",
            "Upstream inventory payload must be a list or object.",
            http_status=502,
        )
