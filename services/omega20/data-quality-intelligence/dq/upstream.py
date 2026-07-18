"""Read-only upstream client for dataset-profile snapshots. Fail-closed."""

from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from .config import Settings
from .models import QualitySnapshot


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
        return self._settings.profiles_api_base_url is not None

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {"Accept": "application/json", "X-Correlation-Id": correlation_id}
        token = self._bearer()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _bearer(self) -> Optional[str]:
        if self._settings.profiles_api_bearer:
            return self._settings.profiles_api_bearer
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

    @staticmethod
    def parse_snapshot(body: Dict[str, Any]) -> QualitySnapshot:
        return QualitySnapshot.model_validate(body)

    async def snapshot(self, correlation_id: str) -> QualitySnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "No profiles API base URL configured; refusing to fabricate a "
                "snapshot (fail-closed).",
                http_status=503,
            )
        url = f"{self._settings.profiles_api_base_url.rstrip('/')}/profiles"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                resp = await client.get(url, headers=self._headers(correlation_id))
                resp.raise_for_status()
                return self.parse_snapshot(resp.json())
        except httpx.HTTPStatusError as exc:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Profiles API returned {exc.response.status_code}.",
            ) from exc
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE", f"Profiles API unreachable: {exc}"
            ) from exc
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_PARSE_ERROR", f"Failed to parse profiles snapshot: {exc}"
            ) from exc
