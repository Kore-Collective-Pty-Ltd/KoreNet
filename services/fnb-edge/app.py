"""FNB sovereign edge — HTTP surface (FastAPI).

The edge is the egress point for FNB traffic when KoreNet.API runs with
``FnbApi:UseSovereignStack=true``. It exists so the FNB transport credential
(client certificate, or an allowlisted AP/ASN origin) lives in exactly one
place with a controlled egress identity, instead of being spread across every
caller.

DOCTRINE — the edge is a conduit, never a simulator:
  * It fails CLOSED at the REQUEST boundary, not the pod boundary. Without
    transport auth AND OAuth credentials every proxied call still returns 503
    with the unmet requirements named, but /readyz reports "degraded" (200)
    so a missing credential never takes the module offline — the failure is
    reported, retried, and the transaction can be rerouted via
    universal-settlement (owner directive 2026-09-30).
  * It NEVER fabricates a transfer id, status, or balance. A refusal is always
    distinguishable from a bank response.
  * It does not decide anything. Money-movement authorisation stays with the
    gated runbook executor; the edge only carries an already-authorised call.
  * Payment-truth posture (canonical services/shared/payment_truth.py): the
    edge is a transport conduit — it never mints, stores, or upgrades
    evidence. Any upstream FNB response it relays is a bank-side transport
    attestation at most; evidence-class labelling and outcome decisions are
    the responsibility of the gated executor and the confirmation fabric
    downstream. The edge therefore asserts no canonicalEvidenceClass of its
    own and needs no dedupe/decision wiring of its own (W5 review verdict:
    REVIEWED — conduit only, no value semantics to adjudicate).

Secrets are projected from Azure Key Vault (never inline). Errors are logged as
structured JSON and routed to Service Bus with the caller's correlationId.
"""

from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(__file__))

import eventbus  # noqa: E402
from fastapi import FastAPI, Header, Request  # noqa: E402
from fastapi.responses import JSONResponse, Response  # noqa: E402
from fnb_client import FnbClient, FnbUpstreamError  # noqa: E402
from fnb_transport import FnbTransportError  # noqa: E402

from config import load_config  # noqa: E402

VERSION = "1.0.0"
SERVICE = "fnb-edge"

# Fallback rail when FNB transport auth is absent — same settlement path used
# by most transactions. The bank agent picks up the published event, syncs
# ledgers, and submits through universal-settlement instead of stalling.
REROUTE_UNIVERSAL_SETTLEMENT = {
    "via": "universal-settlement",
    "service": "universal-settlement.korenet.svc.cluster.local",
    "port": 80,
    "ledgerSyncRequired": True,
    "note": "standard settlement path when FNB transport auth is unavailable",
}

app = FastAPI(title="KoreNet FNB Sovereign Edge", version=VERSION)
_config = load_config()
_client: Optional[FnbClient] = None


def _log(correlation_id: str, severity: str, message: str, **data: Any) -> None:
    sys.stdout.write(
        json.dumps(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "source": SERVICE,
                "correlationId": correlation_id,
                "severity": severity,
                "message": message,
                **({"data": data} if data else {}),
            }
        )
        + "\n"
    )
    sys.stdout.flush()


def _get_client() -> FnbClient:
    global _client
    if _client is None:
        _client = FnbClient(_config)
    return _client


def _corr(header: Optional[str]) -> str:
    return header or str(uuid.uuid4())


def _execution_disabled_response(correlation_id: str, path: str) -> JSONResponse:
    """Refuse bank-bound traffic while the executor rail is intentionally off.

    This is a positive control response, not an upstream/bank result. It is used
    when credentials are present but the conduit is deliberately configured as
    inert, so callers can distinguish an operator rail from a credential gap.
    """
    _log(
        correlation_id,
        "INFO",
        "FNB edge refused: execution rail disabled",
        path=path,
    )
    return JSONResponse(
        status_code=503,
        content={
            "error": "FNB_EDGE_EXECUTION_DISABLED",
            "message": "FNB edge execution is disabled by explicit configuration; no bank-bound request was forwarded",
            "correlationId": correlation_id,
            "executionEnabled": False,
            "forwarded": False,
        },
    )


