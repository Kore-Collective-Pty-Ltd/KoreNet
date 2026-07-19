"""Read-only upstream client for regulatory-reporting snapshots. Fail-closed.

Fetches an obligation/filing snapshot from a configured metrics source. If no
source is configured, the client REFUSES to fabricate a reporting view
(fail-closed) rather than returning an empty/synthetic snapshot.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from .config import Settings
from .models import Obligation, ReportingSnapshot


class SubmissionsError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class SubmissionsClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return self._settings.metrics_api_base_url is not None

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {"Accept": "application/json", "X-Correlation-Id": correlation_id}
        token = self._bearer()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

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

    async def snapshot(self, correlation_id: str) -> ReportingSnapshot:
        if not self.configured:
            raise SubmissionsError(
                "UPSTREAM_NOT_CONFIGURED",
                "No reporting source configured (REG_METRICS_API_BASE_URL unset); "
                "refusing to fabricate a regulatory-reporting view (fail-closed).",
                http_status=503,
            )
        base = self._settings.metrics_api_base_url.rstrip("/")
        url = f"{base}/api/v1/reg/snapshot"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                resp = await client.get(url, headers=self._headers(correlation_id))
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPStatusError as exc:
            raise SubmissionsError(
                "UPSTREAM_HTTP_ERROR",
                f"Reporting source returned {exc.response.status_code}.",
            ) from exc
        except Exception as exc:
            raise SubmissionsError(
                "UPSTREAM_UNREACHABLE", f"Reporting source unreachable: {exc}"
            ) from exc
        return self.parse_snapshot(body)

    @staticmethod
    def parse_snapshot(body: Dict[str, Any]) -> ReportingSnapshot:
        return ReportingSnapshot(
            obligations=[
                Obligation.model_validate(o) for o in body.get("obligations", [])
            ]
        )
