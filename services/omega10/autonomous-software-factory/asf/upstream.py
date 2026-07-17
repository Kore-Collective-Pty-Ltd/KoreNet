"""Read-only upstream client for delivery-pipeline snapshots.

ASF reads CI workflow runs, pull requests, test results, and deployments from
the KoreNet delivery API (which fronts GitHub). It NEVER writes upstream (no
merges, deploys, or workflow dispatches). When no upstream is configured,
`snapshot()` raises so the service fails closed rather than fabricating data.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from .config import Settings
from .models import (
    DeliverySnapshot,
    Deployment,
    PullRequest,
    TestResult,
    WorkflowRun,
)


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
        return self._settings.delivery_api_base_url is not None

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
        if self._settings.delivery_api_bearer:
            return self._settings.delivery_api_bearer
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

    async def snapshot(
        self, correlation_id: str, window_days: float = 7.0
    ) -> DeliverySnapshot:
        if not self.configured:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "No delivery source configured (ASF_DELIVERY_API_BASE_URL unset); "
                "refusing to fabricate a delivery view (fail-closed).",
                http_status=503,
            )
        base = self._settings.delivery_api_base_url.rstrip("/")
        url = f"{base}/api/v1/delivery/snapshot"
        try:
            async with httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            ) as client:
                resp = await client.get(
                    url,
                    headers=self._headers(correlation_id),
                    params={"windowDays": window_days},
                )
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPStatusError as exc:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"Delivery source returned {exc.response.status_code}.",
            ) from exc
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_UNREACHABLE",
                f"Delivery source unreachable: {exc}",
            ) from exc
        return self.parse_snapshot(body, window_days)

    @staticmethod
    def parse_snapshot(
        body: Dict[str, Any], window_days: float = 7.0
    ) -> DeliverySnapshot:
        runs = [WorkflowRun.model_validate(r) for r in body.get("workflowRuns", [])]
        prs = [PullRequest.model_validate(p) for p in body.get("pullRequests", [])]
        tests = [TestResult.model_validate(t) for t in body.get("testResults", [])]
        deploys = [Deployment.model_validate(d) for d in body.get("deployments", [])]
        return DeliverySnapshot(
            workflowRuns=runs,
            pullRequests=prs,
            testResults=tests,
            deployments=deploys,
            windowDays=body.get("windowDays", window_days),
        )
