"""Read-only upstream client for secret/certificate inventory metadata.

Fetches only non-sensitive lifecycle metadata from the KoreNet inventory API.
Fail-closed: any transport, status, or shape error raises ``UpstreamError`` —
never a silent empty snapshot.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import httpx

from .config import Settings
from .models import SecretsSnapshot

SNAPSHOT_PATH = "/api/v1/secrets/snapshot"


class UpstreamError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class SecretsInventoryClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return self._settings.metrics_api_base_url is not None

    def _bearer(self) -> Optional[str]:
        if self._settings.metrics_api_bearer:
            return self._settings.metrics_api_bearer
        if self._settings.korenet_jwt_secret:
            try:
                import time

                import jwt

                now = int(time.time())
                return jwt.encode(
                    {
                        "iss": self._settings.korenet_jwt_issuer,
                        "aud": self._settings.korenet_jwt_audience,
                        "sub": self._settings.korenet_jwt_subject,
                        "iat": now,
                        "exp": now + 300,
                    },
                    self._settings.korenet_jwt_secret,
                    algorithm="HS256",
                )
            except Exception:
                return None
        return None

    def _headers(self) -> dict:
        headers = {"Accept": "application/json"}
        token = self._bearer()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def fetch_snapshot(self, correlation_id: str) -> SecretsSnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "SEC_METRICS_API_BASE_URL is not set; cannot fetch inventory "
                "snapshot (fail-closed).",
            )
        base = self._settings.metrics_api_base_url.rstrip("/")
        url = f"{base}{SNAPSHOT_PATH}"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                resp = await client.get(
                    url,
                    headers={
                        **self._headers(),
                        "X-Correlation-Id": correlation_id,
                    },
                )
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_TRANSPORT_ERROR", f"inventory API unreachable: {exc}"
            ) from exc

        if resp.status_code != 200:
            raise UpstreamError(
                "UPSTREAM_BAD_STATUS",
                f"inventory API returned HTTP {resp.status_code}",
            )
        try:
            payload = resp.json()
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_BAD_PAYLOAD", f"inventory API returned non-JSON: {exc}"
            ) from exc

        payload.pop("capturedAt", None)
        payload.pop("correlationId", None)
        payload.setdefault("generated_at", datetime.now(timezone.utc).isoformat())
        try:
            return SecretsSnapshot.model_validate(payload)
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_SCHEMA_MISMATCH",
                f"inventory snapshot failed validation: {exc}",
            ) from exc


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def optional_client(settings: Settings) -> Optional[SecretsInventoryClient]:
    client = SecretsInventoryClient(settings)
    return client if client.configured else None
