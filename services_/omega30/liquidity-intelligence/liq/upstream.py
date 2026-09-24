"""Read-only upstream client for liquidity-position metadata.

Fetches only non-sensitive liquidity-position metadata from the KoreNet treasury
API. Fail-closed: any transport, status, or shape error raises ``UpstreamError``
— never a silent empty snapshot.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

import httpx

from .config import Settings
from .models import LiquiditySnapshot

SNAPSHOT_PATH = "/api/v1/liquidity/snapshot"


class UpstreamError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


class LiquidityClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def configured(self) -> bool:
        return self._settings.metrics_api_base_url is not None

    def _headers(self) -> dict:
        headers = {"Accept": "application/json"}
        if self._settings.metrics_api_bearer:
            headers["Authorization"] = f"Bearer {self._settings.metrics_api_bearer}"
        return headers

    async def fetch_snapshot(self, correlation_id: str) -> LiquiditySnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "LIQ_METRICS_API_BASE_URL is not set; cannot fetch liquidity "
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
                    headers={**self._headers(), "X-Correlation-Id": correlation_id},
                )
        except httpx.HTTPError as exc:
            raise UpstreamError(
                "UPSTREAM_TRANSPORT_ERROR", f"treasury API unreachable: {exc}"
            ) from exc

        if resp.status_code != 200:
            raise UpstreamError(
                "UPSTREAM_BAD_STATUS", f"treasury API returned HTTP {resp.status_code}"
            )
        try:
            payload = resp.json()
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_BAD_PAYLOAD", f"treasury API returned non-JSON: {exc}"
            ) from exc

        payload.setdefault("capturedAt", datetime.now(timezone.utc).isoformat())
        try:
            return LiquiditySnapshot.model_validate(payload)
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_SCHEMA_MISMATCH",
                f"liquidity snapshot failed validation: {exc}",
            ) from exc


def optional_client(settings: Settings) -> Optional[LiquidityClient]:
    client = LiquidityClient(settings)
    return client if client.configured else None
