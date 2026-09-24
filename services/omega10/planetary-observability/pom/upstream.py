"""Read-only upstream client for the fleet observability snapshot.

Fetches the planet-scale observability snapshot from the KoreNet Fleet API.
Fails closed (UPSTREAM_NOT_CONFIGURED, 503) when no base URL is configured so
POM never fabricates data. Auth uses the supplied static bearer if present,
otherwise a short-lived HS256 service JWT minted from the shared secret.
"""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from .config import Settings
from .models import ObservabilitySnapshot

_SNAPSHOT_PATH = "/api/v1/fleet/observability/snapshot"


class UpstreamError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class UpstreamClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return bool(self._settings.fleet_api_base_url)

    def _bearer(self) -> Optional[str]:
        if self._settings.fleet_api_bearer:
            return self._settings.fleet_api_bearer
        secret = self._settings.korenet_jwt_secret
        if not secret:
            return None
        try:
            import jwt  # PyJWT

            now = int(time.time())
            claims = {
                "iss": self._settings.korenet_jwt_issuer,
                "aud": self._settings.korenet_jwt_audience,
                "sub": self._settings.korenet_jwt_subject,
                "iat": now,
                "exp": now + 300,
            }
            return jwt.encode(claims, secret, algorithm="HS256")
        except Exception:  # pragma: no cover - best effort auth
            return None

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {
            "Accept": "application/json",
            "X-Correlation-Id": correlation_id,
        }
        bearer = self._bearer()
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        return headers

    async def snapshot(self, correlation_id: str) -> ObservabilitySnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "Fleet observability base URL is not configured; refusing to "
                "return fabricated data.",
                http_status=503,
            )
        base = self._settings.fleet_api_base_url.rstrip("/")
        url = f"{base}{_SNAPSHOT_PATH}"
        try:
            import httpx

            timeout = self._settings.upstream_timeout_seconds
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.get(
                    url, headers=self._headers(correlation_id)
                )
            if response.status_code >= 400:
                raise UpstreamError(
                    "UPSTREAM_HTTP_ERROR",
                    f"Fleet observability returned HTTP {response.status_code}.",
                    http_status=502,
                )
            return self.parse_snapshot(response.json())
        except UpstreamError:
            raise
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Fleet observability request failed: {exc}",
                http_status=502,
            ) from exc

    @staticmethod
    def parse_snapshot(body: Any) -> ObservabilitySnapshot:
        if not isinstance(body, dict):
            raise UpstreamError(
                "UPSTREAM_BAD_PAYLOAD",
                "Fleet observability payload was not a JSON object.",
                http_status=502,
            )
        try:
            return ObservabilitySnapshot.model_validate(body)
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_BAD_PAYLOAD",
                f"Fleet observability payload failed validation: {exc}",
                http_status=502,
            ) from exc
