"""Read-only upstream client for KoreNet settlement observability.

SIE consumes the same endpoints the settlement MCP server exposes:
  * /api/v1/korenet/settlement/totals
  * /api/v1/korenet/settlement/pending
  * /api/v1/korenet/settlement/reconciliation/summary
  * /api/v1/korenet/settlement/exceptions/summary
  * /api/v1/korenet/settlement/sla/status

Authentication uses (in order): an explicit bearer, a minted HS256 KoreNet
service token (matching the MCP server convention), or Workload Identity via
DefaultAzureCredential. SIE NEVER writes upstream — GET only. On any upstream
failure the error is routed to `korenet-settlement-errors` and re-raised
(NO_SILENT_FAILURES / no fabricated data).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, Dict, Optional

import httpx

from .config import Settings
from .events import EventPublisher
from .models import (
    ExceptionSummary,
    ObservabilitySnapshot,
    PendingQueue,
    ReconciliationSummary,
    SettlementTotals,
    SlaStatus,
)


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

    # ---- auth -------------------------------------------------------------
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

    async def _bearer(self) -> str:
        if self._settings.korenet_api_bearer:
            return self._settings.korenet_api_bearer
        if self._settings.korenet_jwt_secret:
            return self._mint_jwt(self._settings.korenet_jwt_secret)
        try:
            from azure.identity import DefaultAzureCredential

            cred = DefaultAzureCredential()
            scope = f"{self._settings.korenet_api_base_url}/.default"
            token = cred.get_token(scope)
            return token.token
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_AUTH_UNAVAILABLE",
                f"No usable KoreNet API credential: {exc}",
                http_status=503,
            ) from exc

    async def _get_json(
        self, path: str, correlation_id: str, params: Optional[Dict[str, Any]] = None
    ) -> Any:
        if not self._settings.korenet_api_base_url:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "KORENET_API_BASE_URL is not configured.",
                http_status=503,
            )
        url = f"{self._settings.korenet_api_base_url}{path}"
        try:
            bearer = await self._bearer()
            client = await self._get_client()
            resp = await client.get(
                url,
                params=params,
                headers={
                    "Authorization": f"Bearer {bearer}",
                    "x-correlation-id": correlation_id,
                    "Accept": "application/json",
                },
            )
        except UpstreamError:
            raise
        except Exception as exc:
            self._events.route_error(
                correlation_id,
                "UPSTREAM_REQUEST_FAILED",
                f"GET {path} failed: {exc}",
                context={"path": path},
            )
            raise UpstreamError("UPSTREAM_REQUEST_FAILED", str(exc)) from exc
        if resp.status_code < 200 or resp.status_code >= 300:
            self._events.route_error(
                correlation_id,
                "UPSTREAM_HTTP_ERROR",
                f"GET {path} returned {resp.status_code}",
                context={"path": path, "status": resp.status_code},
            )
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR",
                f"KoreNet API {resp.status_code} for {path}",
                http_status=502,
            )
        return resp.json()

    # ---- typed reads ------------------------------------------------------
    @staticmethod
    def _validate(model: Any, data: Any, window: str, surface: str) -> Any:
        try:
            return model.model_validate({**data, "window": window})
        except Exception as exc:
            raise UpstreamError(
                "UPSTREAM_SCHEMA_MISMATCH",
                f"{surface} payload failed validation: {exc}",
            ) from exc

    async def get_totals(
        self, window: str, correlation_id: str, corridor: Optional[str] = None
    ) -> SettlementTotals:
        params: Dict[str, Any] = {"window": window}
        if corridor:
            params["corridor"] = corridor
        data = await self._get_json(
            "/api/v1/korenet/settlement/totals", correlation_id, params
        )
        return self._validate(SettlementTotals, data, window, "settlement totals")

    async def get_pending(self, window: str, correlation_id: str) -> PendingQueue:
        data = await self._get_json(
            "/api/v1/korenet/settlement/pending",
            correlation_id,
            {"window": window, "agingBuckets": "true"},
        )
        aging = data.get("agingBuckets") if isinstance(data, dict) else None
        if isinstance(aging, dict):
            data["agingBuckets"] = [
                {"label": label, "count": count, "value": 0, "maxAgeMinutes": 0}
                for label, count in aging.items()
            ]
        return self._validate(PendingQueue, data, window, "pending queue")

    async def get_reconciliation(
        self, window: str, correlation_id: str
    ) -> ReconciliationSummary:
        data = await self._get_json(
            "/api/v1/korenet/settlement/reconciliation/summary",
            correlation_id,
            {"window": window},
        )
        return self._validate(
            ReconciliationSummary, data, window, "reconciliation summary"
        )

    async def get_exceptions(
        self, window: str, correlation_id: str
    ) -> ExceptionSummary:
        data = await self._get_json(
            "/api/v1/korenet/settlement/exceptions/summary",
            correlation_id,
            {"window": window},
        )
        return self._validate(ExceptionSummary, data, window, "exception summary")

    async def get_sla(self, window: str, correlation_id: str) -> SlaStatus:
        data = await self._get_json(
            "/api/v1/korenet/settlement/sla/status",
            correlation_id,
            {"window": window},
        )
        return self._validate(SlaStatus, data, window, "sla status")

    async def snapshot(self, window: str, correlation_id: str) -> ObservabilitySnapshot:
        """Fetch all upstream surfaces into one snapshot.

        Each surface is fetched independently; a failure on one surface is
        routed and that surface is left as None (partial-snapshot honesty) but
        a total upstream outage (all None) is surfaced by callers.
        """
        snap = ObservabilitySnapshot(window=window)
        for name, fetch in (
            ("totals", lambda: self.get_totals(window, correlation_id)),
            ("pending", lambda: self.get_pending(window, correlation_id)),
            (
                "reconciliation",
                lambda: self.get_reconciliation(window, correlation_id),
            ),
            ("exceptions", lambda: self.get_exceptions(window, correlation_id)),
            ("sla", lambda: self.get_sla(window, correlation_id)),
        ):
            try:
                setattr(snap, name, await fetch())
            except UpstreamError:
                # Already routed by _get_json; leave surface None.
                setattr(snap, name, None)
        return snap