@app.get("/health")
def health() -> Dict[str, Any]:
    """Liveness — 200 whenever the process is up, regardless of credentials."""
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> JSONResponse:
    """Readiness — 200 while the process serves; degraded flags missing auth.

    Owner directive 2026-09-30: a failed/absent bank auth is a degraded
    function, not an unready module. The pod stays in service and reports the
    gap; proxied FNB calls still refuse 503 (fail-closed at the request
    boundary) with a reroute signal to universal-settlement.
    """
    gaps = _config.unmet_requirements()
    return JSONResponse(
        status_code=200,
        content={
            "status": "degraded" if gaps else ("disabled" if not _config.execution_enabled else "ready"),
            "degraded": bool(gaps),
            "service": SERVICE,
            "executionEnabled": _config.execution_enabled,
            # Audit health dimensions — per-dimension truth, not a single
            # boolean. Probe paths never perform outbound I/O, so
            # "externalConnectivity" is reported as a config fact, not a
            # verified reachability result.
            "healthDimensions": {
                "process": "up",
                "internalRegistration": "not-applicable",
                "counterpartAuthConfigured": bool(
                    _config.oauth_credentials_present
                    and _config.transport_configured
                ),
                "sessionReadiness": "configured" if _config.transport_configured else "unconfigured",
                "executionRail": "enabled" if _config.execution_enabled else "disabled",
                "inboundChannel": "not-applicable (outbound proxy)",
                "syncFreshness": "not-applicable",
                "externalConnectivity": "not-probed-on-probe-path",
            },
            "transportConfigured": _config.transport_configured,
            "transportMode": (
                "client-certificate"
                if _config.transport_certificate_configured
                else (
                    "trusted-topology"
                    if _config.trusted_topology_configured
                    else "none"
                )
            ),
            "oauthCredentialsPresent": _config.oauth_credentials_present,
            "unmetRequirements": gaps,
            "advisories": _config.advisories(),
        },
    )


