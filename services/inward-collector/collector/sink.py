"""Deliver a normalised statement to the Inward Confirmation Ingestor.

Signs the exact request bytes with the shared HMAC secret, the same contract the
ICI enforces on inbound webhooks, and reuses the existing ingest path so there is
one write surface, one parser and one audit trail.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from typing import Any, Dict, Optional

import httpx

from .config import Settings

INGEST_PATH = "/api/v1/inward/bank-api/statement"


class SinkError(RuntimeError):
    def __init__(self, message: str, *, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


def sign(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()


class IciSink:
    def __init__(
        self, settings: Settings, client: Optional[httpx.Client] = None
    ) -> None:
        self._s = settings
        self._client = client or httpx.Client(timeout=settings.ici_timeout_s)

    def deliver(
        self, statement: Dict[str, Any], *, correlation_id: str
    ) -> Dict[str, Any]:
        if not self._s.sink_configured:
            raise SinkError("ICI sink not configured (fail-closed)")
        body = json.dumps(statement, sort_keys=True, separators=(",", ":")).encode()
        resp = self._client.post(
            f"{self._s.ici_url}{INGEST_PATH}",
            content=body,
            headers={
                "Content-Type": "application/json",
                "X-Kore-Signature": sign(self._s.ici_webhook_secret or "", body),
                "X-Correlation-Id": correlation_id,
            },
        )
        if resp.status_code not in (200, 201):
            raise SinkError(
                f"ICI rejected the statement: HTTP {resp.status_code} {resp.text[:200]}",
                status=resp.status_code,
            )
        return resp.json()

    def close(self) -> None:
        self._client.close()
