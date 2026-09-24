"""FastAPI app that imitates the CitiConnect API surface.

NOT FOR PRODUCTION. See README.md.

Endpoints supported (matched against citibank_connector.py:
``_http_post_form`` on ``CITIBANK_AUTH_URL`` and ``_http_post`` /
``_http_get`` on ``CITIBANK_API_BASE_URL``):

- ``POST /oauth2/token`` — OAuth2 client-credentials grant.
- ``POST /api/v2/payments/pacs008/initiate`` — Returns a synthetic
  ``payment_id`` / ``reference`` / ``confirmation_number``.
- ``GET  /api/v2/payments/{payment_id}/status`` — Returns a status that
  walks through ``ACSP`` → ``SETTLED`` based on the number of polls the
  caller has made for that ``payment_id``.

This is intentionally thin. It does not validate the pacs.008 envelope
shape, does not enforce settlement semantics, does not screen for
sanctions, does not reconcile, and does not persist anything beyond the
process lifetime.
"""

from __future__ import annotations

import secrets
import threading
import uuid
from typing import Any, Dict

from fastapi import FastAPI, Form, Header, HTTPException, Request
from fastapi.responses import JSONResponse

_MOCK_BANNER = "mock-citiconnect-NOT-FOR-PRODUCTION"


class _MockState:
    """In-memory state for one mock-server instance."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._issued_tokens: Dict[str, Dict[str, Any]] = {}
        self._payments: Dict[str, Dict[str, Any]] = {}
        self._status_poll_counts: Dict[str, int] = {}

    def issue_token(self, client_id: str) -> Dict[str, Any]:
        token = "mock-citi-" + secrets.token_urlsafe(24)
        record = {
            "access_token": token,
            "token_type": "Bearer",
            "expires_in": 3600,
            "scope": "payments:write payments:read",
            "client_id": client_id,
            "mock": True,
        }
        with self._lock:
            self._issued_tokens[token] = record
        return record

    def token_is_known(self, token: str) -> bool:
        with self._lock:
            return token in self._issued_tokens

    def record_payment(self, body: Dict[str, Any]) -> Dict[str, Any]:
        payment_id = "MOCK-CITI-" + uuid.uuid4().hex[:12].upper()
        reference = "MOCK-CITI-REF-" + uuid.uuid4().hex[:12].upper()
        confirmation_number = "MOCK-CITI-CNF-" + uuid.uuid4().hex[:12].upper()
        with self._lock:
            self._payments[payment_id] = {
                "payment_id": payment_id,
                "reference": reference,
                "confirmation_number": confirmation_number,
                "status": "ACSP",
                "request_body": body,
                "kore_id": _extract_kore_id(body),
                "uetr": _extract_uetr(body),
            }
        return {
            "payment_id": payment_id,
            "reference": reference,
            "confirmation_number": confirmation_number,
            "status": "ACSP",
            "mock_banner": _MOCK_BANNER,
        }

    def get_status(self, payment_id: str) -> Dict[str, Any] | None:
        with self._lock:
            record = self._payments.get(payment_id)
            if record is None:
                return None
            count = self._status_poll_counts.get(payment_id, 0) + 1
            self._status_poll_counts[payment_id] = count
            # 1st poll: still ACSP. 2nd poll onward: SETTLED.
            status = "ACSP" if count < 2 else "SETTLED"
            record["status"] = status
            return {
                "payment_id": payment_id,
                "status": status,
                "kore_id": record["kore_id"],
                "uetr": record["uetr"],
                "reference": record["reference"],
                "settlement_reference": record["reference"],
                "mock_banner": _MOCK_BANNER,
            }


def _extract_kore_id(body: Dict[str, Any]) -> str:
    try:
        return body["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtId"]["EndToEndId"]
    except (KeyError, TypeError):
        return ""


def _extract_uetr(body: Dict[str, Any]) -> str:
    try:
        return body["FIToFICstmrCdtTrf"]["CdtTrfTxInf"]["PmtId"]["UETR"]
    except (KeyError, TypeError):
        return ""


def create_app() -> FastAPI:
    """Build a fresh FastAPI mock with its own isolated state."""

    state = _MockState()
    app = FastAPI(
        title="Mock CitiConnect (NOT FOR PRODUCTION)",
        description=(
            "Local test fixture only. Imitates the CitiConnect API "
            "surface so KoreNet's CitibankConnector can be exercised "
            "end-to-end without touching real Citi. See "
            "tests/mocks/citiconnect/README.md."
        ),
    )
    app.state.mock = state  # type: ignore[attr-defined]

    @app.get("/healthz")
    def healthz() -> Dict[str, str]:
        return {"status": "ok", "mock_banner": _MOCK_BANNER}

    @app.post("/oauth2/token")
    def token(
        grant_type: str = Form(...),
        client_id: str = Form(...),
        client_secret: str = Form(...),
        scope: str = Form(""),
        x_api_key: str | None = Header(default=None, alias="x-api-key"),
    ) -> JSONResponse:
        if grant_type != "client_credentials":
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "unsupported_grant_type",
                    "error_description": (
                        f"mock-citiconnect only supports "
                        f"client_credentials, got {grant_type!r}"
                    ),
                },
            )
        if not client_id or not client_secret:
            raise HTTPException(
                status_code=401,
                detail={
                    "error": "invalid_client",
                    "error_description": (
                        "mock-citiconnect requires client_id and client_secret"
                    ),
                },
            )
        if not x_api_key:
            raise HTTPException(
                status_code=401,
                detail={
                    "error": "missing_api_key",
                    "error_description": (
                        "mock-citiconnect requires the x-api-key header on "
                        "the OAuth2 token call to mirror real CitiConnect"
                    ),
                },
            )
        return JSONResponse(state.issue_token(client_id))

    @app.post("/api/v2/payments/pacs008/initiate")
    async def initiate_pacs008(
        request: Request,
        authorization: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None, alias="x-api-key"),
        x_pacs_message_type: str | None = Header(
            default=None, alias="X-PACS-Message-Type"
        ),
    ) -> JSONResponse:
        body = await request.json()
        _require_bearer(state, authorization)
        if not x_api_key:
            raise HTTPException(
                status_code=401,
                detail={"error": "missing_api_key"},
            )
        if x_pacs_message_type and x_pacs_message_type != "pacs.008.001.08":
            raise HTTPException(
                status_code=400,
                detail={
                    "error": "unsupported_message_type",
                    "got": x_pacs_message_type,
                },
            )
        return JSONResponse(state.record_payment(body))

    @app.get("/api/v2/payments/{payment_id}/status")
    def get_status(
        payment_id: str,
        authorization: str | None = Header(default=None),
        x_api_key: str | None = Header(default=None, alias="x-api-key"),
    ) -> JSONResponse:
        _require_bearer(state, authorization)
        if not x_api_key:
            raise HTTPException(
                status_code=401,
                detail={"error": "missing_api_key"},
            )
        record = state.get_status(payment_id)
        if record is None:
            raise HTTPException(
                status_code=404,
                detail={
                    "error": "payment_not_found",
                    "payment_id": payment_id,
                },
            )
        return JSONResponse(record)

    return app


def _require_bearer(state: _MockState, header: str | None) -> None:
    if not header or not header.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail={"error": "missing_bearer_token"},
        )
    token = header.removeprefix("Bearer ").strip()
    if not state.token_is_known(token):
        raise HTTPException(
            status_code=401,
            detail={"error": "invalid_bearer_token"},
        )