@app.post("/auth/oauth2/token")
async def oauth_token_passthrough(
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Response:
    """Carry a caller's OAuth client-credentials request to FNB.

    KoreNet.API's FnbApiService performs its own client-credentials exchange
    against ``{EdgeBaseUrl}/auth/oauth2/token`` when UseSovereignStack is on;
    this route keeps that exchange on the edge's controlled egress (transport
    credential + allowlisted origin) instead of refusing it. The body is
    forwarded verbatim and the response returned verbatim — the edge still
    fabricates nothing.
    """
    correlation_id = _corr(x_correlation_id)
    body = await request.body()

    if not _config.execution_enabled:
        return _execution_disabled_response(correlation_id, "auth/oauth2/token")

    try:
        status, headers, content = _get_client().forward_token_request(
            body,
            content_type=request.headers.get("content-type"),
        )
    except FnbTransportError as exc:
        _log(
            correlation_id,
            "CRITICAL",
            "FNB edge refused token passthrough: transport not provisioned",
            unmetRequirements=_config.unmet_requirements(),
        )
        eventbus.publish_error(
            correlation_id,
            "FNB_EDGE_TRANSPORT_NOT_PROVISIONED",
            str(exc),
            severity="CRITICAL",
            context={"path": "auth/oauth2/token", "service": SERVICE},
        )
        return JSONResponse(
            status_code=503,
            content={
                "error": "FNB_EDGE_TRANSPORT_NOT_PROVISIONED",
                "message": str(exc),
                "unmetRequirements": _config.unmet_requirements(),
                "correlationId": correlation_id,
                "forwarded": False,
            },
        )
    except FnbUpstreamError as exc:
        _log(
            correlation_id,
            "HIGH",
            "FNB edge token upstream failure",
            upstreamStatus=exc.status,
        )
        eventbus.publish_error(
            correlation_id,
            "FNB_EDGE_UPSTREAM_FAILURE",
            str(exc),
            severity="HIGH",
            context={"path": "auth/oauth2/token", "upstreamStatus": exc.status, "service": SERVICE},
        )
        return JSONResponse(
            status_code=502,
            content={
                "error": "FNB_EDGE_UPSTREAM_FAILURE",
                "message": str(exc),
                "upstreamStatus": exc.status,
                "correlationId": correlation_id,
                "forwarded": True,
            },
        )

    _log(
        correlation_id,
        "INFO",
        "FNB edge token passthrough",
        upstreamStatus=status,
    )
    headers.setdefault("X-Correlation-Id", correlation_id)
    return Response(content=content, status_code=status, headers=headers)


@app.api_route(
    "/v1/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
)
async def proxy_v1(
    path: str,
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Response:
    """KoreNet.API's FnbApiService calls FNB-native ``/v1/...`` paths when
    ``FnbApi:UseSovereignStack`` is on (leading-slash request URIs drop any
    base-address path, so ``/api/v1/fnb`` prefixing cannot carry them). Map
    them onto the same conduit: upstream sees ``{api_base}/v1/...``."""
    return await proxy(f"v1/{path}", request, x_correlation_id)


@app.api_route(
    "/api/v1/fnb/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
)
async def proxy(
    path: str,
    request: Request,
    x_correlation_id: Optional[str] = Header(default=None),
) -> Response:
    """Forward an already-authorised FNB call, or refuse explicitly."""
    correlation_id = _corr(x_correlation_id)
    body = await request.body()

    if not _config.execution_enabled:
        return _execution_disabled_response(correlation_id, path)

    try:
        status, headers, content = _get_client().forward(
            request.method,
            path,
            correlation_id=correlation_id,
            body=body or None,
            content_type=request.headers.get("content-type"),
        )
    except FnbTransportError as exc:
        _log(
            correlation_id,
            "CRITICAL",
            "FNB edge refused: transport not provisioned",
            path=path,
            unmetRequirements=_config.unmet_requirements(),
        )
        # Owner directive 2026-09-30: auth failure reroutes, it doesn't stall.
        # Emit the reroute signal so the bank agent syncs ledgers and carries
        # the transaction through universal-settlement like other rails.
        eventbus.publish_error(
            correlation_id,
            "FNB_EDGE_TRANSPORT_NOT_PROVISIONED",
            str(exc),
            severity="CRITICAL",
            context={"path": path, "service": SERVICE},
        )
        eventbus.publish_error(
            correlation_id,
            "FNB_EDGE_REROUTE_UNIVERSAL_SETTLEMENT",
            "FNB transport unavailable — reroute via universal-settlement",
            severity="HIGH",
            context={
                "path": path,
                "service": SERVICE,
                "reroute": REROUTE_UNIVERSAL_SETTLEMENT,
                "ledgerSyncRequired": True,
            },
        )
        return JSONResponse(
            status_code=503,
            content={
                "error": "FNB_EDGE_TRANSPORT_NOT_PROVISIONED",
                "message": str(exc),
                "unmetRequirements": _config.unmet_requirements(),
                "correlationId": correlation_id,
                "forwarded": False,
                "reroute": REROUTE_UNIVERSAL_SETTLEMENT,
            },
        )
    except FnbUpstreamError as exc:
        _log(
            correlation_id,
            "HIGH",
            "FNB edge upstream failure",
            path=path,
            upstreamStatus=exc.status,
        )
        eventbus.publish_error(
            correlation_id,
            "FNB_EDGE_UPSTREAM_FAILURE",
            str(exc),
            severity="HIGH",
            context={"path": path, "upstreamStatus": exc.status, "service": SERVICE},
        )
        return JSONResponse(
            status_code=502,
            content={
                "error": "FNB_EDGE_UPSTREAM_FAILURE",
                "message": str(exc),
                "upstreamStatus": exc.status,
                "correlationId": correlation_id,
                "forwarded": True,
            },
        )

    _log(
        correlation_id,
        "INFO",
        "FNB edge forwarded",
        path=path,
        method=request.method,
        upstreamStatus=status,
    )
    headers.setdefault("X-Correlation-Id", correlation_id)
    return Response(content=content, status_code=status, headers=headers)
