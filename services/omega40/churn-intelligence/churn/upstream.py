"""Read-only upstream client for the live churn/retention snapshot.

Fail-closed: when the upstream source is not configured, the service refuses to
fabricate a churn view (HTTP 503) rather than returning hollow numbers.
"""

from __future__ import annotations

import time
from typing import Any, Dict

import httpx
import jwt

from .config import Settings
from .models import ChurnSnapshot, Cohort, Customer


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
        return self._settings.metrics_api_base_url is not None

    def _bearer(self) -> str:
        if self._settings.metrics_api_bearer:
            return self._settings.metrics_api_bearer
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
        token = self._bearer()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    async def snapshot(self) -> ChurnSnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "Upstream churn/retention source is not configured",
                http_status=503,
            )
        url = f"{self._settings.metrics_api_base_url}/api/v1/churn/snapshot"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                response = await client.get(url, headers=self._headers())
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Upstream request failed: {exc}",
                http_status=502,
            ) from exc
        if response.status_code >= 400:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Upstream returned HTTP {response.status_code}",
                http_status=502,
            )
        return self.parse_snapshot(response.json())

    @staticmethod
    def parse_snapshot(payload: Dict[str, Any]) -> ChurnSnapshot:
        customers = [Customer.model_validate(c) for c in payload.get("customers", [])]
        cohorts = [Cohort.model_validate(c) for c in payload.get("cohorts", [])]
        return ChurnSnapshot(
            customers=customers,
            cohorts=cohorts,
            capturedAt=payload.get("capturedAt"),
        )
