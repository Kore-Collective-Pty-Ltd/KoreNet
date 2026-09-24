"""Read-only upstream client for platform health signals.

SHI reads a `PlatformSnapshot` from the KoreNet control-plane / platform health
API. Authentication uses an explicit bearer, a minted HS256 KoreNet service
token, or Workload Identity. SHI NEVER writes upstream. On failure the error is
routed to `korenet-infrastructure-errors` and re-raised (no fabricated data).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Optional

import httpx

from .config import Settings
from .events import EventPublisher
from .models import PlatformSnapshot


class UpstreamError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class UpstreamClient:
    def __init__(self, settings: Settings, events: EventPublisher) -> None:
        self._settings = settings
        self._events = events
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _mint_jwt(self, secret: str) -> str:
        now = int(time.time())
        header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        payload = _b64url(
            json.dumps(
                {
                    "sub": self._settings.korenet_jwt_subject,
                    "iss": self._settings.korenet_jwt_issuer,
                    "aud": self._settings.korenet_jwt_audience,
                    "role": "observer",
                    "iat": now,
                    "nbf": now,
                    "exp": now + 300,
                }
            ).encode()
        )
        signing_input = f"{header}.{payload}".encode()
        signature = _b64url(
            hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        )
        return f"{header}.{payload}.{signature}"

    async def _bearer(self) -> Optional[str]:
        if self._settings.health_api_bearer:
            return self._settings.health_api_bearer
        if self._settings.korenet_jwt_secret:
            return self._mint_jwt(self._settings.korenet_jwt_secret)
        try:
            from azure.identity import DefaultAzureCredential

            cred = DefaultAzureCredential()
            scope = f"{self._settings.health_api_base_url}/.default"
            return cred.get_token(scope).token
        except Exception:
            return None

    async def snapshot(self, correlation_id: str) -> PlatformSnapshot:
        if not self._settings.health_api_base_url:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "SHI_HEALTH_API_BASE_URL is not configured.",
                http_status=503,
            )
        url = f"{self._settings.health_api_base_url}/api/v1/platform/health/snapshot"
        try:
            bearer = await self._bearer()
            headers = {"x-correlation-id": correlation_id, "Accept": "application/json"}
            if bearer:
                headers["Authorization"] = f"Bearer {bearer}"
            client = await self._get_client()
            resp = await client.get(url, headers=headers)
        except Exception as exc:
            self._events.route_error(
                correlation_id,
                "UPSTREAM_REQUEST_FAILED",
                f"GET platform health snapshot failed: {exc}",
            )
            raise UpstreamError("UPSTREAM_REQUEST_FAILED", str(exc)) from exc
        if resp.status_code < 200 or resp.status_code >= 300:
            self._events.route_error(
                correlation_id,
                "UPSTREAM_HTTP_ERROR",
                f"platform health snapshot returned {resp.status_code}",
                context={"status": resp.status_code},
            )
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"platform health API {resp.status_code}",
                http_status=502,
            )
        return PlatformSnapshot.model_validate(resp.json())
