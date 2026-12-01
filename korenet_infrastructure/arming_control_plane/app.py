"""KoreNet Arming Control Plane FastAPI application.

Implements the arming surface required by
:class:`korenet_infrastructure.arming.sentinel_gbcc_arming_orchestrator.SentinelGbccArmingOrchestrator`.

Endpoints
---------
* ``PUT  /sentinel/arm``      Arm Sentinel.  Body must contain ``mode`` +
                              ``tier_policy`` + ``global_policies``.
* ``GET  /sentinel/state``    Returns ``{"state": "ARMED", "mode": "...", ...}``.
* ``PUT  /gbcc/arm``          Arm GBCC.  Body must contain ``mode`` +
                              ``bank_policies`` + ``global_rules``.
* ``GET  /gbcc/state``        Returns ``{"state": "ARMED", ...}``.
* ``PUT  /emergency-payroll/arm``      Bind Emergency Payroll arming intent.
* ``PUT  /emergency-payroll/revoke``   Revoke Emergency Payroll arming.
* ``GET  /emergency-payroll/state``    Observe READINESS / ARMED - NON-EXECUTING.
* ``GET  /emergency-payroll/runbooks`` Observe disabled runbook registrations.
* ``GET  /governance/state``  Composite ``{"sentinel": ..., "gbcc": ...,
                              "kors": ..., "global_autonomy_state": ...}``.
* ``GET  /healthz``           Liveness probe (no auth).
* ``GET  /readyz``            Readiness probe (no auth).

Auth
----
Every functional endpoint requires:
* ``Authorization: Bearer <ARMING_BEARER_TOKEN>``
* ``X-LICK-Signature``: HMAC-SHA256 hex digest of the canonical request body
  (empty body for GETs).
* ``X-LICK-Signature-Algo: HMAC-SHA256``
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from typing import Any, Mapping, Optional

from fastapi import FastAPI, Header, HTTPException, Request, status
from fastapi.responses import JSONResponse

from .state_store import ArmingStateStore, build_sql_connstr_from_env, resolve_lick_hmac_key

logger = logging.getLogger("korenet.arming_control_plane")


def _canonical_bytes(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _verify_signature(hmac_key: bytes, body: bytes, header_sig: Optional[str]) -> None:
    if not header_sig:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing X-LICK-Signature header",
        )
    expected = hmac.new(hmac_key, body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, header_sig.strip()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid X-LICK-Signature",
        )


def _verify_bearer(token_expected: str, header_authz: Optional[str]) -> str:
    if not header_authz or not header_authz.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="missing/invalid Authorization header",
        )
    actual = header_authz.split(" ", 1)[1].strip()
    if not hmac.compare_digest(actual, token_expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="invalid bearer token",
        )
    return actual


def _validate_arm_payload(component: str, body: Mapping[str, Any]) -> str:
    if not isinstance(body, dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="request body must be a JSON object",
        )
    mode = body.get("mode")
    if not isinstance(mode, str) or not mode.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="mode is required and must be a non-empty string",
        )
    if component == "sentinel":
        if not isinstance(body.get("tier_policy"), list) or not body["tier_policy"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="sentinel arm requires non-empty tier_policy list",
            )
        if not isinstance(body.get("global_policies"), dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="sentinel arm requires global_policies object",
            )
    if component == "gbcc":
        if not isinstance(body.get("bank_policies"), list) or not body["bank_policies"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="gbcc arm requires non-empty bank_policies list",
            )
        if not isinstance(body.get("global_rules"), dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="gbcc arm requires global_rules object",
            )
    return mode


def create_app(
    *,
    bearer_token: Optional[str] = None,
    hmac_key: Optional[bytes] = None,
    state_store: Optional[ArmingStateStore] = None,
) -> FastAPI:
    """Build the FastAPI app.

    Construction parameters override the environment.  Defaults pull from
    ``ARMING_BEARER_TOKEN``, ``LICK_HMAC_KEY`` and the
    ``ARMING_SQL_CONNECTION_STRING`` / ``ARMING_SQL_*`` family (with the
    canonical KoreNet SQL env keys as fallback).
    """

    if bearer_token is None:
        bearer_token = (os.environ.get("ARMING_BEARER_TOKEN") or "").strip()
    if not bearer_token:
        raise RuntimeError("ARMING_BEARER_TOKEN is required (fail-closed)")

    if hmac_key is None:
        hmac_key = resolve_lick_hmac_key(os.environ.get("LICK_HMAC_KEY", ""))

    if state_store is None:
        dsn = build_sql_connstr_from_env()
        state_store = ArmingStateStore(dsn=dsn, hmac_key=hmac_key)

    app = FastAPI(title="KoreNet Arming Control Plane", version="7.7.7")

    # ---- middlewares -------------------------------------------------

    @app.middleware("http")
    async def _ensure_no_silent_failures(request: Request, call_next):
        # Defense-in-depth only.  In modern Starlette (>=0.20), exceptions
        # raised inside route handlers are converted to responses by the
        # ExceptionMiddleware *before* they reach ``call_next`` here, so
        # this block rarely fires for route-level errors — FastAPI's own
        # handlers own that path.  It still catches exceptions raised by
        # other middlewares or by Starlette internals, which is the only
        # class of failure it's meant to net.
        try:
            response = await call_next(request)
            return response
        except HTTPException:
            raise
        except Exception as exc:  # noqa: BLE001 — fail closed but log.
            logger.exception(
                "unhandled error on %s %s", request.method, request.url.path
            )
            return JSONResponse(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                content={"error": f"internal error: {type(exc).__name__}: {exc}"},
            )

    # ---- helpers -----------------------------------------------------

    async def _read_body_and_verify(
        request: Request,
        authorization: Optional[str],
        x_lick_signature: Optional[str],
    ) -> bytes:
        raw_body = await request.body()
        _verify_bearer(bearer_token, authorization)
        # PUTs sign the canonical bytes of the JSON body; GETs sign empty bytes.
        body_for_sig = raw_body if request.method != "GET" else b""
        # Re-canonicalise PUT body so that signature is whitespace-insensitive.
        if request.method != "GET" and raw_body:
            try:
                body_for_sig = _canonical_bytes(json.loads(raw_body))
            except json.JSONDecodeError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"invalid JSON body: {exc}",
                ) from exc
        _verify_signature(hmac_key, body_for_sig, x_lick_signature)
        return raw_body

    def _actor(
        authorization: Optional[str],
        x_korenet_actor: Optional[str] = None,
    ) -> Optional[str]:
        _ = x_korenet_actor
        return authorization.split(" ", 1)[1].strip() if authorization else None

    # ---- health ------------------------------------------------------

    @app.get("/healthz")
    async def healthz() -> Mapping[str, Any]:
        return {"status": "ok"}

    @app.get("/readyz")
    async def readyz() -> Mapping[str, Any]:
        try:
            state_store.all_states()
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=f"state store unavailable: {exc}",
            ) from exc
        return {"status": "ready"}

    # ---- sentinel ----------------------------------------------------

    @app.put("/sentinel/arm")
    async def sentinel_arm(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        raw = await _read_body_and_verify(request, authorization, x_lick_signature)
        body = json.loads(raw) if raw else {}
        mode = _validate_arm_payload("sentinel", body)
        result = state_store.arm_component(
            "sentinel",
            mode=mode,
            payload=body,
            request_signature=(x_lick_signature or "").strip(),
            actor=authorization.split(" ", 1)[1].strip() if authorization else None,
        )
        return result

    @app.get("/sentinel/state")
    async def sentinel_state(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        await _read_body_and_verify(request, authorization, x_lick_signature)
        return state_store.get_state("sentinel")

    # ---- gbcc --------------------------------------------------------

    @app.put("/gbcc/arm")
    async def gbcc_arm(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        raw = await _read_body_and_verify(request, authorization, x_lick_signature)
        body = json.loads(raw) if raw else {}
        mode = _validate_arm_payload("gbcc", body)
        result = state_store.arm_component(
            "gbcc",
            mode=mode,
            payload=body,
            request_signature=(x_lick_signature or "").strip(),
            actor=authorization.split(" ", 1)[1].strip() if authorization else None,
        )
        return result

    @app.get("/gbcc/state")
    async def gbcc_state(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        await _read_body_and_verify(request, authorization, x_lick_signature)
        return state_store.get_state("gbcc")

    # ---- Emergency Payroll KORS.GoLive arming -----------------------

    @app.get("/emergency-payroll/state")
    async def emergency_payroll_state(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        await _read_body_and_verify(request, authorization, x_lick_signature)
        return state_store.get_state("emergency_payroll")

    @app.get("/emergency-payroll/runbooks")
    async def emergency_payroll_runbooks(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        await _read_body_and_verify(request, authorization, x_lick_signature)
        return state_store.emergency_payroll_runbooks()

    @app.put("/emergency-payroll/arm")
    async def emergency_payroll_arm(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
        x_korenet_actor: Optional[str] = Header(None),
    ) -> JSONResponse:
        raw = await _read_body_and_verify(request, authorization, x_lick_signature)
        body = json.loads(raw) if raw else {}
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="request body must be a JSON object",
            )
        result = state_store.arm_emergency_payroll(
            payload=body,
            request_signature=(x_lick_signature or "").strip(),
            actor=_actor(authorization, x_korenet_actor),
        )
        return JSONResponse(
            status_code=(
                status.HTTP_200_OK if result["accepted"] else status.HTTP_409_CONFLICT
            ),
            content=result,
        )

    @app.put("/emergency-payroll/revoke")
    async def emergency_payroll_revoke(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
        x_korenet_actor: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        raw = await _read_body_and_verify(request, authorization, x_lick_signature)
        body = json.loads(raw) if raw else {}
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="request body must be a JSON object",
            )
        try:
            return state_store.revoke_emergency_payroll(
                payload=body,
                request_signature=(x_lick_signature or "").strip(),
                actor=_actor(authorization, x_korenet_actor),
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

    # ---- governance --------------------------------------------------

    @app.get("/governance/state")
    async def governance_state(
        request: Request,
        authorization: Optional[str] = Header(None),
        x_lick_signature: Optional[str] = Header(None),
    ) -> Mapping[str, Any]:
        await _read_body_and_verify(request, authorization, x_lick_signature)
        return state_store.composite_governance_state()

    return app


# Module-level entry for `uvicorn korenet_infrastructure.arming_control_plane.app:app`
#
# Construction is deferred so that importing the *module* (e.g.
# ``from korenet_infrastructure.arming_control_plane import create_app``
# via ``__init__.py``) does not require every env var to be set.
# When uvicorn resolves ``…app:app`` it triggers ``__getattr__`` which
# calls ``create_app()`` — at that point any missing env var raises
# loudly with the exact config error in the pod logs instead of the
# opaque ``TypeError: 'NoneType' object is not callable`` that the old
# ``app = None`` fallback produced.
#
# Callers that need a factory-style construction (e.g. unit tests or
# uvicorn's ``--factory`` flag) should call :func:`create_app` directly
# instead of importing ``app``.

_app: Optional[FastAPI] = None


def __getattr__(name: str):
    """Lazy module-level attribute access for ``app``."""
    global _app  # noqa: PLW0603
    if name == "app":
        if _app is None:
            _app = create_app()
        return _app
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
