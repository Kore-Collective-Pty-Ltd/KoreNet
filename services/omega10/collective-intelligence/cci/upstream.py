"""Read-only upstream client for fleet-cognition snapshots.

CCI reads agent profiles, insights, proposals, and votes from the KoreNet fleet
API (or an injected snapshot in tests). It NEVER writes upstream. When no
upstream is configured, `snapshot()` raises so the service fails closed rather
than fabricating a collective view.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from .config import Settings
from .models import AgentProfile, CollectiveSnapshot, Insight, Proposal, Vote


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
        return self._settings.fleet_api_base_url is not None

    def _headers(self, correlation_id: str) -> Dict[str, str]:
        headers = {
            "Accept": "application/json",
            "X-Correlation-Id": correlation_id,
        }
        token = self._bearer()
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def _bearer(self) -> Optional[str]:
        if self._settings.fleet_api_bearer:
            return self._settings.fleet_api_bearer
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

    async def snapshot(self, correlation_id: str) -> CollectiveSnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "No fleet cognition source configured (CCI_FLEET_API_BASE_URL "
                "unset); refusing to fabricate a collective view (fail-closed).",
                http_status=503,
            )
        base = self._settings.fleet_api_base_url.rstrip("/")
        url = f"{base}/api/v1/fleet/cognition/snapshot"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                resp = await client.get(url, headers=self._headers(correlation_id))
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPStatusError as exc:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Fleet cognition source returned {exc.response.status_code}.",
            ) from exc
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Fleet cognition source unreachable: {exc}",
            ) from exc
        return self.parse_snapshot(body)

    @staticmethod
    def parse_snapshot(body: Dict[str, Any]) -> CollectiveSnapshot:
        agents = [AgentProfile.model_validate(a) for a in body.get("agents", [])]
        insights = [Insight.model_validate(i) for i in body.get("insights", [])]
        proposals = [Proposal.model_validate(p) for p in body.get("proposals", [])]
        votes = [Vote.model_validate(v) for v in body.get("votes", [])]
        return CollectiveSnapshot(
            agents=agents,
            insights=insights,
            proposals=proposals,
            votes=votes,
        )
