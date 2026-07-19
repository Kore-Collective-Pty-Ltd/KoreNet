"""Upstream client that fetches a watchlist batch to screen (fail-closed)."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

import httpx
import jwt

from .config import Settings
from .models import WatchlistBatch


class UpstreamError(Exception):
    """Raised when the upstream watchlist source cannot be reached/parsed."""

    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


class UpstreamClient:
    """Fetches a watchlist batch from the configured upstream API."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return bool(self._settings.watchlist_api_base_url)

    def _bearer(self) -> Optional[str]:
        if self._settings.watchlist_api_bearer:
            return self._settings.watchlist_api_bearer
        if self._settings.korenet_jwt_secret:
            now = int(time.time())
            token = jwt.encode(
                {
                    "sub": self._settings.korenet_jwt_subject,
                    "iss": self._settings.korenet_jwt_issuer,
                    "aud": self._settings.korenet_jwt_audience,
                    "role": "observer",
                    "iat": now,
                    "exp": now + 300,
                },
                self._settings.korenet_jwt_secret,
                algorithm="HS256",
            )
            return token if isinstance(token, str) else token.decode("utf-8")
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

    async def batch(self, correlation_id: str) -> WatchlistBatch:
        """Fetch and parse the upstream watchlist batch."""

        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "Watchlist upstream base URL is not configured.",
                http_status=503,
            )
        url = f"{self._settings.watchlist_api_base_url.rstrip('/')}/api/v1/sanc/watchlist-batch"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                response = await client.get(
                    url, headers=self._headers(correlation_id)
                )
                response.raise_for_status()
                payload = response.json()
        except httpx.HTTPStatusError as exc:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Watchlist upstream returned {exc.response.status_code}.",
            ) from exc
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Watchlist upstream request failed: {exc}",
            ) from exc
        return self.parse_batch(payload)

    @staticmethod
    def parse_batch(payload: Any) -> WatchlistBatch:
        """Parse an upstream payload into a WatchlistBatch (fail-closed)."""

        if not isinstance(payload, dict):
            raise UpstreamError(
                "UPSTREAM_MALFORMED",
                "Watchlist upstream payload is not a JSON object.",
            )
        try:
            return WatchlistBatch.model_validate(payload)
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_MALFORMED",
                f"Watchlist upstream payload failed validation: {exc}",
            ) from exc
