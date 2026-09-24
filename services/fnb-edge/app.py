"""FNB sovereign edge — HTTP surface (FastAPI).

The edge is the egress point for FNB traffic when KoreNet.API runs with
``FnbApi:UseSovereignStack=true``. It exists so the FNB transport credential
(client certificate, or an allowlisted AP/ASN origin) lives in exactly one
place with a controlled egress identity, instead of being spread across every
caller.

DOCTRINE — the edge is a conduit, never a simulator:
  * It fails CLOSED. Without transport auth AND OAuth credentials, /readyz is
    503 and every proxied call returns 503 with the unmet requirements named.
  * It NEVER fabricates a transfer id, status, or balance. A refusal is always
    distinguishable from a bank response.
  * It does not decide anything. Money-movement authorisation stays with the
    gated runbook executor; the edge only carries an already-authorised call.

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


@app.get("/health")
def health() -> Dict[str, Any]:
    """Liveness — 200 whenever the process is up, regardless of credentials."""
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.get("/readyz")
def readyz() -> JSONResponse:
    """Readiness — fail closed until FNB transport AND OAuth are provisioned."""
    gaps = _config.unmet_requirements()
    ready = not gaps
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not-ready",
            "service": SERVICE,
            "transportConfigured": _config.transport_configured,
            "transportMode": (
                "client-certificate"
                if _config.transport_certificate_configured
                else "trusted-topology"
                if _config.trusted_topology_configured
                else "none"
            ),
            "oauthCredentialsPresent": _config.oauth_credentials_present,
            "unmetRequirements": gaps,
            "advisories": _config.advisories(),
        },
    )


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
        eventbus.publish_error(
            correlation_id,
            "FNB_EDGE_TRANSPORT_NOT_PROVISIONED",
            str(exc),
            severity="CRITICAL",
            context={"path": path, "service": SERVICE},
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
